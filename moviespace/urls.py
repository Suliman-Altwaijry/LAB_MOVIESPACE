from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

from movies.views import home

urlpatterns = [
    path("", home, name="home"),
    path("movies/", include("movies.urls")),
    path("actors/", include("actors.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
