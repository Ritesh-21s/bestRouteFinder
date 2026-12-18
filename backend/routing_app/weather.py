"""Open-Meteo weather client with batching, concurrency, TTL cache, and retries."""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import httpx
from django.conf import settings

logger = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 900  # 15 minutes
BATCH_SIZE = 100
MAX_RETRIES = 3

# In-memory TTL cache: (round(lat, 2), round(lon, 2), hour_iso) -> (expires_at, WeatherSample)
_WEATHER_CACHE: dict[tuple[float, float, str], tuple[float, "WeatherSample"]] = {}


class WeatherError(Exception):
    """Raised when Open-Meteo API fails after retries."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class WeatherSample:
    """Hourly weather values at a coordinate."""

    wind_mph: float
    rain_in_hr: float
    snow_in_hr: float
    forecast_time: str


def _parse_open_meteo_response(payload: Any) -> list[dict[str, Any]]:
    """Normalize single-location dict or multi-location list into a list."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        return [payload]
    raise WeatherError("Unexpected Open-Meteo response format.")


def _fetch_batch(coords: list[tuple[float, float]]) -> list[dict[str, Any]]:
    """Fetch 3-day hourly forecast for up to BATCH_SIZE (lat, lon) pairs with retries."""
    lats = ",".join(f"{lat:.4f}" for lat, _ in coords)
    lons = ",".join(f"{lon:.4f}" for _, lon in coords)
    params = {
        "latitude": lats,
        "longitude": lons,
        "hourly": "wind_speed_10m,rain,snowfall",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "forecast_days": 3,
        "timezone": "UTC",
    }

    last_exc: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.get(settings.OPEN_METEO_BASE_URL, params=params)
                resp.raise_for_status()
                return _parse_open_meteo_response(resp.json())
        except (httpx.HTTPError, ValueError) as exc:
            last_exc = exc
            logger.warning("Open-Meteo batch attempt %d failed: %s", attempt, exc)
            if attempt < MAX_RETRIES:
                is_rate_limit = isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 429
                time.sleep(1.5 * attempt if is_rate_limit else 0.4 * attempt)

    raise WeatherError(f"Open-Meteo API failed after {MAX_RETRIES} attempts: {last_exc}")


def _hour_key(dt: datetime) -> str:
    dt_utc = dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    return dt_utc.strftime("%Y-%m-%dT%H:00")


def _nearest_hour_index(times: list[str], target_dt: datetime) -> tuple[int, bool]:
    """Return (index, clamped) for the hourly timestamp nearest to target_dt."""
    if not times:
        return 0, True

    target_utc = (
        target_dt.astimezone(timezone.utc)
        if target_dt.tzinfo
        else target_dt.replace(tzinfo=timezone.utc)
    )
    parsed = [
        datetime.strptime(t, "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
        for t in times
    ]

    if target_utc > parsed[-1]:
        return len(parsed) - 1, True
    if target_utc < parsed[0]:
        return 0, False

    best_idx = min(
        range(len(parsed)),
        key=lambda i: abs((parsed[i] - target_utc).total_seconds()),
    )
    return best_idx, False


def _mock_weather_sample(
    idx: int, total: int, scenario: str, eta: datetime
) -> tuple[WeatherSample, bool]:
    """Return deterministic weather for WEATHER_MODE=mock scenarios."""
    ts = _hour_key(eta)
    if scenario == "all_no_travel":
        return WeatherSample(60.0, 0.0, 0.0, ts), False
    if scenario == "one_severe":
        # First ~1/3 of checkpoints (Route 1) get Severe wind (48 mph); others Low
        if idx < max(1, total // 3):
            return WeatherSample(48.0, 0.0, 0.0, ts), False
        return WeatherSample(10.0, 0.0, 0.0, ts), False
    # "all_low" or "duration_tie"
    return WeatherSample(10.0, 0.0, 0.0, ts), False


def fetch_weather_for_checkpoints(
    requests_list: list[tuple[float, float, datetime]],
) -> list[tuple[WeatherSample, bool]]:
    """Fetch weather for a list of (lat, lon, eta) tuples.

    Returns a list of (WeatherSample, forecast_clamped) aligned with requests_list.
    """
    if getattr(settings, "WEATHER_MODE", "live") == "mock":
        scenario = getattr(settings, "WEATHER_MOCK_SCENARIO", "all_low")
        total = len(requests_list)
        return [
            _mock_weather_sample(i, total, scenario, eta)
            for i, (_, _, eta) in enumerate(requests_list)
        ]
    now = time.time()
    results: list[tuple[WeatherSample, bool] | None] = [None] * len(requests_list)
    missing_indices: list[int] = []
    missing_coords: list[tuple[float, float]] = []

    for idx, (lat, lon, eta) in enumerate(requests_list):
        cache_key = (round(lat, 2), round(lon, 2), _hour_key(eta))
        cached = _WEATHER_CACHE.get(cache_key)
        if cached and cached[0] > now:
            results[idx] = (cached[1], False)
        else:
            missing_indices.append(idx)
            missing_coords.append((round(lat, 2), round(lon, 2)))

    if missing_coords:
        # Deduplicate coordinates to minimize Open-Meteo calls
        unique_coords = list(dict.fromkeys(missing_coords))
        batches = [
            unique_coords[i : i + BATCH_SIZE]
            for i in range(0, len(unique_coords), BATCH_SIZE)
        ]

        coord_to_hourly: dict[tuple[float, float], dict[str, list[Any]]] = {}
        with ThreadPoolExecutor(max_workers=min(2, len(batches))) as pool:
            future_map = {pool.submit(_fetch_batch, b): b for b in batches}
            for future in as_completed(future_map):
                batch_coords = future_map[future]
                batch_data = future.result()
                for coord, item in zip(batch_coords, batch_data):
                    coord_to_hourly[coord] = item.get("hourly", {})

        expires_at = time.time() + CACHE_TTL_SECONDS
        for idx in missing_indices:
            lat, lon, eta = requests_list[idx]
            coord = (round(lat, 2), round(lon, 2))
            hourly = coord_to_hourly.get(coord, {})
            times = hourly.get("time", [])
            winds = hourly.get("wind_speed_10m", [])
            rains = hourly.get("rain", [])
            snows = hourly.get("snowfall", [])

            if not times:
                sample = WeatherSample(0.0, 0.0, 0.0, _hour_key(eta))
                results[idx] = (sample, True)
                continue

            h_idx, clamped = _nearest_hour_index(times, eta)
            sample = WeatherSample(
                wind_mph=float(winds[h_idx] or 0.0),
                rain_in_hr=float(rains[h_idx] or 0.0),
                snow_in_hr=float(snows[h_idx] or 0.0),
                forecast_time=times[h_idx],
            )
            if not clamped:
                _WEATHER_CACHE[(coord[0], coord[1], _hour_key(eta))] = (expires_at, sample)
            results[idx] = (sample, clamped)

    return [r for r in results if r is not None]


def fetch_hourly_series_for_points(
    points: list[tuple[float, float]],
    start_time: datetime,
    hours: int = 48,
) -> list[list[WeatherSample]]:
    """Fetch `hours` hourly WeatherSamples starting at `start_time` for each (lat, lon)."""
    if not points:
        return []

    batches = [
        points[i : i + BATCH_SIZE] for i in range(0, len(points), BATCH_SIZE)
    ]
    all_hourly: list[dict[str, list[Any]]] = [{} for _ in points]

    with ThreadPoolExecutor(max_workers=min(2, len(batches))) as pool:
        future_map = {
            pool.submit(_fetch_batch, b): i * BATCH_SIZE for i, b in enumerate(batches)
        }
        for future in as_completed(future_map):
            offset = future_map[future]
            batch_data = future.result()
            for j, item in enumerate(batch_data):
                all_hourly[offset + j] = item.get("hourly", {})

    series_per_point: list[list[WeatherSample]] = []
    for hourly in all_hourly:
        times = hourly.get("time", [])
        winds = hourly.get("wind_speed_10m", [])
        rains = hourly.get("rain", [])
        snows = hourly.get("snowfall", [])
        start_idx, _ = _nearest_hour_index(times, start_time)

        point_series: list[WeatherSample] = []
        for h in range(hours):
            idx = min(start_idx + h, len(times) - 1) if times else 0
            if times:
                point_series.append(
                    WeatherSample(
                        wind_mph=float(winds[idx] or 0.0),
                        rain_in_hr=float(rains[idx] or 0.0),
                        snow_in_hr=float(snows[idx] or 0.0),
                        forecast_time=times[idx],
                    )
                )
            else:
                point_series.append(WeatherSample(0.0, 0.0, 0.0, ""))
        series_per_point.append(point_series)

    return series_per_point
