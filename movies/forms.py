from django import forms

from .models import Movie, MovieImage, Review


class MovieForm(forms.ModelForm):
    def __init__(self, *args, curated_trailer=False, **kwargs):
        super().__init__(*args, **kwargs)
        if curated_trailer:
            self.fields.pop("trailer")

    class Meta:
        model = Movie
        fields = (
            "title", "directors", "description", "release_year", "category", "age_rating",
            "cast", "featured_image", "trailer",
        )
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5}),
            "cast": forms.CheckboxSelectMultiple,
            "featured_image": forms.FileInput,
            "trailer": forms.ClearableFileInput(attrs={"accept": "video/mp4,.mp4"}),
        }
        help_texts = {
            "cast": "Select the actors who appear in this movie.",
            "trailer": "Optional. Upload a short, silent MP4.",
        }


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ("name", "score", "text")
        labels = {"name": "Your name", "score": "Score out of 5", "text": "Your review"}
        widgets = {
            "name": forms.TextInput(attrs={"autocomplete": "nickname"}),
            "text": forms.Textarea(attrs={"rows": 4}),
        }


class GalleryImageForm(forms.ModelForm):
    class Meta:
        model = MovieImage
        fields = ("image", "alt_text")
        labels = {"image": "Choose an image"}
        help_texts = {"alt_text": "Optional. Describe what the still shows."}


class MovieFilters(forms.Form):
    q = forms.CharField(required=False, label="Title", widget=forms.TextInput(
        attrs={"type": "search", "placeholder": "Search by title", "maxlength": 180},
    ), max_length=180)
    category = forms.MultipleChoiceField(
        required=False, label="Categories", choices=Movie.Category.choices,
        widget=forms.CheckboxSelectMultiple(attrs={"class": "category-options"}),
    )
    age_rating = forms.ChoiceField(required=False, choices=[("", "All age ratings"), *Movie.AgeRating.choices])
