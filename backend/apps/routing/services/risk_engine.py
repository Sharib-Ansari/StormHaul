"""
Weather risk classification and cargo-weight rule engine.

Implements the exact Spotter assessment weather thresholds and load-weight overrides,
plus strict separation between No Travel and Unknown forecast conditions.
"""

RISK_LEVELS = ("Low", "Moderate", "High", "Severe", "No Travel")
UNKNOWN_RISK_LEVEL = "Unknown"

RISK_SCORES = {
    "Low": 0,
    "Moderate": 1,
    "High": 2,
    "Severe": 3,
    "No Travel": 4,
}

SCORE_TO_LABEL = {score: label for label, score in RISK_SCORES.items()}

# Consistent heatmap severity weights (Unknown is represented separately as None).
HEATMAP_INTENSITY = {
    "Low": 0.00,
    "Moderate": 0.25,
    "High": 0.50,
    "Severe": 0.75,
    "No Travel": 1.00,
}


def calculate_liquid_rain_in_hr(
    rain_in_hr: float,
    showers_in_hr: float,
) -> float:
    """
    Compute total liquid rainfall intensity (in/hr) as rain + showers.

    Open-Meteo splits large-scale stratiform rain (`rain`) from convective
    precipitation (`showers`); summing both handles global and regional models
    consistently while keeping snowfall strictly separate. Missing measurements
    (None) are rejected so unavailable weather is never silently treated as 0.0.
    """
    if rain_in_hr is None or showers_in_hr is None:
        raise ValueError(
            "Both rain_in_hr and showers_in_hr are required; missing values cannot be treated as zero."
        )
    rain_val = float(rain_in_hr)
    showers_val = float(showers_in_hr)
    if rain_val < 0.0 or showers_val < 0.0:
        raise ValueError("Rainfall and shower rates cannot be negative.")
    return rain_val + showers_val


def classify_wind_risk(wind_mph: float, load_weight_lbs: float) -> tuple[str, bool]:
    """
    Classify wind risk and apply cargo load-weight escalation rules.

    Returns (risk_level, load_rule_applied):
    - >= 55 mph             -> No Travel (for any load)
    - 45 to <55 mph         -> Severe; escalated to No Travel if load > 30,000 lb
    - 35 to <45 mph         -> High; escalated to Severe if load > 40,000 lb
    - 25 to <35 mph         -> Moderate
    - < 25 mph              -> Low
    """
    if wind_mph < 0.0:
        raise ValueError("wind_mph cannot be negative.")
    if load_weight_lbs < 0.0:
        raise ValueError("load_weight_lbs cannot be negative.")

    if wind_mph >= 55.0:
        return ("No Travel", False)
    if wind_mph >= 45.0:
        if load_weight_lbs > 30000.0:
            return ("No Travel", True)
        return ("Severe", False)
    if wind_mph >= 35.0:
        if load_weight_lbs > 40000.0:
            return ("Severe", True)
        return ("High", False)
    if wind_mph >= 25.0:
        return ("Moderate", False)
    return ("Low", False)


def classify_rain_risk(liquid_rain_in_hr: float) -> str:
    """
    Classify liquid rainfall intensity (in/hr):
    - < 0.10        -> Low
    - 0.10 to <0.25 -> Moderate
    - 0.25 to <0.50 -> High
    - 0.50 to <=1.0 -> Severe
    - > 1.00        -> No Travel
    """
    if liquid_rain_in_hr < 0.0:
        raise ValueError("liquid_rain_in_hr cannot be negative.")

    if liquid_rain_in_hr > 1.00:
        return "No Travel"
    if liquid_rain_in_hr >= 0.50:
        return "Severe"
    if liquid_rain_in_hr >= 0.25:
        return "High"
    if liquid_rain_in_hr >= 0.10:
        return "Moderate"
    return "Low"


def classify_snow_risk(snow_in_hr: float) -> str:
    """
    Classify snowfall intensity (in/hr):
    - < 0.5        -> Low
    - 0.5 to <1.0  -> Moderate
    - 1.0 to <2.0  -> High
    - 2.0 to <=3.0 -> Severe
    - > 3.0        -> No Travel
    """
    if snow_in_hr < 0.0:
        raise ValueError("snow_in_hr cannot be negative.")

    if snow_in_hr > 3.0:
        return "No Travel"
    if snow_in_hr >= 2.0:
        return "Severe"
    if snow_in_hr >= 1.0:
        return "High"
    if snow_in_hr >= 0.5:
        return "Moderate"
    return "Low"


def evaluate_checkpoint_risk(weather: dict | None, load_weight_lbs: float) -> dict:
    """
    Evaluate combined risk at a single checkpoint (or grid point).

    Returns Unknown when forecast data is unavailable or incomplete so missing
    forecasts are never disguised as safe Low-risk conditions.
    """
    if load_weight_lbs < 0.0:
        raise ValueError("load_weight_lbs cannot be negative.")

    if not weather or weather.get("forecast_available") is False:
        return _unknown_risk_result()

    wind_mph = weather.get("wind_mph")
    rain_in_hr = weather.get("rain_in_hr")
    showers_in_hr = weather.get("showers_in_hr")
    snow_in_hr = weather.get("snow_in_hr")

    # All four primary weather measurements are required; if any component is
    # missing (None), classify the checkpoint as Unknown rather than assuming 0.0.
    if (
        wind_mph is None
        or rain_in_hr is None
        or showers_in_hr is None
        or snow_in_hr is None
    ):
        return _unknown_risk_result()

    liquid_rain_in_hr = calculate_liquid_rain_in_hr(rain_in_hr, showers_in_hr)
    wind_level, load_rule_applied = classify_wind_risk(float(wind_mph), load_weight_lbs)
    rain_level = classify_rain_risk(liquid_rain_in_hr)
    snow_level = classify_snow_risk(float(snow_in_hr))

    candidates = [
        (RISK_SCORES[wind_level], wind_level, "wind+load" if load_rule_applied else "wind"),
        (RISK_SCORES[rain_level], rain_level, "rain"),
        (RISK_SCORES[snow_level], snow_level, "snow"),
    ]
    best_score, best_level, dominant_factor = max(candidates, key=lambda item: item[0])

    # If multiple hazards tie at the highest score, keep wind+load precedence if triggered.
    if best_score == 0:
        dominant_factor = "none"

    return {
        "level": best_level,
        "score": best_score,
        "heatmap_intensity": HEATMAP_INTENSITY[best_level],
        "dominant_factor": dominant_factor,
        "load_rule_applied": load_rule_applied and best_score == RISK_SCORES[wind_level],
        "forecast_available": True,
        "breakdown": {
            "wind_level": wind_level,
            "rain_level": rain_level,
            "snow_level": snow_level,
            "liquid_rain_in_hr": round(liquid_rain_in_hr, 4),
        },
    }


def _unknown_risk_result() -> dict:
    return {
        "level": UNKNOWN_RISK_LEVEL,
        "score": None,
        "heatmap_intensity": None,
        "dominant_factor": "unknown",
        "load_rule_applied": False,
        "forecast_available": False,
        "breakdown": None,
    }


def _score_to_average_label(average_score: float | None) -> str:
    if average_score is None:
        return UNKNOWN_RISK_LEVEL
    rounded = min(4, max(0, round(average_score)))
    return SCORE_TO_LABEL[rounded]


def summarize_route_risk(
    evaluated_checkpoints: list[dict],
    total_distance_miles: float | None = None,
) -> dict:
    """
    Aggregate segment miles by risk level and compute distance-weighted average risk.

    Unknown miles are tracked strictly separately from No Travel and Low miles.
    """
    buckets = {
        "Low": 0.0,
        "Moderate": 0.0,
        "High": 0.0,
        "Severe": 0.0,
        "No Travel": 0.0,
        "Unknown": 0.0,
    }

    evaluated_miles = 0.0
    weighted_score_sum = 0.0

    for checkpoint in evaluated_checkpoints:
        seg_miles = float(checkpoint["segment_miles"])
        risk = checkpoint["risk"]
        level = risk["level"]

        if level not in buckets:
            raise ValueError(f"Unsupported risk level '{level}'.")

        buckets[level] += seg_miles
        if level != UNKNOWN_RISK_LEVEL and risk["score"] is not None:
            evaluated_miles += seg_miles
            weighted_score_sum += float(risk["score"]) * seg_miles

    computed_total = sum(buckets.values())
    route_miles = float(total_distance_miles) if total_distance_miles is not None else computed_total

    average_score = (
        round(weighted_score_sum / evaluated_miles, 4)
        if evaluated_miles > 0.0
        else None
    )

    return {
        "distance_miles": round(route_miles, 2),
        "low_miles": round(buckets["Low"], 2),
        "moderate_miles": round(buckets["Moderate"], 2),
        "high_miles": round(buckets["High"], 2),
        "severe_miles": round(buckets["Severe"], 2),
        "no_travel_miles": round(buckets["No Travel"], 2),
        "unknown_miles": round(buckets["Unknown"], 2),
        "average_risk_score": average_score,
        "average_risk_label": _score_to_average_label(average_score),
    }
