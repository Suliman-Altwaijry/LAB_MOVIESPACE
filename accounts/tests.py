from datetime import date, timedelta
from io import BytesIO
from tempfile import TemporaryDirectory
from unittest import mock

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from movies.models import Bookmark, Movie, Review

from .models import Profile


class AccountTests(TestCase):
    def test_signup_creates_user_and_logs_in(self):
        response = self.client.post(reverse("accounts:signup"), {
            "username": "newfan", "email": "", "password1": "Strong-pass-123", "password2": "Strong-pass-123",
            "next": "/movies/",
        })
        self.assertRedirects(response, "/movies/")
        user = User.objects.get(username="newfan")
        self.assertFalse(user.is_staff)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
        self.assertContains(self.client.get(reverse("home")), "newfan")

    def test_signup_ignores_unsafe_next(self):
        response = self.client.post(reverse("accounts:signup"), {
            "username": "fan2", "password1": "Strong-pass-123", "password2": "Strong-pass-123",
            "next": "https://evil.example/",
        })
        self.assertRedirects(response, reverse("home"))

    def test_login_and_logout(self):
        User.objects.create_user("sam", password="Strong-pass-123")
        home = self.client.get(reverse("home"))
        self.assertContains(home, "Log in")
        self.assertContains(home, "Sign up")
        response = self.client.post(reverse("accounts:login"), {"username": "sam", "password": "Strong-pass-123"}, follow=True)
        self.assertRedirects(response, reverse("home"))
        self.assertContains(response, "Welcome back, sam!")
        self.assertContains(response, "Log out")

        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        response = self.client.post(reverse("accounts:logout"), follow=True)
        self.assertRedirects(response, reverse("home"))
        self.assertContains(response, "You have been logged out.")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_bad_login_shows_error(self):
        response = self.client.post(reverse("accounts:login"), {"username": "x", "password": "y"})
        self.assertContains(response, "Please enter a correct username and password")



def picture(name):
    data = BytesIO()
    Image.new("RGB", (6, 6), "blue").save(data, format="PNG")
    return SimpleUploadedFile(f"{name}.png", data.getvalue(), content_type="image/png")


class ProfileTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.sam = User.objects.create_user("sam", password="Strong-pass-123")
        cls.lina = User.objects.create_user("lina", password="Strong-pass-123")
        cls.movie = Movie.objects.create(
            title="Night Orchard", category="horror", age_rating="16+",
            release_year=2025, description="Description", featured_image="orchard.png",
        )

    def setUp(self):
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        config = override_settings(MEDIA_ROOT=media.name)
        config.enable()
        self.addCleanup(config.disable)

    def test_signup_creates_exactly_one_profile(self):
        self.client.post(reverse("accounts:signup"), {
            "username": "newfan", "password1": "Strong-pass-123", "password2": "Strong-pass-123",
        })
        user = User.objects.get(username="newfan")
        self.assertEqual(Profile.objects.filter(user=user).count(), 1)
        user.save()
        self.assertEqual(Profile.objects.filter(user=user).count(), 1)

    def test_one_to_one_works_both_ways_and_cascades(self):
        profile = self.sam.profile
        self.assertEqual(profile.user, self.sam)
        self.assertEqual(Profile.objects.get(user__username="sam"), profile)
        with self.assertRaises(IntegrityError):
            Profile.objects.create(user=self.sam)

    def test_deleting_user_deletes_profile(self):
        pk = self.lina.profile.pk
        self.lina.delete()
        self.assertFalse(Profile.objects.filter(pk=pk).exists())

    def test_profile_page_is_public_and_lists_reviews(self):
        Review.objects.create(movie=self.movie, user=self.sam, text="Spooky and smart.", score=5)
        url = reverse("accounts:profile", args=["sam"])
        page = self.client.get(url)
        self.assertContains(page, "Spooky and smart.")
        self.assertContains(page, self.movie.get_absolute_url())
        self.assertNotContains(page, "Edit profile")
        self.assertNotContains(page, "My bookmarks")
        self.assertContains(page, "/static/actors/unknown-profile.svg")

        self.client.force_login(self.lina)
        self.assertNotContains(self.client.get(url), "Edit profile")
        self.client.force_login(self.sam)
        self.assertContains(self.client.get(url), "Edit profile")
        self.assertEqual(self.client.get(reverse("accounts:profile", args=["nobody"])).status_code, 404)

    def test_review_author_links_to_profile(self):
        Review.objects.create(movie=self.movie, user=self.sam, text="Linked", score=4)
        self.assertContains(self.client.get(self.movie.get_absolute_url()), reverse("accounts:profile", args=["sam"]))

    def test_edit_requires_login(self):
        url = reverse("accounts:profile_edit")
        self.assertRedirects(self.client.get(url), f"{reverse('accounts:login')}?next={url}", fetch_redirect_response=False)

    def test_edit_saves_user_and_profile_fields(self):
        self.client.force_login(self.sam)
        response = self.client.post(reverse("accounts:profile_edit"), {
            "first_name": "Sam", "last_name": "Rivera", "email": "sam@example.com",
            "avatar": picture("me"), "bio": "Horror fan.", "birth_date": "2000-01-15",
            "city": "Riyadh", "favorite_category": "horror", "website": "https://example.com",
        }, follow=True)
        self.assertRedirects(response, reverse("accounts:profile", args=["sam"]))
        self.assertContains(response, "Profile updated.")
        self.sam.refresh_from_db()
        profile = self.sam.profile
        profile.refresh_from_db()
        self.assertEqual(self.sam.get_full_name(), "Sam Rivera")
        self.assertEqual(profile.city, "Riyadh")
        self.assertEqual(profile.birth_date, date(2000, 1, 15))
        self.assertTrue(profile.avatar.name.startswith("profiles/"))
        self.assertEqual(profile.avatar_url, profile.avatar.url)
        self.assertIsNotNone(profile.age)
        self.assertContains(response, "Riyadh")
        self.assertContains(response, "Horror")

    def test_future_birth_date_is_rejected(self):
        self.client.force_login(self.sam)
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        response = self.client.post(reverse("accounts:profile_edit"), {"first_name": "Changed", "birth_date": tomorrow})
        self.assertContains(response, "Birth date can&#x27;t be in the future.")
        self.sam.refresh_from_db()
        self.assertEqual(self.sam.first_name, "")

    def test_profile_update_is_atomic(self):
        self.client.force_login(self.sam)
        with mock.patch("accounts.forms.ProfileForm.save", side_effect=RuntimeError("disk full")):
            with self.assertRaises(RuntimeError):
                self.client.post(reverse("accounts:profile_edit"), {"first_name": "Rolled", "city": "Jeddah"})
        self.sam.refresh_from_db()
        self.assertEqual(self.sam.first_name, "")

    def test_age_counts_birthday(self):
        today = date.today()
        profile = self.sam.profile
        profile.birth_date = today.replace(year=today.year - 20)
        self.assertEqual(profile.age, 20)
        profile.birth_date = None
        self.assertIsNone(profile.age)


class BookmarkTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.sam = User.objects.create_user("sam", password="Strong-pass-123")
        cls.movie = Movie.objects.create(
            title="Night Orchard", category="horror", age_rating="16+",
            release_year=2025, description="Description", featured_image="orchard.png",
        )

    def test_guest_is_sent_to_login(self):
        url = reverse("movies:bookmark", args=[self.movie.pk])
        self.assertRedirects(self.client.post(url), f"{reverse('accounts:login')}?next={url}", fetch_redirect_response=False)
        self.assertFalse(Bookmark.objects.exists())

    def test_toggle_bookmark_and_show_on_own_profile(self):
        self.client.force_login(self.sam)
        url = reverse("movies:bookmark", args=[self.movie.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        response = self.client.post(url, follow=True)
        self.assertRedirects(response, self.movie.get_absolute_url())
        self.assertContains(response, "Saved to your bookmarks.")
        self.assertContains(response, "Bookmarked")
        self.assertTrue(Bookmark.objects.filter(user=self.sam, movie=self.movie).exists())

        profile = self.client.get(reverse("accounts:profile", args=["sam"]))
        self.assertContains(profile, "My bookmarks")
        self.assertContains(profile, self.movie.title)
        self.client.logout()
        self.assertNotContains(self.client.get(reverse("accounts:profile", args=["sam"])), "My bookmarks")

        self.client.force_login(self.sam)
        response = self.client.post(url, follow=True)
        self.assertContains(response, "Removed from your bookmarks.")
        self.assertFalse(Bookmark.objects.exists())

    def test_one_bookmark_per_user_per_movie(self):
        Bookmark.objects.create(user=self.sam, movie=self.movie)
        with self.assertRaises(IntegrityError):
            Bookmark.objects.create(user=self.sam, movie=self.movie)
