"""Pure risk-assessment functions for weather-aware truck routing.

No I/O is performed in this module. All thresholds and load rules are
deterministic and documented in README.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class RiskLevel(IntEnum):
    """Discrete risk levels ordered from safest (0) to impassable (4)."""

    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


RISK_LABELS: dict[RiskLevel, str] = {
    RiskLevel.LOW: "Low",
    RiskLevel.MODERATE: "Moderate",
    RiskLevel.HIGH: "High",
    RiskLevel.SEVERE: "Severe",
    RiskLevel.NO_TRAVEL: "No Travel",
}


@dataclass(frozen=True)
class RiskAssessment:
    """Result of evaluating weather + load weight at a single point/hour."""

    level: RiskLevel
    label: str
    driver_condition: str
    rule: str


def _wind_level(wind_mph: float) -> RiskLevel:
    """Classify sustained wind speed (mph).

    Thresholds (lower bound inclusive, upper bound exclusive):
      < 25       -> Low
      25 - <35   -> Moderate
      35 - <45   -> High
      45 - <55   -> Severe
      >= 55      -> NoTravel
    """
    if wind_mph >= 55.0:
        return RiskLevel.NO_TRAVEL
    if wind_mph >= 45.0:
        return RiskLevel.SEVERE
    if wind_mph >= 35.0:
        return RiskLevel.HIGH
    if wind_mph >= 25.0:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def _rain_level(rain_in_hr: float) -> RiskLevel:
    """Classify rainfall rate (in/hr).

    Thresholds:
      < 0.10         -> Low
      0.10 - 0.25    -> Moderate (inclusive of 0.10 and 0.25)
      > 0.25 - 0.50  -> High (inclusive of 0.50)
      > 0.50 - 1.00  -> Severe (inclusive of 1.00)
      > 1.00         -> NoTravel
    """
    if rain_in_hr > 1.00:
        return RiskLevel.NO_TRAVEL
    if rain_in_hr > 0.50:
        return RiskLevel.SEVERE
    if rain_in_hr > 0.25:
        return RiskLevel.HIGH
    if rain_in_hr >= 0.10:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def _snow_level(snow_in_hr: float) -> RiskLevel:
    """Classify snowfall rate (in/hr).

    Thresholds:
      < 0.5        -> Low
      0.5 - 1.0    -> Moderate (inclusive of 0.5 and 1.0)
      > 1.0 - 2.0  -> High (inclusive of 2.0)
      > 2.0 - 3.0  -> Severe (inclusive of 3.0)
      > 3.0        -> NoTravel
    """
    if snow_in_hr > 3.0:
        return RiskLevel.NO_TRAVEL
    if snow_in_hr > 2.0:
        return RiskLevel.SEVERE
    if snow_in_hr > 1.0:
        return RiskLevel.HIGH
    if snow_in_hr >= 0.5:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def assess_risk(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    load_weight_lb: float,
) -> RiskAssessment:
    """Compute final risk level, driving condition, and explanation rule.

    Base level = max(wind_level, rain_level, snow_level).
    Load rules applied on top:
      - wind >= 55 mph -> NoTravel for any load
      - wind 45-54.999... mph (i.e. 45 <= wind < 55) AND load > 30,000 lb -> NoTravel
      - wind 35-44.999... mph (i.e. 35 <= wind < 45) AND load > 40,000 lb -> Severe
    """
    w_lvl = _wind_level(wind_mph)
    r_lvl = _rain_level(rain_in_hr)
    s_lvl = _snow_level(snow_in_hr)

    base_level = max(w_lvl, r_lvl, s_lvl)

    # Determine which base condition drove base_level
    if base_level == w_lvl and w_lvl > RiskLevel.LOW:
        base_driver = "wind"
        base_rule = f"Wind {wind_mph:.1f} mph -> {RISK_LABELS[w_lvl]}"
    elif base_level == s_lvl and s_lvl > RiskLevel.LOW:
        base_driver = "snow"
        base_rule = f"Snow {snow_in_hr:.2f} in/hr -> {RISK_LABELS[s_lvl]}"
    elif base_level == r_lvl and r_lvl > RiskLevel.LOW:
        base_driver = "rain"
        base_rule = f"Rain {rain_in_hr:.2f} in/hr -> {RISK_LABELS[r_lvl]}"
    else:
        base_driver = "none"
        base_rule = "All weather conditions within Low thresholds"

    final_level = base_level
    driver = base_driver
    rule = base_rule

    # Apply load-weight escalation rules
    if wind_mph >= 55.0:
        final_level = RiskLevel.NO_TRAVEL
        driver = "wind"
        rule = f"Wind {wind_mph:.1f} mph >= 55 mph (No Travel for any load)"
    elif 45.0 <= wind_mph < 55.0 and load_weight_lb > 30000.0:
        if RiskLevel.NO_TRAVEL > final_level:
            final_level = RiskLevel.NO_TRAVEL
            driver = "wind+load"
            rule = (
                f"Wind {wind_mph:.1f} mph (45-54 mph) with load "
                f"{load_weight_lb:,.0f} lb (> 30,000 lb) -> No Travel"
            )
    elif 35.0 <= wind_mph < 45.0 and load_weight_lb > 40000.0:
        if RiskLevel.SEVERE > final_level:
            final_level = RiskLevel.SEVERE
            driver = "wind+load"
            rule = (
                f"Wind {wind_mph:.1f} mph (35-44 mph) with load "
                f"{load_weight_lb:,.0f} lb (> 40,000 lb) -> Severe"
            )

    return RiskAssessment(
        level=final_level,
        label=RISK_LABELS[final_level],
        driver_condition=driver,
        rule=rule,
    )
