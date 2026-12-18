"""API views for /api/plan, /api/heatmap, /api/geocode, and /api/health."""

from __future__ import annotations

import logging
from datetime import timedelta, timezone

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .checkpoints import build_checkpoints
from .heatmap import build_corridor_heatmap
from .recommend import recommend_routes
from .risk import assess_risk
from .routing import RoutingError, fetch_three_routes, geocode_query, resolve_location
from .serializers import HeatmapRequestSerializer, PlanRequestSerializer
from .weather import WeatherError, fetch_weather_for_checkpoints

logger = logging.getLogger(__name__)


@api_view(["GET"])
def health_view(request):
    """Simple healthcheck endpoint for Render."""
    return Response({"status": "ok"})


@api_view(["GET"])
def geocode_view(request):
    """GET /api/geocode?q=... proxying Mapbox Geocoding API."""
    query = request.query_params.get("q", "").strip()
    if len(query) < 2:
        return Response({"results": []})
    try:
        results = geocode_query(query)
        return Response({"results": results})
    except RoutingError as exc:
        return Response({"detail": str(exc)}, status=exc.status_code)


@api_view(["POST"])
def plan_view(request):
    """POST /api/plan: compute 3 weather-aware routes, checkpoints, and recommendation."""
    serializer = PlanRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data
    departure_time = data["departure_time"].astimezone(timezone.utc)
    load_weight_lb = float(data["load_weight_lb"])
    interval_miles = int(data["interval_miles"])

    try:
        origin_coords = resolve_location(data["origin"])
        dest_coords = resolve_location(data["destination"])
        route_options, route_note = fetch_three_routes(origin_coords, dest_coords)
    except RoutingError as exc:
        return Response({"detail": str(exc)}, status=exc.status_code)

    # Build checkpoints for all routes
    all_cp_lists = []
    weather_requests = []
    for r in route_options:
        cps = build_checkpoints(
            geometry=r.geometry,
            segment_durations_sec=r.segment_durations_sec,
            segment_distances_m=r.segment_distances_m,
            total_distance_miles=r.distance_miles,
            total_duration_minutes=r.duration_minutes,
            departure_time=departure_time,
            interval_miles=float(interval_miles),
        )
        all_cp_lists.append(cps)
        for cp in cps:
            weather_requests.append((cp.lat, cp.lon, cp.eta))

    try:
        weather_results = fetch_weather_for_checkpoints(weather_requests)
    except WeatherError as exc:
        return Response({"detail": str(exc)}, status=exc.status_code)

    # Assemble routes with assessed checkpoints
    routes_payload = []
    w_cursor = 0
    for r, cps in zip(route_options, all_cp_lists):
        cp_dicts = []
        for cp in cps:
            sample, clamped = weather_results[w_cursor]
            w_cursor += 1
            assessment = assess_risk(
                wind_mph=sample.wind_mph,
                rain_in_hr=sample.rain_in_hr,
                snow_in_hr=sample.snow_in_hr,
                load_weight_lb=load_weight_lb,
            )
            cp_dicts.append(
                {
                    "index": cp.index,
                    "mile_marker": cp.mile_marker,
                    "segment_miles": cp.segment_miles,
                    "lon": cp.lon,
                    "lat": cp.lat,
                    "eta": cp.eta.isoformat(),
                    "wind_mph": round(sample.wind_mph, 1),
                    "rain_in_hr": round(sample.rain_in_hr, 2),
                    "snow_in_hr": round(sample.snow_in_hr, 2),
                    "forecast_time": sample.forecast_time,
                    "forecast_clamped": clamped,
                    "risk_level": int(assessment.level),
                    "risk_label": assessment.label,
                    "driver_condition": assessment.driver_condition,
                    "rule": assessment.rule,
                }
            )

        arrival_time = departure_time + timedelta(minutes=r.duration_minutes)
        routes_payload.append(
            {
                "id": r.route_id,
                "geometry": r.geometry,
                "distance_miles": r.distance_miles,
                "duration_minutes": r.duration_minutes,
                "arrival_time": arrival_time.isoformat(),
                "checkpoints": cp_dicts,
            }
        )

    rec = recommend_routes(routes_payload)
    for r_dict in routes_payload:
        s = rec.summaries[r_dict["id"]]
        r_dict["summary"] = {
            "low_miles": s.low_miles,
            "moderate_miles": s.moderate_miles,
            "high_miles": s.high_miles,
            "severe_miles": s.severe_miles,
            "no_travel_miles": s.no_travel_miles,
            "avg_risk": s.avg_risk,
            "has_no_travel": s.has_no_travel,
        }
        r_dict["risk_breakdown"] = s.risk_breakdown

    return Response(
        {
            "routes": routes_payload,
            "recommended_route_id": rec.recommended_route_id,
            "recommendation_reason": rec.reason,
            "no_safe_route": rec.no_safe_route,
            "route_note": route_note,
        }
    )


@api_view(["POST"])
def heatmap_view(request):
    """POST /api/heatmap: return GeoJSON corridor grid with h0..h47 risk weights."""
    serializer = HeatmapRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data
    departure_time = data["departure_time"].astimezone(timezone.utc)
    load_weight_lb = float(data["load_weight_lb"])

    try:
        geojson = build_corridor_heatmap(
            route_geometries=data["route_geometries"],
            departure_time=departure_time,
            load_weight_lb=load_weight_lb,
        )
        return Response(geojson)
    except WeatherError as exc:
        return Response({"detail": str(exc)}, status=exc.status_code)
