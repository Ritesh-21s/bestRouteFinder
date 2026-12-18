"""Mapbox Directions and Geocoding integration."""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Any

import httpx
from django.conf import settings

logger = logging.getLogger(__name__)

MAPBOX_DIRECTIONS_URL = "https://api.mapbox.com/directions/v5/mapbox/driving"
MAPBOX_GEOCODING_URL = "https://api.mapbox.com/geocoding/v5/mapbox.places"
METERS_PER_MILE = 1609.344


class RoutingError(Exception):
    """Raised when Mapbox routing or geocoding fails."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass
class RouteOption:
    """Normalized route returned by Mapbox Directions."""

    route_id: str
    geometry: dict[str, Any]  # GeoJSON LineString
    distance_miles: float
    duration_minutes: float
    segment_durations_sec: list[float]
    segment_distances_m: list[float]


def _haversine_miles(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 3958.8
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _route_signature(coords: list[list[float]], num_samples: int = 8) -> list[tuple[float, float]]:
    if not coords:
        return []
    n = len(coords)
    if n <= num_samples:
        return [(round(c[0], 2), round(c[1], 2)) for c in coords]
    step = (n - 1) / (num_samples - 1)
    return [
        (round(coords[int(round(i * step))][0], 2), round(coords[int(round(i * step))][1], 2))
        for i in range(num_samples)
    ]


def _are_routes_similar(coords_a: list[list[float]], coords_b: list[list[float]]) -> bool:
    """Return True if two routes are geometrically very similar (within ~3 miles)."""
    sig_a = _route_signature(coords_a)
    sig_b = _route_signature(coords_b)
    if len(sig_a) != len(sig_b) or not sig_a:
        return False
    avg_dist = sum(
        _haversine_miles(a[0], a[1], b[0], b[1]) for a, b in zip(sig_a, sig_b)
    ) / len(sig_a)
    return avg_dist < 3.0


def geocode_query(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Proxy Mapbox Geocoding API for place autocomplete."""
    token = settings.MAPBOX_ACCESS_TOKEN
    if not token:
        raise RoutingError("MAPBOX_ACCESS_TOKEN is not configured on the server.", 500)

    url = f"{MAPBOX_GEOCODING_URL}/{httpx.URL(query).path}.json"
    # Properly encode query in path
    encoded_q = query.replace("/", " ").strip()
    url = f"{MAPBOX_GEOCODING_URL}/{encoded_q}.json"
    params = {
        "access_token": token,
        "limit": limit,
        "types": "place,postcode,address,locality,region",
        "country": "us,ca,mx",
    }
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPError as exc:
        logger.error("Mapbox geocoding failed: %s", exc)
        raise RoutingError(f"Geocoding request failed: {exc}", 502) from exc

    features = data.get("features", [])
    return [
        {
            "id": f.get("id", ""),
            "place_name": f.get("place_name", ""),
            "center": f.get("center", []),  # [lon, lat]
        }
        for f in features
    ]


def resolve_location(location: str | list[float]) -> tuple[float, float]:
    """Resolve a place name or [lon, lat] pair to (lon, lat)."""
    if isinstance(location, (list, tuple)) and len(location) == 2:
        return float(location[0]), float(location[1])
    if isinstance(location, str):
        # Check if "lon,lat" format
        parts = [p.strip() for p in location.split(",")]
        if len(parts) == 2:
            try:
                return float(parts[0]), float(parts[1])
            except ValueError:
                pass
        results = geocode_query(location, limit=1)
        if not results:
            raise RoutingError(f"Could not geocode location: {location}", 400)
        center = results[0]["center"]
        return float(center[0]), float(center[1])
    raise RoutingError(f"Invalid location format: {location}", 400)


def _fetch_directions(
    waypoints: list[tuple[float, float]],
    alternatives: bool = True,
) -> list[dict[str, Any]]:
    token = settings.MAPBOX_ACCESS_TOKEN
    if not token:
        raise RoutingError("MAPBOX_ACCESS_TOKEN is not configured on the server.", 500)

    coords_str = ";".join(f"{lon:.6f},{lat:.6f}" for lon, lat in waypoints)
    url = f"{MAPBOX_DIRECTIONS_URL}/{coords_str}"
    params = {
        "access_token": token,
        "alternatives": "true" if alternatives else "false",
        "geometries": "geojson",
        "overview": "full",
        "annotations": "duration,distance",
    }
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPError as exc:
        logger.error("Mapbox directions failed: %s", exc)
        raise RoutingError(f"Directions request failed: {exc}", 502) from exc

    if data.get("code") != "Ok" or not data.get("routes"):
        msg = data.get("message", "No routes found between origin and destination.")
        raise RoutingError(msg, 400)
    return data["routes"]


def _parse_mapbox_route(raw: dict[str, Any], route_id: str) -> RouteOption:
    geometry = raw["geometry"]
    distance_miles = round(float(raw["distance"]) / METERS_PER_MILE, 2)
    duration_minutes = round(float(raw["duration"]) / 60.0, 1)

    seg_durations: list[float] = []
    seg_distances: list[float] = []
    for leg in raw.get("legs", []):
        ann = leg.get("annotation", {})
        seg_durations.extend(float(d) for d in ann.get("duration", []))
        seg_distances.extend(float(d) for d in ann.get("distance", []))

    return RouteOption(
        route_id=route_id,
        geometry=geometry,
        distance_miles=distance_miles,
        duration_minutes=duration_minutes,
        segment_durations_sec=seg_durations,
        segment_distances_m=seg_distances,
    )


def fetch_three_routes(
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> tuple[list[RouteOption], str | None]:
    """Fetch up to 3 distinct routes between origin and destination.

    If Mapbox returns fewer than 3 alternatives, requests additional routes
    using perpendicular offset via-waypoints near the midpoint and deduplicates
    by geometry similarity. Returns (routes, note_if_fewer_than_3).
    """
    raw_routes = _fetch_directions([origin, destination], alternatives=True)
    distinct_raw: list[dict[str, Any]] = []

    for r in raw_routes:
        coords = r["geometry"]["coordinates"]
        if not any(_are_routes_similar(coords, d["geometry"]["coordinates"]) for d in distinct_raw):
            distinct_raw.append(r)
        if len(distinct_raw) == 3:
            break

    if len(distinct_raw) < 3:
        # Compute perpendicular offset waypoints near the route midpoint
        base_coords = distinct_raw[0]["geometry"]["coordinates"]
        mid_idx = len(base_coords) // 2
        mid_lon, mid_lat = base_coords[mid_idx][0], base_coords[mid_idx][1]

        dx = destination[0] - origin[0]
        dy = destination[1] - origin[1]
        length = math.hypot(dx, dy) or 1.0
        # Perpendicular unit vector, scaled to ~0.35 deg (~24 miles)
        px, py = -dy / length, dx / length
        for sign in (1.0, -1.0, 2.0, -2.0):
            if len(distinct_raw) >= 3:
                break
            offset = 0.35 * sign
            via = (mid_lon + px * offset, mid_lat + py * offset)
            try:
                extra_routes = _fetch_directions([origin, via, destination], alternatives=False)
                for er in extra_routes:
                    coords = er["geometry"]["coordinates"]
                    if not any(
                        _are_routes_similar(coords, d["geometry"]["coordinates"])
                        for d in distinct_raw
                    ):
                        distinct_raw.append(er)
                        break
            except RoutingError:
                continue

    routes = [
        _parse_mapbox_route(r, route_id=str(idx + 1))
        for idx, r in enumerate(distinct_raw[:3])
    ]

    note = None
    if len(routes) < 3:
        note = f"Only {len(routes)} distinct route(s) available between these locations."

    return routes, note
