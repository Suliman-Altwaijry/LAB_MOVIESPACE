from datetime import date

from django.conf import settings
from django.db import models
from django.templatetags.static import static
from django.urls import reverse

from movies.models import Movie


class Profile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    avatar = models.ImageField(upload_to="profiles/", blank=True)
    bio = models.TextField("about me", blank=True)
    birth_date = models.DateField(null=True, blank=True)
    city = models.CharField(max_length=100, blank=True)
    favorite_category = models.CharField(
        max_length=20, choices=Movie.Category.choices, blank=True
    )
    website = models.URLField(blank=True)

    def __str__(self):
        return f"Profile of {self.user.username}"

    @property
    def avatar_url(self):
        if self.avatar:
            return self.avatar.url
        return static("actors/unknown-profile.svg")

    @property
    def age(self):
        if not self.birth_date:
            return None
        today = date.today()
        born = self.birth_date
        return today.year - born.year - ((today.month, today.day) < (born.month, born.day))

    def get_absolute_url(self):
        return reverse("accounts:profile", args=[self.user.username])
