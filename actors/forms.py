from django import forms

from .models import Actor


class AvatarPlaceholderSelect(forms.RadioSelect):
    option_template_name = "actors/placeholder_option.html"


class ActorForm(forms.ModelForm):
    class Meta:
        model = Actor
        fields = ("name", "bio", "avatar", "avatar_placeholder")
        labels = {"avatar": "Profile photo", "avatar_placeholder": "Placeholder portrait"}
        help_texts = {"avatar_placeholder": "Shown when the actor has no uploaded photo."}
        widgets = {
            "bio": forms.Textarea(attrs={"rows": 5}),
            "avatar_placeholder": AvatarPlaceholderSelect,
        }
