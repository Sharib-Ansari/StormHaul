import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const mockSourceSetData = {};
const mockPopupRemove = vi.fn();
const mockMapInitOptions = [];
const mockMapRemove = vi.fn();

vi.mock("maplibre-gl", () => {
  class MockPopup {
    setLngLat() { return this; }
    setHTML() { return this; }
    addTo() { return this; }
    remove() { mockPopupRemove(); }
  }
  class MockLngLatBounds {
    extend() { return this; }
  }
  class MockNavigationControl {}
  class MockMap {
    constructor(options) {
      mockMapInitOptions.push(options);
    }
    on(event, cbOrLayer) {
      if (event === "load" && typeof cbOrLayer === "function") {
        cbOrLayer();
      }
    }
    addControl() {}
    addSource(id) {
      if (!mockSourceSetData[id]) {
        mockSourceSetData[id] = vi.fn();
      }
    }
    addLayer() {}
    getSource(id) {
      if (!mockSourceSetData[id]) {
        mockSourceSetData[id] = vi.fn();
      }
      return { setData: mockSourceSetData[id] };
    }
    fitBounds() {}
    easeTo() {}
    getCanvas() { return { style: {} }; }
    remove() { mockMapRemove(); }
  }
  return {
    Map: MockMap,
    Popup: MockPopup,
    LngLatBounds: MockLngLatBounds,
    NavigationControl: MockNavigationControl,
    setWorkerUrl: vi.fn(),
  };
});

import App from "../App.jsx";

describe("App Phase 4 Dispatch Dashboard", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("displays API Connected badge on health check and renders analyzed routes + heatmap slider", async () => {
    const analyzeResponse = {
      inputs: {
        departure_time: "2026-12-14T20:00:00Z",
        load_weight_lbs: 42000,
        checkpoint_interval_miles: 25,
      },
      routing_provider_used: "tomtom",
      route_count_notice: null,
      truck_mode_notice: null,
      vehicle_restriction_note: "Generic truck routing note.",
      recommendation_status: "RECOMMENDED",
      recommended_route_id: "tomtom_route_1",
      has_no_safe_route: false,
      has_insufficient_forecast_coverage: false,
      recommendation_summary: "Route 1 is recommended with 0.0 Severe miles.",
      attributions: ["Routing & Search © TomTom", "Weather data by Open-Meteo.com (CC BY 4.0)"],
      routes: [
        {
          id: "tomtom_route_1",
          rank: 1,
          provider: "tomtom",
          label: "Route 1 (via I-94 W · 92.1 mi · 1h 42m)",
          is_safe_eligible: true,
          is_recommended: true,
          geometry: { type: "LineString", coordinates: [[-87.63, 41.88], [-87.91, 43.04]] },
          summary: {
            distance_miles: 92.1,
            duration_seconds: 6120,
            eta: "2026-12-14T21:42:00Z",
            low_miles: 92.1,
            moderate_miles: 0,
            high_miles: 0,
            severe_miles: 0,
            no_travel_miles: 0,
            unknown_miles: 0,
            average_risk_score: 0.0,
            average_risk_label: "Low",
          },
          checkpoints: [
            {
              index: 0,
              mile_marker: 0,
              segment_miles: 46.05,
              lat: 41.88,
              lng: -87.63,
              eta: "2026-12-14T20:00:00Z",
              forecast_available: true,
              weather: {
                wind_mph: 12.0,
                wind_gusts_mph: 18.0,
                liquid_rain_in_hr: 0.0,
                snow_in_hr: 0.0,
              },
              risk: {
                level: "Low",
                score: 0,
                dominant_factor: "none",
                load_rule_applied: false,
              },
            },
          ],
        },
      ],
      heatmap: {
        start_time: "2026-12-14T20:00:00Z",
        hours: Array.from({ length: 49 }, (_, i) => i),
        points: [[-87.63, 41.88]],
        weights: [Array(49).fill(0.0)],
        out_of_horizon_hours: [],
      },
    };

    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      if (String(url).includes("/api/health/")) {
        return {
          ok: true,
          json: async () => ({ status: "ok", django_version: "5.2.20" }),
        };
      }
      if (String(url).includes("/api/routes/analyze/")) {
        return {
          ok: true,
          json: async () => analyzeResponse,
        };
      }
      return { ok: true, json: async () => ({ results: [] }) };
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/API Connected \(Django 5\.2\.20\)/i)).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/Origin/i), {
      target: { value: "Chicago, IL" },
    });
    fireEvent.change(screen.getByLabelText(/Destination/i), {
      target: { value: "Milwaukee, WI" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Analyze Truck Routes/i }));

    await waitFor(() => {
      expect(screen.getByText(/Safest Route Recommended/i)).toBeInTheDocument();
    });

    expect(screen.getAllByText(/Route 1 \(via I-94 W/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/0–48h Corridor Weather Heatmap/i)).toBeInTheDocument();

    // Scrubbing slider updates hour display without changing recommendation banner.
    fireEvent.change(screen.getByLabelText(/Forecast hour offset/i), {
      target: { value: "18" },
    });
    expect(screen.getByText("+18h")).toBeInTheDocument();
    expect(screen.getByText(/Safest Route Recommended/i)).toBeInTheDocument();
  });

  it("displays API Offline badge when health check fails", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("Network down"));
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/API Offline/i)).toBeInTheDocument();
    });
  });

  it("clears previous recommendation, route cards, checkpoints, popup, and map overlays when a new trip fails", async () => {
    Object.keys(mockSourceSetData).forEach((k) => mockSourceSetData[k].mockClear());
    mockPopupRemove.mockClear();

    const firstSuccess = {
      inputs: {
        departure_time: "2026-12-14T20:00:00Z",
        load_weight_lbs: 42000,
        checkpoint_interval_miles: 25,
      },
      routing_provider_used: "tomtom",
      recommendation_status: "RECOMMENDED",
      recommended_route_id: "tomtom_route_1",
      has_no_safe_route: false,
      has_insufficient_forecast_coverage: false,
      recommendation_summary: "Route 1 (Haridwar) is recommended.",
      attributions: ["Routing & Search © TomTom"],
      routes: [
        {
          id: "tomtom_route_1",
          rank: 1,
          provider: "tomtom",
          label: "Route 1 (via NH 334 · 900.0 mi · 18h 0m)",
          is_safe_eligible: true,
          is_recommended: true,
          geometry: { type: "LineString", coordinates: [[75.7, 15.3], [78.1, 29.9]] },
          summary: {
            distance_miles: 900.0,
            duration_seconds: 64800,
            eta: "2026-12-15T14:00:00Z",
            low_miles: 900.0,
            moderate_miles: 0,
            high_miles: 0,
            severe_miles: 0,
            no_travel_miles: 0,
            unknown_miles: 0,
            average_risk_score: 0.0,
            average_risk_label: "Low",
          },
          checkpoints: [
            {
              index: 0,
              mile_marker: 0,
              segment_miles: 450,
              lat: 15.3,
              lng: 75.7,
              eta: "2026-12-14T20:00:00Z",
              forecast_available: true,
              weather: { wind_mph: 8.0, wind_gusts_mph: 12.0, liquid_rain_in_hr: 0.0, snow_in_hr: 0.0 },
              risk: { level: "Low", score: 0, dominant_factor: "none", load_rule_applied: false },
            },
          ],
        },
      ],
      heatmap: {
        start_time: "2026-12-14T20:00:00Z",
        hours: Array.from({ length: 49 }, (_, i) => i),
        points: [[75.7, 15.3]],
        weights: [Array(49).fill(0.0)],
        out_of_horizon_hours: [],
      },
    };

    let analyzeCall = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      if (String(url).includes("/api/health/")) {
        return { ok: true, json: async () => ({ status: "ok", django_version: "5.2.20" }) };
      }
      if (String(url).includes("/api/routes/analyze/")) {
        analyzeCall += 1;
        if (analyzeCall === 1) {
          return { ok: true, json: async () => firstSuccess };
        }
        return {
          ok: false,
          status: 422,
          json: async () => ({
            detail:
              "No valid truck route could be found between these locations. They may not be connected by a routable road network or may be outside supported routing coverage.",
            provider: "tomtom",
            error_code: "NO_ROUTE_FOUND",
            fallback_note: "HERE truck-routing fallback is not configured (HERE_API_KEY unset in backend/.env).",
          }),
        };
      }
      return { ok: true, json: async () => ({ results: [] }) };
    });

    render(<App />);

    // 1. Successful trip analysis
    fireEvent.change(screen.getByLabelText(/Origin/i), { target: { value: "Karnataka, India" } });
    fireEvent.change(screen.getByLabelText(/Destination/i), { target: { value: "Haridwar, India" } });
    fireEvent.click(screen.getByRole("button", { name: /Analyze Truck Routes/i }));

    await waitFor(() => {
      expect(screen.getByText(/Safest Route Recommended/i)).toBeInTheDocument();
    });

    // Open a checkpoint popup & start heatmap animation (click checkpoint table cell)
    fireEvent.click(screen.getByText("8 mph"));
    fireEvent.click(screen.getByRole("button", { name: /Play forecast animation/i }));
    expect(screen.getByRole("button", { name: /Pause forecast animation/i })).toBeInTheDocument();

    // 2. Second trip fails (e.g. India -> China, Maine, USA)
    fireEvent.change(screen.getByLabelText(/Destination/i), { target: { value: "China, Maine, USA" } });
    fireEvent.click(screen.getByRole("button", { name: /Analyze Truck Routes/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/No valid truck route could be found/i);
    });

    // Previous recommendation, route cards, checkpoint table, and heatmap slider must ALL be gone.
    expect(screen.queryByText(/Safest Route Recommended/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Evaluated Truck Routes/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Checkpoints —/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/0–48h Corridor Weather Heatmap/i)).not.toBeInTheDocument();
    expect(screen.getByText(/HERE truck-routing fallback is not configured/i)).toBeInTheDocument();

    // Verify MapLibre sources were cleared with empty FeatureCollections and popup removed.
    const lastRoutesPayload = mockSourceSetData["routes-source"].mock.calls.at(-1)[0];
    const lastCheckpointsPayload = mockSourceSetData["checkpoints-source"].mock.calls.at(-1)[0];
    const lastHeatmapPayload = mockSourceSetData["corridor-heatmap"].mock.calls.at(-1)[0];
    expect(lastRoutesPayload.features).toHaveLength(0);
    expect(lastCheckpointsPayload.features).toHaveLength(0);
    expect(lastHeatmapPayload.features).toHaveLength(0);
    expect(mockPopupRemove).toHaveBeenCalled();
  });

  it("renders redesigned hero, attribution footer credit, and functional Risk Rules modal", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({ status: "ok", django_version: "5.2.20" }),
    });

    render(<App />);

    expect(screen.getByText(/Plan Smarter\. Drive Safer\./i)).toBeInTheDocument();
    expect(
      screen.getByText(/Designed & Developed by Sharib Ansari/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Weather data by Open-Meteo\.com \(CC BY 4\.0\)/i),
    ).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole("button", { name: /Risk Rules/i })[0]);
    expect(
      screen.getByRole("dialog", { name: /StormHaul Risk Engine & Ranking Rules/i }),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Close risk rules/i }));
    expect(
      screen.queryByRole("dialog", { name: /StormHaul Risk Engine & Ranking Rules/i }),
    ).not.toBeInTheDocument();
  });

  it("initializes a single MapLibre instance with renderWorldCopies disabled and cleans up on unmount", async () => {
    mockMapInitOptions.length = 0;
    mockMapRemove.mockClear();
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({ status: "ok", django_version: "5.2.20" }),
    });

    const { unmount } = render(<App />);

    expect(mockMapInitOptions).toHaveLength(1);
    expect(mockMapInitOptions[0].renderWorldCopies).toBe(false);
    expect(mockMapInitOptions[0].center).toEqual([78.9629, 20.5937]);
    expect(mockMapInitOptions[0].zoom).toBe(3);

    unmount();
    expect(mockMapRemove).toHaveBeenCalledTimes(1);
  });
});
