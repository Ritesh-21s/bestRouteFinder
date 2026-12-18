"""DRF serializers for route planning, heatmap, and geocoding."""

from __future__ import annotations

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


class HeatmapRequestSerializer(serializers.Serializer):
    """Input validation for POST /api/heatmap."""

    route_geometries = serializers.ListField(
        child=serializers.DictField(),
        min_length=1,
    )
    departure_time = serializers.DateTimeField()
    load_weight_lb = serializers.FloatField(min_value=0.01)
