import { describe, expect, it } from "vitest";
import {
  DEFAULT_CENTER,
  DEFAULT_ZOOM,
  buildCheckpointsGeoJson,
  buildHeatmapGeoJson,
  buildRoutesGeoJson,
  formatCheckpointPopupHtml,
  getInitialMapOptions,
} from "../components/StormMap.jsx";

describe("StormMap GeoJSON & Popup helpers", () => {
  it("disables horizontal world wrapping and uses balanced initial camera", () => {
    const fakeContainer = { id: "map" };
    const fakeStyle = { version: 8 };
    const options = getInitialMapOptions(fakeContainer, fakeStyle);

    expect(options.renderWorldCopies).toBe(false);
    expect(options.cooperativeGestures).toBe(true);
    expect(options.center).toEqual([78.9629, 20.5937]);
    expect(options.zoom).toBe(3);
    expect(DEFAULT_CENTER).toEqual([78.9629, 20.5937]);
    expect(DEFAULT_ZOOM).toBe(3);
  });
  it("separates Unknown heatmap cells from Low (0.00) cells", () => {
    const heatmap = {
      points: [
        [-87.6, 41.8],
        [-87.9, 43.0],
      ],
      weights: [
        [0.0, 0.75],
        [null, 0.25],
      ],
    };

    const hour0 = buildHeatmapGeoJson(heatmap, 0);
    expect(hour0.knownCollection.features).toHaveLength(1);
    expect(hour0.knownCollection.features[0].properties.weight).toBe(0.0);
    expect(hour0.unknownCollection.features).toHaveLength(1);
    expect(hour0.unknownCollection.features[0].geometry.coordinates).toEqual([-87.9, 43.0]);
  });

  it("builds route & checkpoint GeoJSON and renders complete popup details", () => {
    const routes = [
      {
        id: "r1",
        label: "Route 1 (via I-94 W)",
        is_safe_eligible: true,
        geometry: { type: "LineString", coordinates: [[-87.6, 41.8], [-87.9, 43.0]] },
        checkpoints: [
          {
            index: 0,
            mile_marker: 25.0,
            lat: 42.3,
            lng: -87.8,
            eta: "2026-12-14T20:30:00Z",
            weather: {
              wind_mph: 38.0,
              wind_gusts_mph: 48.0,
              liquid_rain_in_hr: 0.27,
              snow_in_hr: 0.0,
            },
            risk: {
              level: "Severe",
              dominant_factor: "wind+load",
              load_rule_applied: true,
            },
          },
        ],
      },
    ];

    const routeGeo = buildRoutesGeoJson(routes, "r1", "r1");
    expect(routeGeo.features[0].properties.isRecommended).toBe(true);

    const cpGeo = buildCheckpointsGeoJson(routes, "r1");
    expect(cpGeo.features).toHaveLength(1);

    const html = formatCheckpointPopupHtml(cpGeo.features[0].properties);
    expect(html).toContain("Mile 25.0 mi");
    expect(html).toContain("Severe");
    expect(html).toContain("38 mph");
    expect(html).toContain("0.27 in/hr");
    expect(html).toContain("Cargo weight escalation applied");
  });
});
