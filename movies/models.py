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
        ]


class MovieImage(models.Model):
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name="gallery")
    image = models.ImageField(upload_to="movies/gallery/")
    alt_text = models.CharField("image description", max_length=240, blank=True)

    class Meta:
        ordering = ("pk",)
