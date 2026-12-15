import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  CloudLightning,
  Compass,
  Map as MapIcon,
  Navigation,
  Route,
  TableProperties,
} from "lucide-react";
import { analyzeRoutes, fetchHealthStatus } from "./api/client.js";
import { AttributionFooter } from "./components/AttributionFooter.jsx";
import { CheckpointDrawer } from "./components/CheckpointDrawer.jsx";
import { HeatmapSlider } from "./components/HeatmapSlider.jsx";
import { RiskRulesModal } from "./components/RiskRulesModal.jsx";
import { RouteList } from "./components/RouteList.jsx";
import { SafetyBanner } from "./components/SafetyBanner.jsx";
import { StormMap } from "./components/StormMap.jsx";
import { TripForm } from "./components/TripForm.jsx";

function StormHaulLogo() {
  return (
    <svg
      viewBox="0 0 36 36"
      fill="none"
      aria-hidden="true"
      className="h-9 w-9 shrink-0"
    >
      <rect
        width="36"
        height="36"
        rx="10"
        fill="#172438"
        stroke="#26364A"
        strokeWidth="1.25"
      />
      <path
        d="M8 24C11.5 24 12.5 14 17.5 14C22 14 23 21 28 11.5"
        stroke="#38BDF8"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <path
        d="M8 26.5C12.5 26.5 15 19.5 19.5 19.5C23.5 19.5 25 23 28 23"
        stroke="#10B981"
        strokeWidth="2"
        strokeLinecap="round"
        strokeDasharray="2 3"
      />
      <circle cx="8" cy="24" r="2.2" fill="#38BDF8" />
      <circle cx="28" cy="11.5" r="2.5" fill="#10B981" />
    </svg>
  );
}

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

  const [activeNav, setActiveNav] = useState("planner");
  const [isRulesOpen, setIsRulesOpen] = useState(false);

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
      setActiveNav("map-view");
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

  function handleNavClick(sectionId) {
    setActiveNav(sectionId);
    const element = document.getElementById(sectionId);
    if (element && typeof element.scrollIntoView === "function") {
      element.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  const selectedRoute = useMemo(() => {
    if (!analysis?.routes?.length) return null;
    return (
      analysis.routes.find((r) => r.id === selectedRouteId) ||
      analysis.routes[0]
    );
  }, [analysis, selectedRouteId]);

  const navItems = [
    { id: "planner", label: "Route Planner", icon: Compass },
    { id: "map-view", label: "Corridor Map", icon: MapIcon },
    { id: "checkpoints-view", label: "Checkpoints", icon: TableProperties },
  ];

  return (
    <div className="flex min-h-screen flex-col bg-[#080F1D] text-[#F1F5F9]">
      {/* Sticky Top SaaS Header */}
      <header className="sticky top-0 z-40 border-b border-[#26364A]/90 bg-[#080F1D]/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <StormHaulLogo />
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-bold tracking-tight text-[#F1F5F9] sm:text-lg">
                  StormHaul
                </h1>
                <span className="hidden rounded-md border border-[#38BDF8]/30 bg-[#38BDF8]/10 px-1.5 py-0.5 font-mono text-[10px] font-medium text-[#38BDF8] sm:inline-block">
                  DISPATCH
                </span>
              </div>
              <p className="text-[11px] text-[#94A3B8]">
                Weather-Aware Truck Dispatch &amp; Route Risk Analyzer
              </p>
            </div>
          </div>

          {/* Functional Desktop Navigation */}
          <nav
            aria-label="Workspace sections"
            className="hidden items-center gap-1 rounded-xl border border-[#26364A] bg-[#111C2E]/90 p-1 md:flex"
          >
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeNav === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => handleNavClick(item.id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                    isActive
                      ? "bg-[#172438] text-[#38BDF8] shadow-sm ring-1 ring-[#26364A]"
                      : "text-[#94A3B8] hover:text-[#F1F5F9]"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span>{item.label}</span>
                </button>
              );
            })}
            <button
              type="button"
              onClick={() => setIsRulesOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium text-[#94A3B8] transition hover:bg-[#172438]/60 hover:text-[#F1F5F9]"
            >
              <BookOpen className="h-3.5 w-3.5" />
              <span>Risk Rules</span>
            </button>
          </nav>

          {/* Backend API Connectivity Indicator */}
          <div className="flex items-center gap-2">
            {backendHealth ? (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#10B981]/35 bg-[#10B981]/10 px-3 py-1 text-xs font-medium text-[#10B981]">
                <span className="relative flex h-2 w-2">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[#10B981] opacity-60" />
                  <span className="relative inline-flex h-2 w-2 rounded-full bg-[#10B981]" />
                </span>
                <span>API Connected (Django {backendHealth.django_version})</span>
              </span>
            ) : healthError ? (
              <span
                role="status"
                className="inline-flex items-center gap-1.5 rounded-full border border-rose-500/40 bg-rose-500/10 px-3 py-1 text-xs font-medium text-rose-300"
              >
                <span className="h-2 w-2 rounded-full bg-rose-400" />
                <span>API Offline</span>
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#26364A] bg-[#111C2E] px-3 py-1 text-xs text-[#94A3B8]">
                <Activity className="h-3 w-3 animate-pulse text-[#38BDF8]" />
                <span>Checking API...</span>
              </span>
            )}
          </div>
        </div>

        {/* Compact Mobile Navigation Strip */}
        <nav
          aria-label="Mobile workspace sections"
          className="grid grid-cols-2 gap-1.5 border-t border-[#26364A]/60 bg-[#080F1D]/90 px-4 py-2 md:hidden"
        >
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeNav === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleNavClick(item.id)}
                className={`inline-flex items-center justify-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-[11px] font-medium transition ${
                  isActive
                    ? "border-[#38BDF8]/40 bg-[#172438] text-[#38BDF8]"
                    : "border-[#26364A] bg-[#111C2E] text-[#94A3B8]"
                }`}
              >
                <Icon className="h-3 w-3 shrink-0" />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
          <button
            type="button"
            onClick={() => setIsRulesOpen(true)}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-[#26364A] bg-[#111C2E] px-2.5 py-1.5 text-[11px] font-medium text-[#94A3B8]"
          >
            <BookOpen className="h-3 w-3 shrink-0" />
            <span className="truncate">Risk Rules</span>
          </button>
        </nav>
      </header>

      {/* Compact Dashboard Introduction Hero */}
      <section className="relative overflow-hidden border-b border-[#26364A]/70 bg-[#111C2E]/65 stormhaul-topo-grid">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-24 -top-24 h-64 w-64 rounded-full bg-[#38BDF8]/10 blur-3xl"
        />
        <div className="mx-auto flex max-w-[1440px] flex-col justify-between gap-3 px-4 py-4 sm:px-6 lg:flex-row lg:items-center">
          <div className="max-w-2xl">
            <div className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-widest text-[#38BDF8]">
              <Navigation className="h-3.5 w-3.5" />
              <span>Commercial Freight Corridor Intelligence</span>
            </div>
            <h2 className="mt-1 text-xl font-bold tracking-tight text-[#F1F5F9] sm:text-2xl">
              Plan Smarter. Drive Safer.
            </h2>
            <p className="mt-1 text-xs leading-relaxed text-[#94A3B8] sm:text-sm">
              Weather-aware truck routing intelligence that helps identify safer
              journeys through real-time route and forecast analysis.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-lg border border-[#26364A] bg-[#172438]/90 px-2.5 py-1.5 text-[11px] font-medium text-[#F1F5F9]">
              <Route className="h-3.5 w-3.5 text-[#38BDF8]" />
              <span>Up to 3 Truck Alternatives</span>
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-lg border border-[#26364A] bg-[#172438]/90 px-2.5 py-1.5 text-[11px] font-medium text-[#F1F5F9]">
              <CloudLightning className="h-3.5 w-3.5 text-[#10B981]" />
              <span>ETA &amp; Cargo Weight Rules</span>
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-lg border border-[#26364A] bg-[#172438]/90 px-2.5 py-1.5 text-[11px] font-medium text-[#F1F5F9]">
              <Activity className="h-3.5 w-3.5 text-amber-400" />
              <span>0–48h Corridor Heatmap</span>
            </span>
          </div>
        </div>
      </section>

      {/* Main Split Workspace */}
      <main className="mx-auto grid w-full max-w-[1440px] flex-1 gap-5 px-4 py-5 sm:px-6 lg:grid-cols-12">
        {/* Left Dispatch Panel */}
        <aside id="planner" className="min-w-0 space-y-4 scroll-mt-24 lg:col-span-5 xl:col-span-4">
          <section className="rounded-2xl border border-[#26364A] bg-[#111C2E] p-4 shadow-xl shadow-black/25 sm:p-5">
            <div className="mb-3.5 flex items-center justify-between border-b border-[#26364A]/80 pb-3">
              <div>
                <h2 className="text-sm font-semibold text-[#F1F5F9]">
                  Trip Parameters
                </h2>
                <p className="text-[11px] text-[#94A3B8]">
                  Configure freight corridor, departure &amp; load mass
                </p>
              </div>
              <span className="rounded-md border border-[#26364A] bg-[#172438] px-2 py-0.5 font-mono text-[10px] text-[#94A3B8]">
                TRUCK
              </span>
            </div>
            <TripForm onAnalyze={handleAnalyze} isLoading={isAnalyzing} />
          </section>

          {analyzeError && (
            <div
              role="alert"
              className="rounded-2xl border border-rose-500/40 border-l-4 border-l-rose-500 bg-rose-500/10 p-4 text-xs text-rose-100 shadow-lg"
            >
              <div className="flex items-start gap-2.5">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
                <div>
                  <strong className="block font-semibold text-rose-200">
                    Route Analysis Error
                  </strong>
                  <p className="mt-1 leading-relaxed text-rose-100/90">
                    {analyzeError}
                  </p>
                  {analyzeFallbackNote && (
                    <p className="mt-2 rounded-lg border border-rose-500/25 bg-rose-950/40 px-2.5 py-1.5 text-[11px] text-rose-200/85">
                      {analyzeFallbackNote}
                    </p>
                  )}
                </div>
              </div>
            </div>
          )}

          {isAnalyzing && (
            <div
              aria-label="Loading route analysis"
              className="space-y-3 rounded-2xl border border-[#26364A] bg-[#111C2E] p-4"
            >
              <div className="h-4 w-44 animate-pulse rounded bg-[#172438]" />
              <div className="h-24 w-full animate-pulse rounded-xl bg-[#172438]" />
              <div className="h-24 w-full animate-pulse rounded-xl bg-[#172438]" />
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
        <section id="map-view" className="min-w-0 space-y-4 scroll-mt-24 lg:col-span-7 xl:col-span-8">
          <StormMap
            analysis={analysis}
            isAnalyzing={isAnalyzing}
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
              <div id="checkpoints-view" className="scroll-mt-24">
                <CheckpointDrawer
                  route={selectedRoute}
                  focusedCheckpointIndex={focusedCheckpoint?.index ?? null}
                  onSelectCheckpoint={(cp) => setFocusedCheckpoint({ ...cp })}
                />
              </div>
            </>
          ) : (
            <div
              id="checkpoints-view"
              className="rounded-2xl border border-dashed border-[#26364A] bg-[#111C2E]/60 p-7 text-center"
            >
              <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl border border-[#38BDF8]/30 bg-[#38BDF8]/10 text-[#38BDF8]">
                <CloudLightning className="h-5 w-5" />
              </div>
              <h3 className="mt-3 text-sm font-semibold text-[#F1F5F9]">
                Ready to Evaluate Truck Corridors
              </h3>
              <p className="mx-auto mt-1.5 max-w-lg text-xs leading-relaxed text-[#94A3B8]">
                Enter an origin, destination, departure time, cargo load weight,
                and checkpoint interval to generate up to 3 verified truck
                routes, ETA weather risks, and a 0–48 hour corridor heatmap.
              </p>
            </div>
          )}
        </section>
      </main>

      <AttributionFooter backendAttributions={analysis?.attributions} />
      <RiskRulesModal isOpen={isRulesOpen} onClose={() => setIsRulesOpen(false)} />
    </div>
  );
}

export default App;
