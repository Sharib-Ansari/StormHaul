"""URL patterns for the geocoding app."""

from django.urls import path

from .views import GeocodeSearchView

urlpatterns = [
    path("geocode/", GeocodeSearchView.as_view(), name="geocode-search"),
]
