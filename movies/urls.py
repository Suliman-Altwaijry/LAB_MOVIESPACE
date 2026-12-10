from django.urls import path

from . import views

app_name = "movies"
urlpatterns = [
    path("", views.movie_list, name="list"),
    path("add/", views.movie_add, name="add"),
    path("<int:pk>/", views.movie_detail, name="detail"),
    path("<int:pk>/bookmark/", views.bookmark_toggle, name="bookmark"),
    path("<int:pk>/reviews/<int:review_pk>/delete/", views.review_delete, name="review_delete"),
    path("<int:pk>/edit/", views.movie_edit, name="edit"),
    path("<int:pk>/delete/", views.movie_delete, name="delete"),
    path("<int:pk>/gallery/<int:image_pk>/delete/", views.gallery_remove, name="gallery_remove"),
]
