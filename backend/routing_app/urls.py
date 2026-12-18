"""URL routes for routing_app."""

from django.urls import path

from .views import geocode_view, health_view, heatmap_view, plan_view

urlpatterns = [
    path("health", health_view, name="health"),
    path("geocode", geocode_view, name="geocode"),
    path("plan", plan_view, name="plan"),
    path("heatmap", heatmap_view, name="heatmap"),
]
