"""Corridor weather heatmap grid generator."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any

from .risk import assess_risk
from .weather import fetch_hourly_series_for_points

MILES_PER_DEG_LAT = 69.0
MAX_GRID_POINTS = 280


def _approx_deg_per_mile_lon(lat: float) -> float:
    return 1.0 / max(15.0, MILES_PER_DEG_LAT * math.cos(math.radians(lat)))


def _point_to_segment_dist_miles(
    px: float, py: float, ax: float, ay: float, bx: float, by: float, mid_lat: float
) -> float:
    """Approximate distance in miles from point (px, py) to segment (ax, ay)-(bx, by)."""
    cos_lat = max(0.2, math.cos(math.radians(mid_lat)))
    dx = (bx - ax) * cos_lat
    dy = by - ay
    if dx == 0 and dy == 0:
        return math.hypot((px - ax) * cos_lat, py - ay) * MILES_PER_DEG_LAT
    t = max(0.0, min(1.0, (((px - ax) * cos_lat) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    proj_x = ax + t * (bx - ax)
    proj_y = ay + t * (by - ay)
    return math.hypot((px - proj_x) * cos_lat, py - proj_y) * MILES_PER_DEG_LAT


def build_corridor_heatmap(
    route_geometries: list[dict[str, Any]],
    departure_time: datetime,
    load_weight_lb: float,
    buffer_miles: float = 30.0,
) -> dict[str, Any]:
    """Generate a GeoJSON FeatureCollection of corridor points with h0..h47 risk weights."""
    # Downsample route vertices for fast distance checks
    sampled_segments: list[tuple[float, float, float, float]] = []
    all_lons: list[float] = []
    all_lats: list[float] = []

    for geom in route_geometries:
        coords = geom.get("coordinates", [])
        if len(coords) < 2:
            continue
        step = max(1, len(coords) // 40)
        reduced = coords[::step]
        if reduced[-1] != coords[-1]:
            reduced.append(coords[-1])
        for i in range(len(reduced) - 1):
            ax, ay = reduced[i][0], reduced[i][1]
            bx, by = reduced[i + 1][0], reduced[i + 1][1]
            sampled_segments.append((ax, ay, bx, by))
            all_lons.extend([ax, bx])
            all_lats.extend([ay, by])

    if not all_lons or not all_lats:
        return {"type": "FeatureCollection", "features": []}

    min_lon, max_lon = min(all_lons), max(all_lons)
    min_lat, max_lat = min(all_lats), max(all_lats)
    mid_lat = (min_lat + max_lat) / 2.0

    lat_pad = buffer_miles / MILES_PER_DEG_LAT
    lon_pad = buffer_miles * _approx_deg_per_mile_lon(mid_lat)
    min_lat -= lat_pad
    max_lat += lat_pad
    min_lon -= lon_pad
    max_lon += lon_pad

    width_miles = (max_lon - min_lon) / _approx_deg_per_mile_lon(mid_lat)
    height_miles = (max_lat - min_lat) * MILES_PER_DEG_LAT
    area_miles = max(100.0, width_miles * height_miles)

    # Adapt spacing so total corridor points stay <= MAX_GRID_POINTS
    spacing_miles = max(15.0, math.sqrt(area_miles / (MAX_GRID_POINTS * 2.2)))

    grid_points: list[tuple[float, float]] = []  # (lat, lon)
    lat_step = spacing_miles / MILES_PER_DEG_LAT
    lon_step = spacing_miles * _approx_deg_per_mile_lon(mid_lat)

    lat = min_lat
    while lat <= max_lat and len(grid_points) < MAX_GRID_POINTS:
        lon = min_lon
        while lon <= max_lon and len(grid_points) < MAX_GRID_POINTS:
            # Keep point if within buffer_miles of any route segment
            if any(
                _point_to_segment_dist_miles(lon, lat, ax, ay, bx, by, mid_lat) <= buffer_miles
                for ax, ay, bx, by in sampled_segments
            ):
                grid_points.append((round(lat, 4), round(lon, 4)))
            lon += lon_step
        lat += lat_step

    if not grid_points:
        return {"type": "FeatureCollection", "features": []}

    series_list = fetch_hourly_series_for_points(grid_points, departure_time, hours=48)

    features: list[dict[str, Any]] = []
    for (lat, lon), series in zip(grid_points, series_list):
        props: dict[str, float] = {}
        for h_idx, sample in enumerate(series):
            assessment = assess_risk(
                sample.wind_mph,
                sample.rain_in_hr,
                sample.snow_in_hr,
                load_weight_lb,
            )
            # Normalize 0..4 -> 0.0..1.0 for Mapbox heatmap-weight
            props[f"h{h_idx}"] = round(int(assessment.level) / 4.0, 2)

        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": props,
            }
        )

    return {"type": "FeatureCollection", "features": features}
