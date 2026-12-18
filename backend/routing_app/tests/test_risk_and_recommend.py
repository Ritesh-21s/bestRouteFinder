"""Unit tests for risk.py and recommend.py."""

import pytest

from routing_app.recommend import recommend_routes
from routing_app.risk import RiskLevel, assess_risk


class TestWindThresholds:
    def test_wind_below_25_is_low(self):
        assert assess_risk(24.9, 0.0, 0.0, 20000).level == RiskLevel.LOW

    def test_wind_25_is_moderate(self):
        assert assess_risk(25.0, 0.0, 0.0, 20000).level == RiskLevel.MODERATE

    def test_wind_34_9_is_moderate(self):
        assert assess_risk(34.9, 0.0, 0.0, 20000).level == RiskLevel.MODERATE

    def test_wind_35_is_high(self):
        assert assess_risk(35.0, 0.0, 0.0, 20000).level == RiskLevel.HIGH

    def test_wind_44_9_is_high(self):
        assert assess_risk(44.9, 0.0, 0.0, 20000).level == RiskLevel.HIGH

    def test_wind_45_is_severe(self):
        assert assess_risk(45.0, 0.0, 0.0, 20000).level == RiskLevel.SEVERE

    def test_wind_54_9_is_severe(self):
        assert assess_risk(54.9, 0.0, 0.0, 20000).level == RiskLevel.SEVERE

    def test_wind_55_is_no_travel_any_load(self):
        assert assess_risk(55.0, 0.0, 0.0, 1000).level == RiskLevel.NO_TRAVEL
        assert assess_risk(55.0, 0.0, 0.0, 45000).level == RiskLevel.NO_TRAVEL


class TestRainThresholds:
    def test_rain_below_0_10_is_low(self):
        assert assess_risk(0.0, 0.09, 0.0, 20000).level == RiskLevel.LOW

    def test_rain_0_10_to_0_25_is_moderate(self):
        assert assess_risk(0.0, 0.10, 0.0, 20000).level == RiskLevel.MODERATE
        assert assess_risk(0.0, 0.25, 0.0, 20000).level == RiskLevel.MODERATE

    def test_rain_above_0_25_to_0_50_is_high(self):
        assert assess_risk(0.0, 0.26, 0.0, 20000).level == RiskLevel.HIGH
        assert assess_risk(0.0, 0.50, 0.0, 20000).level == RiskLevel.HIGH

    def test_rain_above_0_50_to_1_00_is_severe(self):
        assert assess_risk(0.0, 0.51, 0.0, 20000).level == RiskLevel.SEVERE
        assert assess_risk(0.0, 1.00, 0.0, 20000).level == RiskLevel.SEVERE

    def test_rain_above_1_00_is_no_travel(self):
        assert assess_risk(0.0, 1.01, 0.0, 20000).level == RiskLevel.NO_TRAVEL


class TestSnowThresholds:
    def test_snow_below_0_5_is_low(self):
        assert assess_risk(0.0, 0.0, 0.49, 20000).level == RiskLevel.LOW

    def test_snow_0_5_to_1_0_is_moderate(self):
        assert assess_risk(0.0, 0.0, 0.5, 20000).level == RiskLevel.MODERATE
        assert assess_risk(0.0, 0.0, 1.0, 20000).level == RiskLevel.MODERATE

    def test_snow_above_1_0_to_2_0_is_high(self):
        assert assess_risk(0.0, 0.0, 1.01, 20000).level == RiskLevel.HIGH
        assert assess_risk(0.0, 0.0, 2.0, 20000).level == RiskLevel.HIGH

    def test_snow_above_2_0_to_3_0_is_severe(self):
        assert assess_risk(0.0, 0.0, 2.01, 20000).level == RiskLevel.SEVERE
        assert assess_risk(0.0, 0.0, 3.0, 20000).level == RiskLevel.SEVERE

    def test_snow_above_3_0_is_no_travel(self):
        assert assess_risk(0.0, 0.0, 3.01, 20000).level == RiskLevel.NO_TRAVEL


class TestLoadRules:
    def test_wind_54_with_30000_lb_is_severe(self):
        res = assess_risk(54.0, 0.0, 0.0, 30000)
        assert res.level == RiskLevel.SEVERE

    def test_wind_54_with_30001_lb_is_no_travel(self):
        res = assess_risk(54.0, 0.0, 0.0, 30001)
        assert res.level == RiskLevel.NO_TRAVEL
        assert res.driver_condition == "wind+load"

    def test_wind_44_with_40000_lb_is_high(self):
        res = assess_risk(44.0, 0.0, 0.0, 40000)
        assert res.level == RiskLevel.HIGH

    def test_wind_44_with_40001_lb_is_severe(self):
        res = assess_risk(44.0, 0.0, 0.0, 40001)
        assert res.level == RiskLevel.SEVERE
        assert res.driver_condition == "wind+load"

    def test_same_weather_different_load_weights(self):
        light = assess_risk(40.0, 0.0, 0.0, 20000)
        heavy = assess_risk(40.0, 0.0, 0.0, 45000)
        assert light.level == RiskLevel.HIGH
        assert heavy.level == RiskLevel.SEVERE


def _make_route(
    route_id: str,
    duration_minutes: float,
    segments: list[tuple[int, float]],
) -> dict:
    return {
        "id": route_id,
        "duration_minutes": duration_minutes,
        "checkpoints": [
            {"risk_level": lvl, "segment_miles": miles} for lvl, miles in segments
        ],
    }


class TestRecommendRoutes:
    def test_excludes_no_travel_route(self):
        r1 = _make_route("1", 300, [(RiskLevel.NO_TRAVEL, 10), (RiskLevel.LOW, 90)])
        r2 = _make_route("2", 400, [(RiskLevel.SEVERE, 50), (RiskLevel.LOW, 50)])
        res = recommend_routes([r1, r2])
        assert res.recommended_route_id == "2"
        assert res.no_safe_route is False

    def test_tie_break_by_severe_miles(self):
        r1 = _make_route("1", 300, [(RiskLevel.SEVERE, 20), (RiskLevel.LOW, 80)])
        r2 = _make_route("2", 350, [(RiskLevel.SEVERE, 5), (RiskLevel.LOW, 95)])
        res = recommend_routes([r1, r2])
        assert res.recommended_route_id == "2"
        assert "Severe" in res.reason

    def test_tie_break_by_high_miles(self):
        r1 = _make_route("1", 300, [(RiskLevel.HIGH, 30), (RiskLevel.LOW, 70)])
        r2 = _make_route("2", 350, [(RiskLevel.HIGH, 10), (RiskLevel.LOW, 90)])
        res = recommend_routes([r1, r2])
        assert res.recommended_route_id == "2"
        assert "High" in res.reason

    def test_tie_break_by_avg_risk(self):
        r1 = _make_route("1", 300, [(RiskLevel.MODERATE, 50), (RiskLevel.LOW, 50)])
        r2 = _make_route("2", 350, [(RiskLevel.MODERATE, 10), (RiskLevel.LOW, 90)])
        res = recommend_routes([r1, r2])
        assert res.recommended_route_id == "2"
        assert "average" in res.reason.lower()

    def test_tie_break_by_duration(self):
        r1 = _make_route("1", 320, [(RiskLevel.LOW, 100)])
        r2 = _make_route("2", 290, [(RiskLevel.LOW, 100)])
        res = recommend_routes([r1, r2])
        assert res.recommended_route_id == "2"
        assert "Fastest" in res.reason

    def test_all_routes_no_travel(self):
        r1 = _make_route("1", 300, [(RiskLevel.NO_TRAVEL, 40), (RiskLevel.LOW, 60)])
        r2 = _make_route("2", 310, [(RiskLevel.NO_TRAVEL, 10), (RiskLevel.LOW, 90)])
        res = recommend_routes([r1, r2])
        assert res.no_safe_route is True
        assert res.recommended_route_id == "2"
        assert "Warning" in res.reason

    def test_tied_zero_severe_and_high_falls_through_to_avg_risk(self):
        r1 = _make_route("1", 300, [(RiskLevel.MODERATE, 4), (RiskLevel.LOW, 96)])
        r2 = _make_route("2", 300, [(RiskLevel.MODERATE, 8), (RiskLevel.LOW, 92)])
        r3 = _make_route("3", 300, [(RiskLevel.HIGH, 10), (RiskLevel.LOW, 90)])
        res = recommend_routes([r1, r2, r3])
        assert res.recommended_route_id == "1"
        assert res.reason.startswith("Lowest average route risk:")
        assert "0.04 vs 0.08 and 0.20" in res.reason
