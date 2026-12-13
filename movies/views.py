from unicodedata import combining, normalize

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.http import HttpResponseBadRequest
from django.db.models import Avg, Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST, require_safe, require_http_methods

from accounts.permissions import staff_permission_required
from actors.models import Actor

from .catalog_data import TRAILER_DESCRIPTIONS, TRAILER_IDS, TRAILER_STARTS
from .forms import GalleryImageForm, MovieFilters, MovieForm, ReviewForm
from .models import Bookmark, Movie, Review


@require_safe
def home(request):
    recent = list(
        Movie.objects.annotate(average_score=Avg("reviews__score"))
        .order_by("-release_year", "title", "pk")[:5]
    )
    return render(request, "home.html", {
        "spotlight": recent[0] if recent else None,
        "recent": recent[1:],
        "top_actors": Actor.objects.annotate(movie_count=Count("movies")).order_by("-movie_count", "name", "pk")[:4],
        "latest_reviews": Review.objects.select_related("movie", "user")[:3],
    })


def search_key(value):
    return "".join(char for char in normalize("NFKD", value.casefold()) if not combining(char))


@require_safe
def movie_list(request):
    params = request.GET.copy()
    params.setlist("category", [value for value in params.getlist("category") if value])
    filters = MovieFilters(params)
    movies = Movie.objects.annotate(average_score=Avg("reviews__score")).order_by(
        "-release_year", "title", "pk"
    )
    if filters.is_valid():
        if categories := filters.cleaned_data["category"]:
            movies = movies.filter(category__in=categories)
        if age_rating := filters.cleaned_data["age_rating"]:
            movies = movies.filter(age_rating=age_rating)
        if title := search_key(filters.cleaned_data["q"]):
            matches = [
                pk for pk, candidate in movies.values_list("pk", "title")
                if title in search_key(candidate)
            ]
            movies = movies.filter(pk__in=matches)
    else:
        movies = movies.none()
    page = Paginator(movies, 6).get_page(request.GET.get("page"))
    return render(request, "movies/list.html", {
        "movies": page.object_list, "filters": filters, "page": page,
    })


@require_http_methods(["GET", "POST"])
def movie_detail(request, pk):
    movie = get_object_or_404(Movie.objects.annotate(average_score=Avg("reviews__score")), pk=pk)
    form = ReviewForm()
    already_reviewed = (
        request.user.is_authenticated and movie.reviews.filter(user=request.user).exists()
    )
    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect_to_login(f"{movie.get_absolute_url()}#reviews")
        if already_reviewed:
            messages.success(request, "You have already reviewed this movie.", extra_tags="reviews")
            return redirect(f"{movie.get_absolute_url()}#reviews")
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.movie = movie
            review.user = request.user
            review.save()
            messages.success(request, "Your review was posted.", extra_tags="reviews")
            return redirect(f"{movie.get_absolute_url()}#reviews")
    trailer_id = TRAILER_IDS.get((movie.title, movie.release_year))
    return render(request, "movies/detail.html", {
        "movie": movie,
        "gallery": list(movie.gallery.all()),
        "trailer_id": trailer_id,
        "trailer_start": TRAILER_STARTS.get(trailer_id, 0),
        "trailer_description": TRAILER_DESCRIPTIONS.get(trailer_id),
        "reviews": movie.reviews.select_related("user"),
        "review_form": form,
        "already_reviewed": already_reviewed,
        "bookmarked": request.user.is_authenticated and movie.bookmarks.filter(user=request.user).exists(),
    })


@login_required
@require_POST
def bookmark_toggle(request, pk):
    movie = get_object_or_404(Movie, pk=pk)
    with transaction.atomic():
        bookmark, created = Bookmark.objects.get_or_create(user=request.user, movie=movie)
        if not created:
            bookmark.delete()
    messages.success(
        request, "Saved to your bookmarks." if created else "Removed from your bookmarks.", extra_tags="bookmark"
    )
    return redirect(movie)


@require_http_methods(["GET", "POST"])
def review_delete(request, pk, review_pk):
    review = get_object_or_404(Review.objects.select_related("movie", "user"), movie_id=pk, pk=review_pk)
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    if not review.can_delete(request.user):
        raise PermissionDenied
    return_url = f"{review.movie.get_absolute_url()}#reviews"
    if request.method == "POST":
        review.delete()
        messages.success(request, "Review deleted.", extra_tags="reviews")
        return redirect(return_url)
    return render(request, "shared/delete.html", {
        "kind": "review",
        "name": f"{review.author}’s review",
        "cancel_url": return_url,
        "description": f"This removes the review from {review.movie.title}.",
    })


@staff_permission_required("movies.add_movie")
@require_http_methods(["GET", "POST"])
def movie_add(request):
    return movie_form(request, Movie())


@staff_permission_required("movies.change_movie")
@require_http_methods(["GET", "POST"])
def movie_edit(request, pk):
    return movie_form(request, get_object_or_404(Movie, pk=pk))


def movie_form(request, movie):
    editing = movie.pk is not None
    current_image = movie.featured_image.url if movie.featured_image else None
    curated_trailer = (movie.title, movie.release_year) in TRAILER_IDS
    form = MovieForm(instance=movie, curated_trailer=curated_trailer)
    gallery_form = GalleryImageForm()
    if request.method == "POST":
        if editing and request.POST.get("action") == "gallery":
            gallery_form = GalleryImageForm(request.POST, request.FILES)
            if gallery_form.is_valid():
                image = gallery_form.save(commit=False)
                image.movie = movie
                image.save()
                messages.success(request, "Gallery image added.", extra_tags="gallery")
                return redirect(f"{request.path}#gallery")
        else:
            form = MovieForm(
                request.POST, request.FILES, instance=movie, curated_trailer=curated_trailer
            )
            if form.is_valid():
                with transaction.atomic():
                    form.save()
                messages.success(request, "Movie updated." if editing else "Movie added.")
                return redirect(movie)
    return render(request, "shared/editor.html", {
        "form": form,
        "title": "Edit movie" if editing else "Add movie",
        "object": movie if editing else None,
        "cancel_url": movie.get_absolute_url() if editing else reverse("movies:list"),
        "list_url": reverse("movies:list"),
        "collection": "Movies",
        "current_image": current_image,
        "image_field": "featured_image",
        "gallery_form": gallery_form if editing else None,
        "curated_trailer": curated_trailer,
    })


@staff_permission_required("movies.change_movie")
@require_POST
def gallery_remove(request, pk, image_pk):
    movie = get_object_or_404(Movie, pk=pk)
    image = get_object_or_404(movie.gallery, pk=image_pk)
    if request.POST.get("confirmed") != "1":
        return HttpResponseBadRequest("Confirm removal from the gallery editor.")
    image.delete()
    messages.success(request, "Gallery image removed.", extra_tags="gallery")
    return redirect(f"{reverse('movies:edit', args=[pk])}#gallery")


@staff_permission_required("movies.delete_movie")
@require_http_methods(["GET", "POST"])
def movie_delete(request, pk):
    movie = get_object_or_404(Movie, pk=pk)
    if request.method == "POST":
        movie.delete()
        messages.success(request, "Movie deleted.")
        return redirect("movies:list")
    return render(request, "shared/delete.html", {
        "kind": "movie",
        "name": movie.title,
        "cancel_url": movie.get_absolute_url(),
        "description": "Deleting this movie also removes its reviews and gallery.",
    })
