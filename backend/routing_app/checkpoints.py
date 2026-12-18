"""Checkpoint placement and per-segment ETA interpolation along a route."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

METERS_PER_MILE = 1609.344


@dataclass
class Checkpoint:
    """A sampled point along a route with interpolated ETA and segment coverage."""

    index: int
    mile_marker: float
    segment_miles: float
    lon: float
    lat: float
    eta: datetime


def _haversine_miles(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 3958.8
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def build_checkpoints(
    geometry: dict[str, Any],
    segment_durations_sec: list[float],
    segment_distances_m: list[float],
    total_distance_miles: float,
    total_duration_minutes: float,
    departure_time: datetime,
    interval_miles: float = 25.0,
) -> list[Checkpoint]:
    """Place checkpoints every `interval_miles` plus origin (0) and destination.

    Uses per-segment durations from Mapbox annotations to interpolate exact
    cumulative travel time at each checkpoint.
    """
    coords: list[list[float]] = geometry.get("coordinates", [])
    if len(coords) < 2:
        return []

    num_segments = len(coords) - 1
    use_annotations = (
        len(segment_durations_sec) == num_segments
        and len(segment_distances_m) == num_segments
    )

    # Build cumulative distance (miles) and cumulative duration (seconds) at each vertex
    cum_miles: list[float] = [0.0]
    cum_secs: list[float] = [0.0]

    if use_annotations:
        for i in range(num_segments):
            cum_miles.append(cum_miles[-1] + segment_distances_m[i] / METERS_PER_MILE)
            cum_secs.append(cum_secs[-1] + segment_durations_sec[i])
    else:
        # Fallback if annotations are missing: compute haversine distances
        raw_dists = [
            _haversine_miles(coords[i][0], coords[i][1], coords[i + 1][0], coords[i + 1][1])
            for i in range(num_segments)
        ]
        raw_total = sum(raw_dists) or 1.0
        total_secs = total_duration_minutes * 60.0
        for d in raw_dists:
            cum_miles.append(cum_miles[-1] + d)
            cum_secs.append(cum_secs[-1] + total_secs * (d / raw_total))

    actual_total_miles = cum_miles[-1] if cum_miles[-1] > 0 else total_distance_miles

    # Target mile markers: 0, interval, 2*interval, ..., and actual_total_miles
    targets: list[float] = [0.0]
    m = interval_miles
    while m < actual_total_miles - 0.5:
        targets.append(m)
        m += interval_miles
    targets.append(actual_total_miles)

    raw_points: list[tuple[float, float, float, datetime]] = []
    seg_idx = 0
    for target_mile in targets:
        while seg_idx < num_segments - 1 and cum_miles[seg_idx + 1] < target_mile:
            seg_idx += 1

        m0, m1 = cum_miles[seg_idx], cum_miles[seg_idx + 1]
        s0, s1 = cum_secs[seg_idx], cum_secs[seg_idx + 1]
        lon0, lat0 = coords[seg_idx][0], coords[seg_idx][1]
        lon1, lat1 = coords[seg_idx + 1][0], coords[seg_idx + 1][1]

        span = m1 - m0
        frac = (target_mile - m0) / span if span > 1e-9 else 0.0
        frac = max(0.0, min(1.0, frac))

        lon = lon0 + frac * (lon1 - lon0)
        lat = lat0 + frac * (lat1 - lat0)
        elapsed_sec = s0 + frac * (s1 - s0)
        eta = departure_time + timedelta(seconds=elapsed_sec)
        raw_points.append((round(target_mile, 2), lon, lat, eta))

    checkpoints: list[Checkpoint] = []
    for idx, (mile_m, lon, lat, eta) in enumerate(raw_points):
        if idx < len(raw_points) - 1:
            seg_miles = max(0.0, raw_points[idx + 1][0] - mile_m)
        else:
            seg_miles = 0.0
        checkpoints.append(
            Checkpoint(
                index=idx,
                mile_marker=mile_m,
                segment_miles=round(seg_miles, 2),
                lon=round(lon, 5),
                lat=round(lat, 5),
                eta=eta,
            )
        )

    return checkpoints
