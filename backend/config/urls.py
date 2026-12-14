"""Root URL configuration for the StormHaul backend."""

from django.urls import include, path

urlpatterns = [
    path("api/", include("apps.geocoding.urls")),
    path("api/", include("apps.routing.urls")),
]
