"""DRF serializers for route planning, heatmap, and geocoding."""

from __future__ import annotations

from datetime import timedelta, timezone as dt_timezone
from django.utils import timezone
from rest_framework import serializers


class PlanRequestSerializer(serializers.Serializer):
    """Input validation for POST /api/plan."""

    origin = serializers.JSONField()
    destination = serializers.JSONField()
    departure_time = serializers.DateTimeField()
    load_weight_lb = serializers.FloatField(min_value=0.01)
    interval_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)

    def validate_origin(self, value):
        if not value:
            raise serializers.ValidationError("Origin is required.")
        return value

    def validate_destination(self, value):
        if not value:
            raise serializers.ValidationError("Destination is required.")
        return value

    def validate_departure_time(self, value):
        dep_utc = value.astimezone(dt_timezone.utc) if value.tzinfo else value.replace(tzinfo=dt_timezone.utc)
        now_utc = timezone.now()
        if dep_utc < now_utc - timedelta(minutes=5):
            raise serializers.ValidationError(
                "Departure time cannot be in the past."
            )
        return value

    def validate(self, attrs):
        origin = attrs.get("origin")
        destination = attrs.get("destination")
        if isinstance(origin, str) and isinstance(destination, str):
            if origin.strip().lower() == destination.strip().lower():
                raise serializers.ValidationError(
                    {"destination": "Origin and destination must be different."}
                )
        elif origin == destination:
            raise serializers.ValidationError(
                {"destination": "Origin and destination must be different."}
            )
        return attrs


class HeatmapRequestSerializer(serializers.Serializer):
    """Input validation for POST /api/heatmap."""

    route_geometries = serializers.ListField(
        child=serializers.DictField(),
        min_length=1,
    )
    departure_time = serializers.DateTimeField()
    load_weight_lb = serializers.FloatField(min_value=0.01)
