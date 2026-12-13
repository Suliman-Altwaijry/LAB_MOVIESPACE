from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models
from django.urls import reverse


class Movie(models.Model):
    class Category(models.TextChoices):
        ACTION = "action", "Action"
        ADVENTURE = "adventure", "Adventure"
        ANIMATION = "animation", "Animation"
        COMEDY = "comedy", "Comedy"
        DRAMA = "drama", "Drama"
        HORROR = "horror", "Horror"
        SCI_FI = "sci-fi", "Sci-fi"
        THRILLER = "thriller", "Thriller"
        WESTERN = "western", "Western"

    class AgeRating(models.TextChoices):
        G = "G", "G"
        PG = "PG", "PG"
        PG13 = "PG-13", "PG-13"
        R = "R", "R"
        SIXTEEN = "16+", "16+"
        EIGHTEEN = "18+", "18+"

    title = models.CharField(max_length=180)
    directors = models.CharField(max_length=240, blank=True)
    description = models.TextField()
    release_year = models.PositiveSmallIntegerField()
    category = models.CharField(max_length=20, choices=Category.choices)
    age_rating = models.CharField(max_length=8, choices=AgeRating.choices)
    cast = models.ManyToManyField("actors.Actor", related_name="movies", blank=True)
    featured_image = models.ImageField(upload_to="movies/featured/")
    trailer = models.FileField(
        upload_to="movies/trailers/", blank=True, validators=[FileExtensionValidator(["mp4"])]
    )

    class Meta:
        ordering = ("-release_year", "title", "pk")

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("movies:detail", args=[self.pk])


class Review(models.Model):
    class Score(models.IntegerChoices):
        ONE = 1, "1"
        TWO = 2, "2"
        THREE = 3, "3"
        FOUR = 4, "4"
        FIVE = 5, "5"

    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews", null=True, blank=True
    )
    # Display name kept only for reviews posted before accounts existed.
    name = models.CharField(max_length=100, blank=True)
    text = models.TextField()
    score = models.PositiveSmallIntegerField(choices=Score.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(score__range=(1, 5)),
                name="review_score_between_1_and_5",
            ),
            models.UniqueConstraint(fields=["movie", "user"], name="one_review_per_user_per_movie"),
        ]

    @property
    def author(self):
        if self.user_id:
            return self.user.username
        return self.name or "Anonymous"

    def can_delete(self, user):
        if not user.is_authenticated:
            return False
        return user.pk == self.user_id or (user.is_staff and user.has_perm("movies.delete_review"))


class MovieImage(models.Model):
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name="gallery")
    image = models.ImageField(upload_to="movies/gallery/")
    alt_text = models.CharField("image description", max_length=240, blank=True)

    class Meta:
        ordering = ("pk",)


class Bookmark(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bookmarks")
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name="bookmarks")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        constraints = [
            models.UniqueConstraint(fields=["user", "movie"], name="one_bookmark_per_user_per_movie"),
        ]

    def __str__(self):
        return f"{self.user} → {self.movie}"
