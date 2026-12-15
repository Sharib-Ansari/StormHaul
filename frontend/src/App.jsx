import { useEffect, useMemo, useState } from "react";
import { CloudLightning, Truck } from "lucide-react";
import { analyzeRoutes, fetchHealthStatus } from "./api/client.js";
import { AttributionFooter } from "./components/AttributionFooter.jsx";
import { CheckpointDrawer } from "./components/CheckpointDrawer.jsx";
import { HeatmapSlider } from "./components/HeatmapSlider.jsx";
import { RouteList } from "./components/RouteList.jsx";
import { SafetyBanner } from "./components/SafetyBanner.jsx";
import { StormMap } from "./components/StormMap.jsx";
import { TripForm } from "./components/TripForm.jsx";

export function App() {
  const [backendHealth, setBackendHealth] = useState(null);
  const [healthError, setHealthError] = useState(null);

  const [analysis, setAnalysis] = useState(null);
  const [selectedRouteId, setSelectedRouteId] = useState(null);
  const [focusedCheckpoint, setFocusedCheckpoint] = useState(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analyzeError, setAnalyzeError] = useState(null);
  const [analyzeFallbackNote, setAnalyzeFallbackNote] = useState(null);

  const [sliderHour, setSliderHour] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);

  // Check Django API readiness on mount using AbortController.
  useEffect(() => {
    const controller = new AbortController();
    fetchHealthStatus(controller.signal)
      .then((data) => {
        setBackendHealth(data);
        setHealthError(null);
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setHealthError(
          err instanceof Error ? err.message : "Backend unavailable",
        );
      });
    return () => controller.abort();
  }, []);

  // Advance 0-48h heatmap slider smoothly when Play is active.
  useEffect(() => {
    if (!isPlaying || !analysis?.heatmap) return;
    const timer = setInterval(() => {
      setSliderHour((prev) => (prev >= 48 ? 0 : prev + 1));
    }, 350);
    return () => clearInterval(timer);
  }, [isPlaying, analysis]);

  async function handleAnalyze(payload) {
    // Clear any previous trip analysis immediately so a failed request can never
    // leave stale recommendations, route cards, checkpoints, or map overlays visible.
    setAnalysis(null);
    setSelectedRouteId(null);
    setFocusedCheckpoint(null);
    setSliderHour(0);
    setIsPlaying(false);
    setAnalyzeError(null);
    setAnalyzeFallbackNote(null);
    setIsAnalyzing(true);

    try {
      const result = await analyzeRoutes(payload);
      setAnalysis(result);
      setSliderHour(0);
      setSelectedRouteId(
        result.recommended_route_id || result.routes?.[0]?.id || null,
      );
    } catch (err) {
      setAnalysis(null);
      setSelectedRouteId(null);
      setFocusedCheckpoint(null);
      setSliderHour(0);
      setIsPlaying(false);
      setAnalyzeError(
        err instanceof Error ? err.message : "Failed to analyze truck routes.",
      );
      setAnalyzeFallbackNote(
        err && typeof err === "object" ? err.fallbackNote || null : null,
      );
    } finally {
      setIsAnalyzing(false);
    }
  }

  const selectedRoute = useMemo(() => {
    if (!analysis?.routes?.length) return null;
    return (
      analysis.routes.find((r) => r.id === selectedRouteId) ||
      analysis.routes[0]
    );
  }, [analysis, selectedRouteId]);

  return (
    <div className="flex min-h-screen flex-col bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-600/20 text-sky-400 ring-1 ring-sky-500/40">
              <Truck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight text-white">
                StormHaul
              </h1>
              <p className="text-xs text-slate-400">
                Weather-Aware Truck Dispatch &amp; Route Risk Analyzer
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {backendHealth ? (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
                <span className="h-2 w-2 rounded-full bg-emerald-400" />
                API Connected (Django {backendHealth.django_version})
              </span>
            ) : healthError ? (
              <span
                role="status"
                className="inline-flex items-center gap-1.5 rounded-full border border-rose-500/40 bg-rose-500/10 px-3 py-1 text-xs font-medium text-rose-300"
              >
                <span className="h-2 w-2 rounded-full bg-rose-400" />
                API Offline
              </span>
            ) : (
              <span className="rounded-full border border-slate-700 bg-slate-800 px-3 py-1 text-xs text-slate-400">
                Checking API...
              </span>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto grid w-full max-w-7xl flex-1 gap-5 px-4 py-5 sm:px-6 lg:grid-cols-12">
        {/* Left Dispatch Panel */}
        <aside className="min-w-0 space-y-4 lg:col-span-5 xl:col-span-4">
          <section className="rounded-xl border border-slate-800 bg-slate-900 p-4 shadow-lg">
            <h2 className="mb-3 text-sm font-semibold text-white">
              Trip Parameters
            </h2>
            <TripForm onAnalyze={handleAnalyze} isLoading={isAnalyzing} />
          </section>

          {analyzeError && (
            <div
              role="alert"
              className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3.5 text-xs text-rose-200"
            >
              <strong className="block font-semibold text-rose-300">
                Route Analysis Error
              </strong>
              <p className="mt-1">{analyzeError}</p>
              {analyzeFallbackNote && (
                <p className="mt-1.5 text-[11px] text-rose-300/80">
                  {analyzeFallbackNote}
                </p>
              )}
            </div>
          )}

          {analysis && (
            <>
              <SafetyBanner analysis={analysis} />
              <RouteList
                routes={analysis.routes}
                recommendedRouteId={analysis.recommended_route_id}
                selectedRouteId={selectedRouteId}
                onSelectRoute={(routeId) => {
                  setSelectedRouteId(routeId);
                  setFocusedCheckpoint(null);
                }}
              />
            </>
          )}
        </aside>

        {/* Right Map, Heatmap Slider & Checkpoint Inspector */}
        <section className="min-w-0 space-y-4 lg:col-span-7 xl:col-span-8">
          <StormMap
            analysis={analysis}
            selectedRouteId={selectedRouteId}
            sliderHour={sliderHour}
            focusedCheckpoint={focusedCheckpoint}
            onSelectRoute={(routeId) => {
              setSelectedRouteId(routeId);
              setFocusedCheckpoint(null);
            }}
          />

          {analysis ? (
            <>
              <HeatmapSlider
                heatmap={analysis.heatmap}
                sliderHour={sliderHour}
                isPlaying={isPlaying}
                onChangeHour={(hour) => {
                  setIsPlaying(false);
                  setSliderHour(hour);
                }}
                onTogglePlay={() => setIsPlaying((prev) => !prev)}
              />
              <CheckpointDrawer
                route={selectedRoute}
                onSelectCheckpoint={(cp) => setFocusedCheckpoint({ ...cp })}
              />
            </>
          ) : (
            <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/50 p-6 text-center">
              <CloudLightning className="mx-auto h-7 w-7 text-sky-400" />
              <h3 className="mt-2 text-sm font-semibold text-white">
                Ready to Evaluate Truck Corridors
              </h3>
              <p className="mx-auto mt-1 max-w-md text-xs text-slate-400">
                Enter an origin, destination, departure time, cargo load weight,
                and checkpoint interval to generate up to 3 verified truck
                routes, ETA weather risks, and a 0–48 hour corridor heatmap.
              </p>
            </div>
          )}
        </section>
      </main>

      <AttributionFooter backendAttributions={analysis?.attributions} />
    </div>
  );
}

export default App;
