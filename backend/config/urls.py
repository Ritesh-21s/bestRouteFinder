"""URL configuration for Weather-Aware Truck Routing."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("routing_app.urls")),
]
