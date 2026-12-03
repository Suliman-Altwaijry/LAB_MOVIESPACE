from django.urls import path

from . import views

app_name = "actors"
urlpatterns = [
    path("", views.actor_list, name="list"),
    path("add/", views.actor_add, name="add"),
    path("<int:pk>/", views.actor_detail, name="detail"),
    path("<int:pk>/edit/", views.actor_edit, name="edit"),
    path("<int:pk>/delete/", views.actor_delete, name="delete"),
]
