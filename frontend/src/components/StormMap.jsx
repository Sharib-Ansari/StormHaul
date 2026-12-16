import { useEffect, useRef, useState } from "react";
import { Loader2, LocateFixed } from "lucide-react";
import {
  LngLatBounds,
  Map as MapLibreMap,
  NavigationControl,
  Popup,
  setWorkerUrl,
} from "maplibre-gl";
import maplibreWorkerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";

setWorkerUrl(maplibreWorkerUrl);
import { RISK_COLORS, RISK_LEGEND_ITEMS } from "../utils/riskColors.js";
import { formatMiles, formatUtcDateTime } from "../utils/formatters.js";

const CARTO_API_KEY = (import.meta.env.VITE_CARTO_API_KEY || "").trim();
export const DEFAULT_CENTER = [78.9629, 20.5937];
export const DEFAULT_ZOOM = 3;

export function getInitialMapOptions(container, style) {
  return {
    container,
    style,
    center: DEFAULT_CENTER,
    zoom: DEFAULT_ZOOM,
    renderWorldCopies: false,
    cooperativeGestures: true,
    attributionControl: false,
  };
}

/**
 * Return either the official CARTO Dark Matter vector style (when VITE_CARTO_API_KEY
 * is set) or a dark-tinted OpenStreetMap raster fallback so local development works
 * cleanly without a missing-key watermark.
 */
export function getMapStyleConfig() {
  if (CARTO_API_KEY) {
    return {
      isCarto: true,
      style: `https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json?key=${encodeURIComponent(
        CARTO_API_KEY,
      )}`,
    };
  }

  return {
    isCarto: false,
    style: {
      version: 8,
      sources: {
        osm: {
          type: "raster",
          tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
          tileSize: 256,
          attribution: "© OpenStreetMap contributors",
        },
      },
      layers: [
        {
          id: "osm-dark-fallback",
          type: "raster",
          source: "osm",
          paint: {
            "raster-brightness-max": 0.38,
            "raster-saturation": -0.82,
            "raster-contrast": 0.22,
          },
        },
      ],
    },
  };
}

export function buildRoutesGeoJson(routes, recommendedRouteId, selectedRouteId) {
  return {
    type: "FeatureCollection",
    features: (routes || []).map((route) => ({
      type: "Feature",
      properties: {
        id: route.id,
        label: route.label,
        isRecommended: route.id === recommendedRouteId,
        isSelected: route.id === selectedRouteId,
        isSafeEligible: Boolean(route.is_safe_eligible),
      },
      geometry: route.geometry,
    })),
  };
}

export function buildCheckpointsGeoJson(routes, selectedRouteId) {
  const activeRoutes = selectedRouteId
    ? (routes || []).filter((r) => r.id === selectedRouteId)
    : routes || [];

  const features = [];
  for (const route of activeRoutes) {
    for (const cp of route.checkpoints || []) {
      features.push({
        type: "Feature",
        properties: {
          routeId: route.id,
          routeLabel: route.label,
          index: cp.index,
          mile_marker: cp.mile_marker,
          eta: cp.eta,
          risk_level: cp.risk.level,
          dominant_factor: cp.risk.dominant_factor,
          load_rule_applied: Boolean(cp.risk.load_rule_applied),
          wind_mph: cp.weather.wind_mph,
          wind_gusts_mph: cp.weather.wind_gusts_mph,
          liquid_rain_in_hr: cp.weather.liquid_rain_in_hr,
          snow_in_hr: cp.weather.snow_in_hr,
        },
        geometry: {
          type: "Point",
          coordinates: [cp.lng, cp.lat],
        },
      });
    }
  }

  return { type: "FeatureCollection", features };
}

export function buildHeatmapGeoJson(heatmap, hourOffset) {
  if (!heatmap || !heatmap.points || !heatmap.weights) {
    return {
      knownCollection: { type: "FeatureCollection", features: [] },
      unknownCollection: { type: "FeatureCollection", features: [] },
    };
  }

  const knownFeatures = [];
  const unknownFeatures = [];

  heatmap.points.forEach((coord, idx) => {
    const row = heatmap.weights[idx];
    const weight = row ? row[hourOffset] : null;
    if (weight === null || weight === undefined) {
      unknownFeatures.push({
        type: "Feature",
        properties: { hourOffset },
        geometry: { type: "Point", coordinates: coord },
      });
    } else {
      knownFeatures.push({
        type: "Feature",
        properties: { weight },
        geometry: { type: "Point", coordinates: coord },
      });
    }
  });

  return {
    knownCollection: { type: "FeatureCollection", features: knownFeatures },
    unknownCollection: { type: "FeatureCollection", features: unknownFeatures },
  };
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function formatCheckpointPopupHtml(props) {
  const level = props.risk_level || "Unknown";
  const color = (RISK_COLORS[level] || RISK_COLORS.Unknown).hex;
  const wind = props.wind_mph !== null && props.wind_mph !== undefined ? `${props.wind_mph} mph` : "N/A";
  const gusts =
    props.wind_gusts_mph !== null && props.wind_gusts_mph !== undefined
      ? ` (gusts ${props.wind_gusts_mph} mph)`
      : "";
  const rain =
    props.liquid_rain_in_hr !== null && props.liquid_rain_in_hr !== undefined
      ? `${Number(props.liquid_rain_in_hr).toFixed(2)} in/hr`
      : "N/A";
  const snow =
    props.snow_in_hr !== null && props.snow_in_hr !== undefined
      ? `${Number(props.snow_in_hr).toFixed(2)} in/hr`
      : "N/A";

  return `
    <div style="font-family: Inter, system-ui, sans-serif; min-width: 224px; font-size: 12px; line-height: 1.45;">
      <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:6px; padding-bottom:6px; border-bottom:1px solid #26364A;">
        <strong style="color:#F1F5F9; font-family: 'JetBrains Mono', ui-monospace, monospace;">Mile ${escapeHtml(formatMiles(props.mile_marker))}</strong>
        <span style="background:${color}22; color:${color}; border:1px solid ${color}66; padding:2px 7px; border-radius:999px; font-weight:600; font-size:11px;">
          ${escapeHtml(level)}
        </span>
      </div>
      <div style="color:#94A3B8; font-size:11px; margin-bottom:7px;">${escapeHtml(props.routeLabel)}</div>
      <div style="display:grid; gap:4px; color:#F1F5F9; font-size:11px;">
        <div style="display:flex; justify-content:space-between; gap:10px;"><span style="color:#94A3B8;">ETA</span> <span style="font-family:'JetBrains Mono', ui-monospace, monospace;">${escapeHtml(formatUtcDateTime(props.eta))}</span></div>
        <div style="display:flex; justify-content:space-between; gap:10px;"><span style="color:#94A3B8;">Wind</span> <span style="font-family:'JetBrains Mono', ui-monospace, monospace;">${escapeHtml(wind)}${escapeHtml(gusts)}</span></div>
        <div style="display:flex; justify-content:space-between; gap:10px;"><span style="color:#94A3B8;">Rain (rain+showers)</span> <span style="font-family:'JetBrains Mono', ui-monospace, monospace;">${escapeHtml(rain)}</span></div>
        <div style="display:flex; justify-content:space-between; gap:10px;"><span style="color:#94A3B8;">Snow</span> <span style="font-family:'JetBrains Mono', ui-monospace, monospace;">${escapeHtml(snow)}</span></div>
        <div style="display:flex; justify-content:space-between; gap:10px;"><span style="color:#94A3B8;">Dominant Factor</span> <span style="font-family:'JetBrains Mono', ui-monospace, monospace;">${escapeHtml(props.dominant_factor || "none")}</span></div>
      </div>
      ${
        props.load_rule_applied
          ? `<div style="margin-top:8px; padding:4px 8px; border-radius:8px; border:1px solid #ef444455; background:#ef444422; color:#fca5a5; font-size:11px; font-weight:600;">Cargo weight escalation applied</div>`
          : ""
      }
    </div>
  `;
}

/**
 * Interactive WebGL map rendering truck routes, checkpoints, popups, and
 * the 0-48h weather corridor heatmap.
 */
export function StormMap({
  analysis,
  isAnalyzing = false,
  selectedRouteId,
  sliderHour,
  focusedCheckpoint,
  onSelectRoute,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const popupRef = useRef(null);
  const onSelectRouteRef = useRef(onSelectRoute);
  const [mapReady, setMapReady] = useState(false);
  const [mapError, setMapError] = useState(null);
  const [heatmapRenderMs, setHeatmapRenderMs] = useState(null);
  const { isCarto, style } = getMapStyleConfig();

  useEffect(() => {
    onSelectRouteRef.current = onSelectRoute;
  }, [onSelectRoute]);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    let map;
    try {
      map = new MapLibreMap(getInitialMapOptions(containerRef.current, style));
      map.addControl(new NavigationControl(), "top-right");
      mapRef.current = map;
    } catch (err) {
      setMapError(
        err instanceof Error ? err.message : "Unable to initialize WebGL map.",
      );
      return;
    }

    map.on("load", () => {
      const emptyCollection = { type: "FeatureCollection", features: [] };

      map.addSource("corridor-heatmap", { type: "geojson", data: emptyCollection });
      map.addSource("corridor-unknown", { type: "geojson", data: emptyCollection });
      map.addSource("routes-source", { type: "geojson", data: emptyCollection });
      map.addSource("checkpoints-source", { type: "geojson", data: emptyCollection });

      // 1. Corridor 0-48h weather heatmap layer
      map.addLayer({
        id: "corridor-heatmap-layer",
        type: "heatmap",
        source: "corridor-heatmap",
        paint: {
          "heatmap-weight": ["coalesce", ["get", "weight"], 0],
          "heatmap-intensity": ["interpolate", ["linear"], ["zoom"], 3, 1.0, 9, 1.8],
          "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 3, 24, 7, 38, 10, 52],
          "heatmap-opacity": 0.65,
          "heatmap-color": [
            "interpolate",
            ["linear"],
            ["heatmap-density"],
            0.0, "rgba(0,0,0,0)",
            0.15, "rgba(34,197,94,0.45)",
            0.35, "rgba(234,179,8,0.65)",
            0.55, "rgba(249,115,22,0.75)",
            0.78, "rgba(239,68,68,0.85)",
            1.0, "rgba(217,70,239,0.92)",
          ],
        },
      });

      // 2. Separate Unknown weather corridor cells (never blended into Low 0.00)
      map.addLayer({
        id: "corridor-unknown-layer",
        type: "circle",
        source: "corridor-unknown",
        paint: {
          "circle-radius": 6,
          "circle-color": "#94a3b8",
          "circle-opacity": 0.45,
          "circle-stroke-width": 1,
          "circle-stroke-color": "#cbd5e1",
        },
      });

      // 3. Alternative & ineligible routes underneath
      map.addLayer({
        id: "routes-alt-layer",
        type: "line",
        source: "routes-source",
        filter: ["==", ["get", "isSelected"], false],
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": [
            "case",
            ["==", ["get", "isSafeEligible"], false],
            "#e879f9",
            "#64748b",
          ],
          "line-width": 3.25,
          "line-opacity": 0.78,
          "line-dasharray": [2.2, 1.6],
        },
      });

      // 4a. High-contrast casing under the selected/recommended route so it pops over overlapping alternatives
      map.addLayer({
        id: "routes-selected-casing-layer",
        type: "line",
        source: "routes-source",
        filter: ["==", ["get", "isSelected"], true],
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": "#080f1d",
          "line-width": 9.5,
          "line-opacity": 0.92,
        },
      });

      // 4b. Selected / recommended route highlighted clearly on top
      map.addLayer({
        id: "routes-selected-layer",
        type: "line",
        source: "routes-source",
        filter: ["==", ["get", "isSelected"], true],
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": [
            "case",
            ["==", ["get", "isSafeEligible"], false],
            "#d946ef",
            ["==", ["get", "isRecommended"], true],
            "#10b981",
            "#38bdf8",
          ],
          "line-width": 5.5,
          "line-opacity": 0.98,
        },
      });

      // 5. Color-coded checkpoint circles
      map.addLayer({
        id: "checkpoints-layer",
        type: "circle",
        source: "checkpoints-source",
        paint: {
          "circle-radius": 7,
          "circle-stroke-width": 2.25,
          "circle-stroke-color": "#080f1d",
          "circle-color": [
            "match",
            ["get", "risk_level"],
            "Low", RISK_COLORS.Low.hex,
            "Moderate", RISK_COLORS.Moderate.hex,
            "High", RISK_COLORS.High.hex,
            "Severe", RISK_COLORS.Severe.hex,
            "No Travel", RISK_COLORS["No Travel"].hex,
            RISK_COLORS.Unknown.hex,
          ],
        },
      });

      const showCheckpointPopup = (feature) => {
        if (popupRef.current) {
          popupRef.current.remove();
        }
        const coords = feature.geometry.coordinates.slice();
        popupRef.current = new Popup({
          closeOnClick: true,
          className: "stormhaul-popup",
          offset: 10,
        })
          .setLngLat(coords)
          .setHTML(formatCheckpointPopupHtml(feature.properties))
          .addTo(map);
      };

      map.on("click", "checkpoints-layer", (e) => {
        if (e.features && e.features.length > 0) {
          showCheckpointPopup(e.features[0]);
        }
      });

      map.on("click", "routes-alt-layer", (e) => {
        const clickedId = e.features?.[0]?.properties?.id;
        if (clickedId && onSelectRouteRef.current) {
          onSelectRouteRef.current(clickedId);
        }
      });

      map.on("mouseenter", "checkpoints-layer", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "checkpoints-layer", () => {
        map.getCanvas().style.cursor = "";
      });
      map.on("mouseenter", "routes-alt-layer", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "routes-alt-layer", () => {
        map.getCanvas().style.cursor = "";
      });

      setMapReady(true);
    });

    return () => {
      if (popupRef.current) popupRef.current.remove();
      map.remove();
      mapRef.current = null;
      setMapReady(false);
    };
    // Initialize map instance once on mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Update routes and checkpoints when analysis or active route changes.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    const routes = analysis?.routes || [];
    const routesSource = map.getSource("routes-source");
    const cpSource = map.getSource("checkpoints-source");

    if (routesSource) {
      routesSource.setData(
        buildRoutesGeoJson(
          routes,
          analysis?.recommended_route_id,
          selectedRouteId,
        ),
      );
    }
    if (cpSource) {
      cpSource.setData(buildCheckpointsGeoJson(routes, selectedRouteId));
    }

    if (popupRef.current) {
      popupRef.current.remove();
      popupRef.current = null;
    }
  }, [analysis, selectedRouteId, mapReady]);

  // Fit map bounds whenever a new analysis result arrives.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || !analysis?.routes?.length) return;

    const bounds = new LngLatBounds();
    let hasCoords = false;
    for (const route of analysis.routes) {
      for (const coord of route.geometry?.coordinates || []) {
        bounds.extend(coord);
        hasCoords = true;
      }
    }
    if (hasCoords) {
      map.fitBounds(bounds, { padding: 55, duration: 600, maxZoom: 11 });
    }
  }, [analysis, mapReady]);

  // Update heatmap GeoJSON for the active 0-48h slider hour.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    const startTime = performance.now();
    const { knownCollection, unknownCollection } = buildHeatmapGeoJson(
      analysis?.heatmap,
      sliderHour,
    );

    const heatSource = map.getSource("corridor-heatmap");
    const unknownSource = map.getSource("corridor-unknown");
    if (heatSource) heatSource.setData(knownCollection);
    if (unknownSource) unknownSource.setData(unknownCollection);
    setHeatmapRenderMs(Number((performance.now() - startTime).toFixed(2)));
  }, [analysis, sliderHour, mapReady]);

  // Open popup when a user clicks a checkpoint row inside CheckpointDrawer.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || !focusedCheckpoint) return;

    const activeRoute = (analysis?.routes || []).find(
      (r) => r.id === selectedRouteId,
    );
    if (!activeRoute) return;

    if (popupRef.current) {
      popupRef.current.remove();
    }
    const coords = [focusedCheckpoint.lng, focusedCheckpoint.lat];
    popupRef.current = new Popup({
      closeOnClick: true,
      className: "stormhaul-popup",
      offset: 10,
    })
      .setLngLat(coords)
      .setHTML(
        formatCheckpointPopupHtml({
          routeLabel: activeRoute.label,
          mile_marker: focusedCheckpoint.mile_marker,
          eta: focusedCheckpoint.eta,
          risk_level: focusedCheckpoint.risk.level,
          dominant_factor: focusedCheckpoint.risk.dominant_factor,
          load_rule_applied: focusedCheckpoint.risk.load_rule_applied,
          wind_mph: focusedCheckpoint.weather.wind_mph,
          wind_gusts_mph: focusedCheckpoint.weather.wind_gusts_mph,
          liquid_rain_in_hr: focusedCheckpoint.weather.liquid_rain_in_hr,
          snow_in_hr: focusedCheckpoint.weather.snow_in_hr,
        }),
      )
      .addTo(map);
    map.easeTo({ center: coords, duration: 400 });
  }, [focusedCheckpoint, analysis, selectedRouteId, mapReady]);

  function handleRecenterRoutes() {
    const map = mapRef.current;
    if (!map || !mapReady || !analysis?.routes?.length) return;
    const bounds = new LngLatBounds();
    let hasCoords = false;
    for (const route of analysis.routes) {
      for (const coord of route.geometry?.coordinates || []) {
        bounds.extend(coord);
        hasCoords = true;
      }
    }
    if (hasCoords) {
      map.fitBounds(bounds, { padding: 55, duration: 500, maxZoom: 11 });
    }
  }

  return (
    <div
      className="relative h-[340px] w-full overflow-hidden rounded-2xl border border-[#26364A] bg-[#080F1D] shadow-2xl shadow-black/40 sm:h-[460px] lg:h-[540px]"
      data-heatmap-render-ms={heatmapRenderMs ?? ""}
    >
      {mapError ? (
        <div
          role="alert"
          className="flex h-full items-center justify-center p-6 text-center text-sm text-rose-300"
        >
          Map rendering unavailable in this environment: {mapError}
        </div>
      ) : (
        <div ref={containerRef} className="h-full w-full" />
      )}

      {/* Compact glassmorphic risk legend overlay */}
      <div className="pointer-events-none absolute top-3 left-3 z-10 flex max-w-[calc(100%-3.75rem)] flex-wrap gap-x-2.5 gap-y-1 rounded-xl border border-[#26364A]/90 bg-[#111C2E]/85 px-3 py-1.5 shadow-lg backdrop-blur-md">
        {RISK_LEGEND_ITEMS.map((item) => (
          <span
            key={item.level}
            className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[#F1F5F9]"
          >
            <span
              className="inline-block h-2.5 w-2.5 rounded-full ring-1 ring-black/40"
              style={{ backgroundColor: item.color }}
            />
            {item.level}
          </span>
        ))}
      </div>

      {/* Corridor analysis loading overlay */}
      {isAnalyzing && (
        <div
          role="status"
          aria-live="polite"
          className="absolute inset-0 z-20 flex flex-col items-center justify-center gap-2.5 bg-[#080F1D]/75 backdrop-blur-xs"
        >
          <Loader2 className="h-7 w-7 animate-spin text-[#38BDF8]" />
          <p className="text-xs font-semibold tracking-wide text-[#F1F5F9]">
            Analyzing Truck Corridors &amp; Forecast Checkpoints...
          </p>
        </div>
      )}

      {/* Floating recenter button when routes are loaded */}
      {analysis?.routes?.length > 0 && !mapError && (
        <button
          type="button"
          onClick={handleRecenterRoutes}
          className="absolute bottom-3 left-3 z-10 inline-flex items-center gap-1.5 rounded-xl border border-[#26364A] bg-[#111C2E]/90 px-2.5 py-1.5 text-[11px] font-medium text-[#F1F5F9] shadow-lg backdrop-blur-md transition hover:border-[#38BDF8]/60 hover:text-[#38BDF8]"
        >
          <LocateFixed className="h-3.5 w-3.5 text-[#38BDF8]" />
          <span>Fit Routes</span>
        </button>
      )}

      {/* Basemap mode notice when VITE_CARTO_API_KEY is unset */}
      {!isCarto && (
        <div className="pointer-events-none absolute right-3 bottom-3 z-10 hidden rounded-lg border border-[#26364A] bg-[#111C2E]/85 px-2.5 py-1 text-[10px] text-[#94A3B8] backdrop-blur-md sm:block">
          OSM Dark Fallback (set VITE_CARTO_API_KEY for CARTO Dark Matter)
        </div>
      )}
    </div>
  );
}
