from django.contrib import admin

from .models import Bookmark, Movie, MovieImage, Review


class MovieImageInline(admin.TabularInline):
    model = MovieImage
    extra = 0


@admin.register(Movie)
class MovieAdmin(admin.ModelAdmin):
    list_display = ("title", "release_year", "category", "age_rating")
    search_fields = ("title",)
    inlines = [MovieImageInline]


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("movie", "user", "score", "created_at")
    list_select_related = ("movie", "user")


@admin.register(Bookmark)
class BookmarkAdmin(admin.ModelAdmin):
    list_display = ("user", "movie", "created_at")
    list_select_related = ("user", "movie")
