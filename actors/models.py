from django.db import models
from django.templatetags.static import static
from django.urls import reverse


class Actor(models.Model):
    class Placeholder(models.TextChoices):
        PROFILE = "", "Default profile icon"
        WOMAN = "woman", "Anonymous woman portrait"

    name = models.CharField(max_length=120)
    bio = models.TextField()
    avatar = models.ImageField(upload_to="actors/", blank=True)
    avatar_placeholder = models.CharField(
        max_length=12, choices=Placeholder.choices, default=Placeholder.PROFILE, blank=True
    )

    class Meta:
        ordering = ("name", "pk")

    def __str__(self):
        return self.name

    @property
    def avatar_url(self):
        if self.avatar:
            return self.avatar.url
        if self.avatar_placeholder == self.Placeholder.WOMAN:
            return static("actors/anonymous-woman.webp")
        return static("actors/unknown-profile.svg")

    def get_absolute_url(self):
        return reverse("actors:detail", args=[self.pk])
