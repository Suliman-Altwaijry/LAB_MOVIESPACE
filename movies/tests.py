from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth.models import Group, Permission, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from actors.models import Actor

from .models import Movie, Review


def picture(name):
    data = BytesIO()
    Image.new("RGB", (6, 6), "green").save(data, format="PNG")
    return SimpleUploadedFile(f"{name}.png", data.getvalue(), content_type="image/png")


class CatalogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.actor = Actor.objects.create(name="Maya Nasser", bio="Bio", avatar="actor.png")
        cls.movie = Movie.objects.create(
            title="Night Orchard", category="horror", age_rating="16+",
            release_year=2025, description="Description", featured_image="orchard.png",
        )
        cls.other_movie = Movie.objects.create(
            title="Midnight Train", category="thriller", age_rating="PG",
            release_year=2024, description="Description", featured_image="train.png",
        )
        cls.movie.cast.add(cls.actor)
        cls.other_movie.cast.add(cls.actor)
        cls.admin = User.objects.create_user("admin", password="pass-12345", is_staff=True)
        cls.admin.groups.add(Group.objects.get(name="Catalog editors"))
        cls.bare_staff = User.objects.create_user("staff", password="pass-12345", is_staff=True)
        cls.member = User.objects.create_user("sam", password="pass-12345")
        cls.other_member = User.objects.create_user("lina", password="pass-12345")

    def setUp(self):
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        config = override_settings(MEDIA_ROOT=media.name)
        config.enable()
        self.addCleanup(config.disable)
        self.client.force_login(self.admin)

    def test_case_insensitive_search_combines_filters_and_keeps_selection(self):
        url = reverse("movies:list")
        for query in (
            {"q": "NIGH", "category": "horror", "age_rating": "16+"},
            {"category": "horror"},
            {"age_rating": "16+"},
        ):
            response = self.client.get(url, query)
            self.assertContains(response, self.movie.title)
            self.assertNotContains(response, self.other_movie.title)
        self.assertContains(self.client.get(url, {"q": "NIGH"}), 'value="NIGH"')
        response = self.client.get(url, {"q": "NIGH", "category": "horror", "age_rating": "16+"})
        self.assertContains(response, 'id="id_category_5" checked')
        self.assertEqual(response.context["filters"]["category"].value(), ["horror"])
        self.assertContains(response, '<option value="16+" selected>', html=False)
        self.assertContains(self.client.get(url), self.other_movie.title)
        self.assertContains(self.client.get(url, {"q": "missing"}), "No matching movies")
        actors_list = reverse("actors:list")
        self.assertContains(self.client.get(actors_list, {"q": "a NaSS"}), self.actor.name)
        self.assertContains(self.client.get(actors_list, {"q": "missing"}), "No matching actors")

    def test_catalog_pages_keep_search_and_category_filters(self):
        for index in range(7):
            Movie.objects.create(
                title=f"Harbor {index}", category="horror" if index % 2 else "action",
                age_rating="PG", release_year=2020, featured_image="harbor.png",
            )
            Actor.objects.create(name=f"Harbor Actor {index}", bio="Bio")
        Movie.objects.create(
            title="Harbor Drama", category="drama", age_rating="PG",
            release_year=2020, featured_image="drama.png",
        )
        Movie.objects.create(
            title="Harbor After Dark", category="horror", age_rating="R",
            release_year=2020, featured_image="night.png",
        )

        for collection, criteria, first_name, last_name in (
            ("movies", {"q": "Harbor", "category": ["horror", "action"], "age_rating": "PG"}, "Harbor 0", "Harbor 6"),
            ("actors", {"q": "Harbor"}, "Harbor Actor 0", "Harbor Actor 6"),
        ):
            url = reverse(f"{collection}:list")
            first = self.client.get(url, criteria)
            last = self.client.get(url, {**criteria, "page": 2})
            self.assertEqual(len(first.context[collection]), 6)
            self.assertEqual(len(last.context[collection]), 1)
            self.assertEqual(first.context["page"].paginator.count, 7)
            self.assertContains(first, first_name)
            self.assertNotContains(first, last_name)
            self.assertContains(last, last_name)
            self.assertNotContains(last, first_name)
            self.assertContains(first, "q=Harbor")
            self.assertContains(first, "page=2")
            self.assertContains(last, "page=1")
            if collection == "movies":
                self.assertContains(first, "category=horror&amp;category=action")
                self.assertContains(first, "age_rating=PG")
                self.assertEqual(first.context["filters"]["category"].value(), ["horror", "action"])

    def test_average_rating_uses_reviews_on_details_and_cards(self):
        self.assertContains(self.client.get(self.movie.get_absolute_url()), "Unrated")
        self.assertContains(self.client.get(reverse("movies:list")), "Unrated")
        Review.objects.create(movie=self.movie, text="Good", score=4)
        Review.objects.create(movie=self.movie, text="Excellent", score=5)

        for url in (self.movie.get_absolute_url(), reverse("movies:list"), self.actor.get_absolute_url()):
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), "4.5")
        self.assertContains(self.client.get(reverse("movies:list")), 'aria-hidden="true"> / 5')

    def test_home_orders_new_releases_and_cast_links_go_both_ways(self):
        newest = Movie.objects.create(
            title="Afterlight", category="drama", age_rating="PG", release_year=2026,
            description="Description", featured_image="new.png",
        )
        self.assertEqual(self.client.get(reverse("home")).context["spotlight"], newest)
        self.assertContains(self.client.get(self.movie.get_absolute_url()), self.actor.get_absolute_url())
        response = self.client.get(self.actor.get_absolute_url())
        for movie in (self.movie, self.other_movie):
            self.assertContains(response, movie.get_absolute_url())
        self.assertContains(self.client.get(reverse("home")), "2 films")

    def test_review_validates_score_and_appears_in_both_places(self):
        url = self.movie.get_absolute_url()
        self.client.force_login(self.member)
        invalid = self.client.post(url, {"text": "Bad score", "score": 6})
        self.assertContains(invalid, "Select a valid choice")
        self.assertFalse(Review.objects.exists())
        detail = self.client.post(url, {"text": "A strong ending.", "score": 5}, follow=True)
        self.assertRedirects(detail, f"{url}#reviews")
        review = Review.objects.get(movie=self.movie)
        self.assertEqual(review.user, self.member)
        delete_url = reverse("movies:review_delete", args=[self.movie.pk, review.pk])
        self.assertContains(detail, "A strong ending.")
        self.assertContains(detail, "Your review was posted.", count=1)
        self.assertContains(detail, 'aria-label="Delete review by sam"')
        self.assertContains(detail, delete_url)
        self.assertContains(self.client.get(reverse("home")), "sam")
        self.assertNotContains(self.client.get(self.other_movie.get_absolute_url()), "A strong ending.")

        confirmation = self.client.get(delete_url)
        self.assertContains(confirmation, "Delete review")
        self.assertTrue(Review.objects.filter(pk=review.pk).exists())
        wrong_movie = reverse("movies:review_delete", args=[self.other_movie.pk, review.pk])
        self.assertEqual(self.client.post(wrong_movie).status_code, 404)
        deleted = self.client.post(delete_url, follow=True)
        self.assertRedirects(deleted, f"{url}#reviews")
        self.assertContains(deleted, "Review deleted.", count=1)
        self.assertFalse(Review.objects.filter(pk=review.pk).exists())

        Review.objects.create(movie=self.movie, text="An older review.", score=4)
        self.assertContains(self.client.get(url), "Anonymous")

    def test_guests_must_sign_up_to_review(self):
        self.client.logout()
        url = self.movie.get_absolute_url()
        page = self.client.get(url)
        self.assertContains(page, "Want to share your opinion?")
        self.assertContains(page, reverse("accounts:signup"))
        self.assertNotContains(page, "Post review")
        response = self.client.post(url, {"text": "Sneaky", "score": 5})
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={url}%23reviews", fetch_redirect_response=False)
        self.assertFalse(Review.objects.exists())

        Review.objects.create(movie=self.movie, user=self.member, text="Visible to all", score=4)
        page = self.client.get(url)
        self.assertContains(page, "Visible to all")
        self.assertContains(page, "4.0")

    def test_one_review_per_user_per_movie(self):
        self.client.force_login(self.member)
        url = self.movie.get_absolute_url()
        self.client.post(url, {"text": "First", "score": 4})
        self.assertNotContains(self.client.get(url), "Post review")
        response = self.client.post(url, {"text": "Second", "score": 2}, follow=True)
        self.assertContains(response, "already reviewed")
        self.assertEqual(Review.objects.filter(movie=self.movie, user=self.member).count(), 1)

    def test_only_author_or_admin_can_delete_review(self):
        review = Review.objects.create(movie=self.movie, user=self.member, text="Mine", score=3)
        delete_url = reverse("movies:review_delete", args=[self.movie.pk, review.pk])
        url = self.movie.get_absolute_url()

        self.client.logout()
        self.assertNotContains(self.client.get(url), delete_url)
        self.assertEqual(self.client.post(delete_url).status_code, 302)
        self.client.force_login(self.other_member)
        self.assertNotContains(self.client.get(url), delete_url)
        self.assertEqual(self.client.post(delete_url).status_code, 403)
        self.assertTrue(Review.objects.filter(pk=review.pk).exists())

        self.client.force_login(self.member)
        self.assertContains(self.client.get(url), delete_url)
        self.client.post(delete_url)
        self.assertFalse(Review.objects.filter(pk=review.pk).exists())

        review = Review.objects.create(movie=self.movie, user=self.member, text="Again", score=3)
        self.client.force_login(self.admin)
        self.client.post(reverse("movies:review_delete", args=[self.movie.pk, review.pk]))
        self.assertFalse(Review.objects.filter(pk=review.pk).exists())

    def test_only_admins_manage_movies_and_actors(self):
        image = self.movie.gallery.create(image="movies/gallery/still.webp")
        protected = [
            reverse("movies:add"),
            reverse("movies:edit", args=[self.movie.pk]),
            reverse("movies:delete", args=[self.movie.pk]),
            reverse("actors:add"),
            reverse("actors:edit", args=[self.actor.pk]),
            reverse("actors:delete", args=[self.actor.pk]),
        ]
        remove_url = reverse("movies:gallery_remove", args=[self.movie.pk, image.pk])

        self.client.logout()
        for url in protected:
            with self.subTest(guest=url):
                response = self.client.get(url)
                self.assertRedirects(response, f"{reverse('accounts:login')}?next={url}", fetch_redirect_response=False)
        self.assertEqual(self.client.post(reverse("movies:delete", args=[self.movie.pk])).status_code, 302)

        self.client.force_login(self.member)
        for url in protected:
            with self.subTest(member=url):
                self.assertEqual(self.client.get(url).status_code, 403)
                self.assertEqual(self.client.post(url).status_code, 403)
        self.assertEqual(self.client.post(remove_url, {"confirmed": "1"}).status_code, 403)
        self.assertTrue(Movie.objects.filter(pk=self.movie.pk).exists())
        self.assertTrue(Actor.objects.filter(pk=self.actor.pk).exists())
        self.assertTrue(self.movie.gallery.filter(pk=image.pk).exists())
        for page in (reverse("movies:list"), self.movie.get_absolute_url(), reverse("actors:list"), self.actor.get_absolute_url()):
            with self.subTest(page=page):
                body = self.client.get(page).content.decode()
                self.assertNotIn("Add movie", body)
                self.assertNotIn("Add actor", body)
                self.assertNotIn("Edit movie", body)
                self.assertNotIn("Edit actor", body)

        self.client.force_login(self.admin)
        for url in protected:
            with self.subTest(admin=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        self.assertContains(self.client.get(reverse("movies:list")), "Add movie")
        self.assertContains(self.client.get(self.movie.get_absolute_url()), "Edit movie")

    def test_create_edit_and_delete_movie_and_actor(self):
        actors_list = reverse("actors:list")
        actor_fields = {"name": "New Actor", "bio": "Profile", "avatar": picture("old-avatar")}
        added = self.client.post(reverse("actors:add"), actor_fields, follow=True)
        self.assertContains(added, "Actor added.", count=1)
        actor = Actor.objects.get(name="New Actor")
        old_avatar = actor.avatar.name
        edit_actor = reverse("actors:edit", args=[actor.pk])
        self.assertRedirects(
            self.client.post(edit_actor, {"name": "Updated Actor", "bio": "Updated bio", "avatar": picture("new-avatar")}),
            actor.get_absolute_url(),
        )
        actor.refresh_from_db()
        self.assertNotEqual(actor.avatar.name, old_avatar)

        data = {
            "title": "New Film", "directors": "First Director", "description": "Plot", "release_year": 2025, "category": "action",
            "age_rating": "PG", "cast": [actor.pk], "featured_image": picture("original"),
        }
        added = self.client.post(reverse("movies:add"), data, follow=True)
        self.assertContains(added, "Movie added.", count=1)
        movie = Movie.objects.get(title="New Film")
        self.assertTrue(movie.cast.filter(pk=actor.pk).exists())
        self.assertContains(self.client.get(movie.get_absolute_url()), "Directed by First Director")
        original = movie.featured_image.name
        edit_movie = reverse("movies:edit", args=[movie.pk])
        clean_data = {key: value for key, value in data.items() if key != "featured_image"}
        edited = self.client.post(
            edit_movie, {**clean_data, "title": "Edited Film", "directors": "Second Director"}, follow=True,
        )
        self.assertRedirects(edited, movie.get_absolute_url())
        movie.refresh_from_db()
        self.assertEqual(movie.featured_image.name, original)
        self.assertEqual(movie.title, "Edited Film")
        self.assertContains(edited, "Directed by Second Director")
        self.assertContains(edited, "Movie updated.", count=1)
        self.assertRedirects(
            self.client.post(edit_movie, {**clean_data, "featured_image": picture("replacement")}),
            movie.get_absolute_url(),
        )
        movie.refresh_from_db()
        self.assertNotEqual(movie.featured_image.name, original)

        for record, delete_url, list_url in (
            (actor, reverse("actors:delete", args=[actor.pk]), actors_list),
            (movie, reverse("movies:delete", args=[movie.pk]), reverse("movies:list")),
        ):
            confirmation = self.client.get(delete_url)
            self.assertContains(confirmation, str(record))
            self.assertContains(confirmation, record.get_absolute_url())
            self.assertContains(confirmation, 'aria-label="Main"')
            self.assertContains(confirmation, "<footer")
            deleted = self.client.post(delete_url, follow=True)
            self.assertRedirects(deleted, list_url)
            self.assertContains(deleted, f"{type(record).__name__} deleted.", count=1)
            self.assertEqual(self.client.get(record.get_absolute_url()).status_code, 404)
        self.assertFalse(movie.cast.exists())

    def test_gallery_accepts_images_and_only_removes_selected_movie_image(self):
        edit_url = reverse("movies:edit", args=[self.movie.pk])
        self.assertContains(self.client.get(edit_url), "Edit gallery")
        invalid = SimpleUploadedFile("fake.png", b"not an image")
        response = self.client.post(edit_url, {"action": "gallery", "image": invalid})
        self.assertContains(response, "Upload a valid image")
        for name in ("first", "second"):
            response = self.client.post(edit_url, {"action": "gallery", "image": picture(name)}, follow=True)
            self.assertRedirects(response, f"{edit_url}#gallery")
            self.assertContains(response, "Gallery image added.", count=1)
        first, second = self.movie.gallery.all()
        detail = self.movie.get_absolute_url()
        self.assertContains(self.client.get(detail), first.image.url)
        self.assertContains(self.client.get(detail), second.image.url)
        wrong_movie = reverse("movies:gallery_remove", args=[self.other_movie.pk, first.pk])
        self.assertEqual(self.client.post(wrong_movie).status_code, 404)
        remove_url = reverse("movies:gallery_remove", args=[self.movie.pk, first.pk])
        self.assertEqual(self.client.get(remove_url).status_code, 405)
        self.assertEqual(Client(enforce_csrf_checks=True).post(remove_url).status_code, 403)
        self.assertEqual(self.client.post(remove_url).status_code, 400)
        self.assertTrue(self.movie.gallery.filter(pk=first.pk).exists())
        removed = self.client.post(remove_url, {"confirmed": "1"}, follow=True)
        self.assertRedirects(removed, f"{edit_url}#gallery")
        self.assertContains(removed, "Gallery image removed.", count=1)
        self.assertFalse(self.movie.gallery.filter(pk=first.pk).exists())
        self.assertContains(self.client.get(detail), second.image.url)

        Review.objects.create(movie=self.movie, text="Review to remove", score=5)
        self.client.post(reverse("movies:delete", args=[self.movie.pk]))
        self.assertFalse(Review.objects.filter(movie_id=self.movie.pk).exists())
        self.assertFalse(type(second).objects.filter(pk=second.pk).exists())


    def test_actor_portraits_fall_back_in_cards_details_and_cast(self):
        default_actor = Actor.objects.create(name="No photo", bio="Bio")
        default_url = "/static/actors/unknown-profile.svg"
        self.assertContains(self.client.get(default_actor.get_absolute_url()), default_url)

        add_url = reverse("actors:add")
        portrait_url = "/static/actors/anonymous-woman.webp"
        self.assertContains(self.client.get(add_url), portrait_url)
        created = self.client.post(add_url, {
            "name": "Tess", "bio": "Bio", "avatar_placeholder": Actor.Placeholder.WOMAN,
        })
        actor = Actor.objects.get(name="Tess")
        self.assertRedirects(created, actor.get_absolute_url())
        self.movie.cast.add(actor)
        for url in (reverse("actors:list"), actor.get_absolute_url(), self.movie.get_absolute_url()):
            self.assertContains(self.client.get(url), f'src="{portrait_url}"')
        self.assertContains(self.client.get(self.actor.get_absolute_url()), 'src="/media/actor.png"')

        edit_url = reverse("actors:edit", args=[actor.pk])
        fields = {"name": actor.name, "bio": actor.bio, "avatar_placeholder": Actor.Placeholder.WOMAN}
        self.assertRedirects(self.client.post(edit_url, {**fields, "avatar": picture("tess")}), actor.get_absolute_url())
        actor.refresh_from_db()
        self.assertContains(self.client.get(actor.get_absolute_url()), actor.avatar.url)
        self.assertRedirects(self.client.post(edit_url, {**fields, "avatar-clear": "on"}), actor.get_absolute_url())
        self.assertContains(self.client.get(actor.get_absolute_url()), f'src="{portrait_url}"')


    def test_movie_details_show_a_trailer_and_gallery_description(self):
        page = self.movie.get_absolute_url()
        self.assertNotContains(self.client.get(page), "Watch trailer")
        self.movie.trailer = "movies/trailers/orchard-trailer.mp4"
        self.movie.save(update_fields=["trailer"])
        self.movie.gallery.create(image="movies/gallery/staircase.webp", alt_text="A dark staircase.")
        response = self.client.get(page)
        self.assertContains(response, "Watch trailer")
        self.assertContains(response, 'src="/media/movies/trailers/orchard-trailer.mp4"')
        self.assertContains(response, 'poster="/media/movies/gallery/staircase.webp"')
        self.assertContains(response, 'alt="A dark staircase."')

    def test_plain_letter_search_keeps_active_filters(self):
        self.movie.title = "Léon: The Professional"
        self.movie.save(update_fields=["title"])
        response = self.client.get(reverse("movies:list"), {
            "q": "LEON", "category": "horror", "age_rating": "16+",
        })
        self.assertContains(response, self.movie.title)
        self.assertContains(response, 'value="LEON"')
        self.assertNotContains(response, self.other_movie.title)
        self.assertEqual(len(response.context["movies"]), 1)

    def test_curated_excerpt_has_description_and_hides_local_trailer_field(self):
        self.movie.title = "Oppenheimer"
        self.movie.release_year = 2023
        self.movie.save(update_fields=["title", "release_year"])
        detail = self.client.get(self.movie.get_absolute_url())
        self.assertNotContains(detail, "Describe the excerpt")
        self.assertContains(detail, 'class="sr-only" id="trailer-description"')
        self.assertContains(detail, "Glowing orange fire")
        editor = self.client.get(reverse("movies:edit", args=[self.movie.pk]))
        self.assertNotContains(editor, 'name="trailer"')
        self.assertContains(editor, "plays a 15-second silent trailer")
        regular = self.client.get(reverse("movies:edit", args=[self.other_movie.pk]))
        self.assertContains(regular, 'name="trailer"')


    def test_staff_without_permissions_cannot_manage(self):
        protected = [
            reverse("movies:add"),
            reverse("movies:edit", args=[self.movie.pk]),
            reverse("movies:delete", args=[self.movie.pk]),
            reverse("actors:add"),
            reverse("actors:edit", args=[self.actor.pk]),
            reverse("actors:delete", args=[self.actor.pk]),
        ]
        self.client.force_login(self.bare_staff)
        for url in protected:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)
        body = self.client.get(self.movie.get_absolute_url()).content.decode()
        self.assertNotIn("Edit movie", body)
        self.assertNotIn("Delete movie", body)
        self.assertNotContains(self.client.get(reverse("movies:list")), "Add movie")

        review = Review.objects.create(movie=self.movie, user=self.member, text="Keep me", score=3)
        delete_url = reverse("movies:review_delete", args=[self.movie.pk, review.pk])
        self.assertNotContains(self.client.get(self.movie.get_absolute_url()), delete_url)
        self.assertEqual(self.client.post(delete_url).status_code, 403)
        self.assertTrue(Review.objects.filter(pk=review.pk).exists())

    def test_each_permission_unlocks_only_its_action(self):
        self.bare_staff.user_permissions.add(
            Permission.objects.get(content_type__app_label="movies", codename="change_movie")
        )
        self.client.force_login(self.bare_staff)
        self.assertEqual(self.client.get(reverse("movies:edit", args=[self.movie.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("movies:delete", args=[self.movie.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("movies:add")).status_code, 403)
        body = self.client.get(self.movie.get_absolute_url()).content.decode()
        self.assertIn("Edit movie", body)
        self.assertNotIn("Delete movie", body)

    def test_permission_without_staff_flag_is_not_enough(self):
        self.member.groups.add(Group.objects.get(name="Catalog editors"))
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(reverse("movies:add")).status_code, 403)
        self.assertNotContains(self.client.get(reverse("movies:list")), "Add movie")

    def test_superuser_can_manage(self):
        boss = User.objects.create_superuser("boss", password="pass-12345")
        self.client.force_login(boss)
        self.assertEqual(self.client.get(reverse("movies:add")).status_code, 200)
        self.assertEqual(self.client.get(reverse("actors:delete", args=[self.actor.pk])).status_code, 200)
