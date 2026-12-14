"""
Route ranking and safety-gate recommendation engine.

Safety gate:
- A route is eligible for recommendation ONLY when it has 0 No Travel miles AND
  0 Unknown forecast miles.
- Among eligible routes, ranking follows the exact Spotter assessment priorities:
  1. Fewest Severe miles
  2. Fewest High miles
  3. Lowest average risk score
  4. Shortest travel time
"""


def is_route_safe_eligible(summary: dict) -> bool:
    """Return True only if the route has complete forecast coverage and no No-Travel segments."""
    return (
        float(summary.get("no_travel_miles", 0.0)) == 0.0
        and float(summary.get("unknown_miles", 0.0)) == 0.0
    )


def _eligible_sort_key(route: dict) -> tuple[float, float, float, float]:
    summary = route["summary"]
    avg_risk = summary.get("average_risk_score")
    return (
        float(summary["severe_miles"]),
        float(summary["high_miles"]),
        float(avg_risk) if avg_risk is not None else float("inf"),
        float(summary["duration_seconds"]),
    )


def _ineligible_sort_key(route: dict) -> tuple[float, float, float, float, float, float]:
    summary = route["summary"]
    avg_risk = summary.get("average_risk_score")
    return (
        float(summary["no_travel_miles"]),
        float(summary["unknown_miles"]),
        float(summary["severe_miles"]),
        float(summary["high_miles"]),
        float(avg_risk) if avg_risk is not None else float("inf"),
        float(summary["duration_seconds"]),
    )


def _format_duration(seconds: float) -> str:
    total_minutes = max(0, round(seconds / 60.0))
    hours, minutes = divmod(total_minutes, 60)
    if hours == 0:
        return f"{minutes}m"
    return f"{hours}h {minutes}m"


def _build_recommendation_summary(
    recommended: dict,
    ranked_routes: list[dict],
) -> str:
    rec_sum = recommended["summary"]
    alternatives = [r for r in ranked_routes if r["id"] != recommended["id"]]

    if not alternatives:
        return (
            f"{recommended['label']} is recommended with "
            f"{rec_sum['severe_miles']} Severe miles, {rec_sum['high_miles']} High miles, "
            f"and {_format_duration(rec_sum['duration_seconds'])} travel time."
        )

    fastest_alt = min(alternatives, key=lambda r: r["summary"]["duration_seconds"])
    time_diff_min = round(
        (rec_sum["duration_seconds"] - fastest_alt["summary"]["duration_seconds"]) / 60.0
    )
    time_note = (
        f" (+{time_diff_min} min vs. {fastest_alt['label']})"
        if time_diff_min > 0
        else ""
    )

    return (
        f"{recommended['label']} is recommended: {rec_sum['severe_miles']} Severe miles, "
        f"{rec_sum['high_miles']} High miles, avg risk {rec_sum['average_risk_score']}{time_note}."
    )


def rank_routes(routes: list[dict]) -> dict:
    """
    Evaluate route safety eligibility, rank routes, and select a recommendation.

    Never recommends a route containing No Travel or Unknown forecast miles.
    """
    if not routes:
        return {
            "recommendation_status": "INSUFFICIENT_FORECAST_COVERAGE",
            "recommended_route_id": None,
            "has_no_safe_route": False,
            "has_insufficient_forecast_coverage": True,
            "recommendation_summary": "No routes were available to evaluate.",
            "routes": [],
        }

    eligible: list[dict] = []
    ineligible: list[dict] = []

    for route in routes:
        copied = dict(route)
        copied["is_safe_eligible"] = is_route_safe_eligible(route["summary"])
        copied["is_recommended"] = False
        if copied["is_safe_eligible"]:
            eligible.append(copied)
        else:
            ineligible.append(copied)

    eligible.sort(key=_eligible_sort_key)
    ineligible.sort(key=_ineligible_sort_key)

    ordered = eligible + ineligible
    for index, route in enumerate(ordered, start=1):
        route["rank"] = index

    if eligible:
        winner = eligible[0]
        winner["is_recommended"] = True
        return {
            "recommendation_status": "RECOMMENDED",
            "recommended_route_id": winner["id"],
            "has_no_safe_route": False,
            "has_insufficient_forecast_coverage": False,
            "recommendation_summary": _build_recommendation_summary(winner, ordered),
            "routes": ordered,
        }

    # No route passed the safety gate: determine exact warning status.
    any_no_travel = any(r["summary"]["no_travel_miles"] > 0 for r in ordered)
    any_unknown = any(r["summary"]["unknown_miles"] > 0 for r in ordered)
    all_have_no_travel = all(r["summary"]["no_travel_miles"] > 0 for r in ordered)

    if all_have_no_travel:
        status = "NO_SAFE_ROUTE"
        message = (
            "No safe route available: all evaluated truck routes contain No Travel "
            "weather segments. Delay departure until conditions improve."
        )
    elif any_unknown and not any_no_travel:
        status = "INSUFFICIENT_FORECAST_COVERAGE"
        message = (
            "Insufficient forecast coverage: no evaluated route has complete weather "
            "forecast data across all checkpoints, so no route can be safely recommended."
        )
    else:
        status = "INSUFFICIENT_FORECAST_COVERAGE"
        message = (
            "No safe route can be recommended: routes are blocked by No Travel weather "
            "conditions or lack complete forecast coverage. Results are informational only."
        )

    return {
        "recommendation_status": status,
        "recommended_route_id": None,
        "has_no_safe_route": any_no_travel,
        "has_insufficient_forecast_coverage": any_unknown,
        "recommendation_summary": message,
        "routes": ordered,
    }
