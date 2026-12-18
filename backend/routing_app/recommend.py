"""Route risk summarization, ranking, and plain-English recommendation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .risk import RiskLevel


@dataclass(frozen=True)
class RouteSummary:
    """Aggregated risk and travel metrics for a single route."""

    route_id: str
    low_miles: float
    moderate_miles: float
    high_miles: float
    severe_miles: float
    no_travel_miles: float
    avg_risk: float
    duration_minutes: float
    has_no_travel: bool
    risk_breakdown: dict[str, float]


@dataclass(frozen=True)
class RecommendationResult:
    """Final route ranking and recommendation explanation."""

    recommended_route_id: str
    reason: str
    no_safe_route: bool
    ranked_route_ids: list[str]
    summaries: dict[str, RouteSummary]


def summarize_route(route: dict[str, Any]) -> RouteSummary:
    """Compute mile-weighted risk stats for a route dict."""
    route_id = str(route["id"])
    checkpoints = route.get("checkpoints", [])
    duration_minutes = float(route.get("duration_minutes", 0.0))

    miles_by_level: dict[int, float] = {
        RiskLevel.LOW: 0.0,
        RiskLevel.MODERATE: 0.0,
        RiskLevel.HIGH: 0.0,
        RiskLevel.SEVERE: 0.0,
        RiskLevel.NO_TRAVEL: 0.0,
    }

    total_covered_miles = 0.0
    weighted_risk_sum = 0.0
    has_no_travel = False

    for cp in checkpoints:
        level = int(cp["risk_level"])
        seg_miles = float(cp.get("segment_miles", 0.0))
        if level == RiskLevel.NO_TRAVEL:
            has_no_travel = True
        if level in miles_by_level:
            miles_by_level[level] += seg_miles
        total_covered_miles += seg_miles
        weighted_risk_sum += level * seg_miles

    avg_risk = (
        round(weighted_risk_sum / total_covered_miles, 3)
        if total_covered_miles > 0.0
        else 0.0
    )

    low_m = round(miles_by_level[RiskLevel.LOW], 1)
    mod_m = round(miles_by_level[RiskLevel.MODERATE], 1)
    high_m = round(miles_by_level[RiskLevel.HIGH], 1)
    sev_m = round(miles_by_level[RiskLevel.SEVERE], 1)
    nt_m = round(miles_by_level[RiskLevel.NO_TRAVEL], 1)

    return RouteSummary(
        route_id=route_id,
        low_miles=low_m,
        moderate_miles=mod_m,
        high_miles=high_m,
        severe_miles=sev_m,
        no_travel_miles=nt_m,
        avg_risk=avg_risk,
        duration_minutes=round(duration_minutes, 1),
        has_no_travel=has_no_travel,
        risk_breakdown={
            "Low": low_m,
            "Moderate": mod_m,
            "High": high_m,
            "Severe": sev_m,
            "No Travel": nt_m,
        },
    )


def _rank_key(summary: RouteSummary) -> tuple[bool, float, float, float, float]:
    return (
        summary.has_no_travel,
        summary.severe_miles,
        summary.high_miles,
        summary.avg_risk,
        summary.duration_minutes,
    )


def _build_reason(
    best: RouteSummary,
    others: list[RouteSummary],
    no_safe_route: bool,
) -> str:
    if no_safe_route:
        return (
            f"Warning: All routes contain No Travel conditions. "
            f"Route {best.route_id} is the least severe option "
            f"({best.no_travel_miles:.0f} No Travel mi, {best.severe_miles:.0f} Severe mi)."
        )

    if not others:
        return f"Route {best.route_id} is the only available safe route."

    if any(o.has_no_travel for o in others) and not all(o.has_no_travel for o in others):
        safe_others = [o for o in others if not o.has_no_travel]
        if not safe_others:
            return (
                f"Route {best.route_id} avoids No Travel conditions "
                f"present on the alternative routes."
            )
        compare_pool = safe_others
    else:
        compare_pool = others

    # Find the primary tie-breaker that separated best from compare_pool
    if any(o.severe_miles > best.severe_miles for o in compare_pool):
        other_vals = " and ".join(f"{o.severe_miles:.0f}" for o in others)
        return f"Fewest Severe miles: {best.severe_miles:.0f} vs {other_vals}."

    if any(o.high_miles > best.high_miles for o in compare_pool):
        other_vals = " and ".join(f"{o.high_miles:.0f}" for o in others)
        return f"Fewest High-risk miles: {best.high_miles:.0f} vs {other_vals}."

    if any(o.avg_risk > best.avg_risk for o in compare_pool):
        other_vals = " and ".join(f"{o.avg_risk:.2f}" for o in others)
        return f"Lowest average route risk: {best.avg_risk:.2f} vs {other_vals}."

    other_vals = " and ".join(f"{o.duration_minutes:.0f} min" for o in others)
    return f"Fastest safe route: {best.duration_minutes:.0f} min vs {other_vals}."


def recommend_routes(routes: list[dict[str, Any]]) -> RecommendationResult:
    """Rank routes and select the safest recommended route."""
    if not routes:
        raise ValueError("At least one route is required for recommendation.")

    summaries = {str(r["id"]): summarize_route(r) for r in routes}
    ranked = sorted(summaries.values(), key=_rank_key)

    best = ranked[0]
    others = ranked[1:]
    no_safe_route = all(s.has_no_travel for s in ranked)
    reason = _build_reason(best, others, no_safe_route)

    return RecommendationResult(
        recommended_route_id=best.route_id,
        reason=reason,
        no_safe_route=no_safe_route,
        ranked_route_ids=[s.route_id for s in ranked],
        summaries=summaries,
    )
