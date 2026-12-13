from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Avg, Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_safe, require_http_methods

from accounts.permissions import staff_permission_required

from .forms import ActorForm
from .models import Actor


@require_safe
def actor_list(request):
    query = request.GET.get("q", "").strip()
    actors = Actor.objects.annotate(movie_count=Count("movies")).order_by("name", "pk")
    if query:
        actors = actors.filter(name__icontains=query)
    page = Paginator(actors, 6).get_page(request.GET.get("page"))
    return render(request, "actors/list.html", {
        "actors": page.object_list, "query": query, "page": page,
    })


@require_safe
def actor_detail(request, pk):
    actor = get_object_or_404(Actor, pk=pk)
    movies = actor.movies.annotate(average_score=Avg("reviews__score")).order_by(
        "-release_year", "title", "pk"
    )
    return render(request, "actors/detail.html", {"actor": actor, "movies": movies})


@staff_permission_required("actors.add_actor")
@require_http_methods(["GET", "POST"])
def actor_add(request):
    return actor_form(request, Actor())


@staff_permission_required("actors.change_actor")
@require_http_methods(["GET", "POST"])
def actor_edit(request, pk):
    return actor_form(request, get_object_or_404(Actor, pk=pk))


def actor_form(request, actor):
    editing = actor.pk is not None
    form = ActorForm(instance=actor)
    if request.method == "POST":
        form = ActorForm(request.POST, request.FILES, instance=actor)
        if form.is_valid():
            form.save()
            messages.success(request, "Actor updated." if editing else "Actor added.")
            return redirect(actor)
    return render(request, "shared/editor.html", {
        "form": form,
        "title": "Edit actor" if editing else "Add actor",
        "object": actor if editing else None,
        "cancel_url": actor.get_absolute_url() if editing else reverse("actors:list"),
        "list_url": reverse("actors:list"),
        "collection": "Actors",
    })


@staff_permission_required("actors.delete_actor")
@require_http_methods(["GET", "POST"])
def actor_delete(request, pk):
    actor = get_object_or_404(Actor, pk=pk)
    if request.method == "POST":
        actor.delete()
        messages.success(request, "Actor deleted.")
        return redirect("actors:list")
    return render(request, "shared/delete.html", {
        "kind": "actor",
        "name": actor.name,
        "cancel_url": actor.get_absolute_url(),
        "description": "Deleting this actor also removes them from the cast of their movies.",
    })
