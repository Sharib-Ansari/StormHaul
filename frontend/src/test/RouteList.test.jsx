import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { RouteList } from "../components/RouteList.jsx";
import { SafetyBanner } from "../components/SafetyBanner.jsx";

const SAMPLE_ROUTES = [
  {
    id: "tomtom_route_1",
    rank: 1,
    provider: "tomtom",
    label: "Route 1 (via I-94 W · 92.1 mi · 1h 42m)",
    is_safe_eligible: true,
    is_recommended: true,
    summary: {
      distance_miles: 92.1,
      duration_seconds: 6120,
      eta: "2026-12-14T21:41:00Z",
      severe_miles: 0,
      high_miles: 10,
      no_travel_miles: 0,
      unknown_miles: 0,
      average_risk_score: 0.45,
      average_risk_label: "Low",
    },
  },
  {
    id: "tomtom_route_2",
    rank: 2,
    provider: "tomtom",
    label: "Route 2 (via US-12 W · 110.0 mi · 2h 10m)",
    is_safe_eligible: false,
    is_recommended: false,
    summary: {
      distance_miles: 110.0,
      duration_seconds: 7800,
      eta: "2026-12-14T22:10:00Z",
      severe_miles: 0,
      high_miles: 0,
      no_travel_miles: 25,
      unknown_miles: 15,
      average_risk_score: 1.5,
      average_risk_label: "High",
    },
  },
];

describe("RouteList and SafetyBanner", () => {
  it("renders actual routes, metrics, and selection handler without fabricating extras", () => {
    const onSelectRoute = vi.fn();
    render(
      <RouteList
        routes={SAMPLE_ROUTES}
        recommendedRouteId="tomtom_route_1"
        selectedRouteId="tomtom_route_1"
        onSelectRoute={onSelectRoute}
      />,
    );

    expect(screen.getByText(/Evaluated Truck Routes \(2\)/i)).toBeInTheDocument();
    expect(screen.getByText("Recommended")).toBeInTheDocument();
    expect(screen.getByText("No Travel Blocked")).toBeInTheDocument();
    expect(screen.getByText("25.0 mi")).toBeInTheDocument();
    expect(screen.getByText("15.0 mi")).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Route 2 \(via US-12 W/i));
    expect(onSelectRoute).toHaveBeenCalledWith("tomtom_route_2");
  });

  it("displays NO_SAFE_ROUTE and INSUFFICIENT_FORECAST_COVERAGE warnings", () => {
    const { rerender } = render(
      <SafetyBanner
        analysis={{
          recommendation_status: "NO_SAFE_ROUTE",
          recommendation_summary: "All evaluated routes contain No Travel weather.",
          has_no_safe_route: true,
        }}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent(/No Safe Route — Do Not Travel/i);

    rerender(
      <SafetyBanner
        analysis={{
          recommendation_status: "INSUFFICIENT_FORECAST_COVERAGE",
          recommendation_summary: "Missing forecast data across checkpoints.",
          has_no_safe_route: true,
          route_count_notice: "Only 2 verified truck routes found.",
        }}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent(/Insufficient Forecast Coverage/i);
    expect(screen.getByText(/Only 2 verified truck routes found/i)).toBeInTheDocument();
  });
});
