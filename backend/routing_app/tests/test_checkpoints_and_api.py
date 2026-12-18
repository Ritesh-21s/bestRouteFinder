"""Unit tests for checkpoints.py and API views (with mocked external APIs)."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from routing_app.checkpoints import METERS_PER_MILE, build_checkpoints
from routing_app.routing import RouteOption
from routing_app.weather import WeatherSample


class TestCheckpoints:
    def test_spacing_and_per_segment_eta(self):
        # 2 segments: first 50 miles in 3600s (50 mph), second 50 miles in 7200s (25 mph)
        geom = {
            "type": "LineString",
            "coordinates": [[-96.0, 32.0], [-97.0, 33.0], [-98.0, 34.0]],
        }
        seg_dists = [50.0 * METERS_PER_MILE, 50.0 * METERS_PER_MILE]
        seg_durs = [3600.0, 7200.0]
        dep = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)

        cps = build_checkpoints(
            geometry=geom,
            segment_durations_sec=seg_durs,
            segment_distances_m=seg_dists,
            total_distance_miles=100.0,
            total_duration_minutes=180.0,
            departure_time=dep,
            interval_miles=25.0,
        )

        assert [cp.mile_marker for cp in cps] == [0.0, 25.0, 50.0, 75.0, 100.0]
        assert [cp.segment_miles for cp in cps] == [25.0, 25.0, 25.0, 25.0, 0.0]
        assert sum(cp.segment_miles for cp in cps) == pytest.approx(100.0, abs=0.1)
        assert cps[0].eta == dep
        assert cps[1].eta == dep + timedelta(seconds=1800)  # half of first 3600s
        assert cps[2].eta == dep + timedelta(seconds=3600)
        assert cps[3].eta == dep + timedelta(seconds=7200)  # 3600 + half of 7200s
        assert cps[4].eta == dep + timedelta(seconds=10800)


@pytest.mark.django_db
class TestPlanApi:
    @override_settings(MAPBOX_ACCESS_TOKEN="test-token")
    @patch("routing_app.views.fetch_weather_for_checkpoints")
    @patch("routing_app.views.fetch_three_routes")
    @patch("routing_app.views.resolve_location")
    def test_plan_endpoint_returns_3_routes_and_recommendation(
        self, mock_resolve, mock_routes, mock_weather
    ):
        mock_resolve.side_effect = [(-96.8, 32.7), (-104.9, 39.7)]
        geom = {"type": "LineString", "coordinates": [[-96.8, 32.7], [-104.9, 39.7]]}
        mock_routes.return_value = (
            [
                RouteOption("1", geom, 50.0, 60.0, [3600.0], [50.0 * METERS_PER_MILE]),
                RouteOption("2", geom, 55.0, 65.0, [3900.0], [55.0 * METERS_PER_MILE]),
                RouteOption("3", geom, 60.0, 70.0, [4200.0], [60.0 * METERS_PER_MILE]),
            ],
            None,
        )
        mock_weather.side_effect = lambda reqs: [
            (WeatherSample(10.0, 0.0, 0.0, "2026-12-18T12:00"), False)
            for _ in reqs
        ]

        future_dep = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        client = APIClient()
        resp = client.post(
            "/api/plan",
            {
                "origin": "Dallas, TX",
                "destination": "Denver, CO",
                "departure_time": future_dep,
                "load_weight_lb": 42000,
                "interval_miles": 25,
            },
            format="json",
        )
        assert resp.status_code == 200
        body = resp.json()
        assert len(body["routes"]) == 3
        assert body["recommended_route_id"] == "1"
        assert body["no_safe_route"] is False

    def test_plan_validation_rejects_zero_weight(self):
        client = APIClient()
        resp = client.post(
            "/api/plan",
            {
                "origin": "Dallas, TX",
                "destination": "Denver, CO",
                "departure_time": "2026-12-18T12:00:00Z",
                "load_weight_lb": 0,
                "interval_miles": 25,
            },
            format="json",
        )
        assert resp.status_code == 400

    def test_plan_validation_rejects_same_origin_destination(self):
        client = APIClient()
        resp = client.post(
            "/api/plan",
            {
                "origin": "Dallas, TX",
                "destination": "dallas, tx",
                "departure_time": "2026-12-18T12:00:00Z",
                "load_weight_lb": 40000,
                "interval_miles": 25,
            },
            format="json",
        )
        assert resp.status_code == 400

    def test_plan_validation_rejects_past_departure(self):
        client = APIClient()
        resp = client.post(
            "/api/plan",
            {
                "origin": "Dallas, TX",
                "destination": "Denver, CO",
                "departure_time": "2020-01-01T12:00:00Z",
                "load_weight_lb": 40000,
                "interval_miles": 25,
            },
            format="json",
        )
        assert resp.status_code == 400
