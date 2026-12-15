import { AlertOctagon, CheckCircle2, Clock, CloudOff } from "lucide-react";
import { formatDuration, formatMiles, formatUtcDateTime } from "../utils/formatters.js";
import { getRiskStyle } from "../utils/riskColors.js";

/**
 * Compute proportional mileage distribution segments using actual returned miles.
 * Keeps Unknown strictly separate from Low and never guesses omitted categories.
 */
function buildRiskDistribution(summary) {
  const totalMiles = Number(summary?.distance_miles || 0);
  if (totalMiles <= 0) return [];

  const definitions = [
    { key: "Low", value: summary.low_miles, style: getRiskStyle("Low") },
    { key: "Moderate", value: summary.moderate_miles, style: getRiskStyle("Moderate") },
    { key: "High", value: summary.high_miles, style: getRiskStyle("High") },
    { key: "Severe", value: summary.severe_miles, style: getRiskStyle("Severe") },
    { key: "No Travel", value: summary.no_travel_miles, style: getRiskStyle("No Travel") },
    { key: "Unknown", value: summary.unknown_miles, style: getRiskStyle("Unknown") },
  ];

  return definitions
    .filter((item) => typeof item.value === "number" && item.value > 0)
    .map((item) => ({
      level: item.key,
      miles: item.value,
      pct: Math.round((item.value / totalMiles) * 100),
      barClass: item.style.bar,
      dotClass: item.style.dot,
      widthPct: Math.max(3, (item.value / totalMiles) * 100),
    }));
}

/**
 * Displays every returned route card with safety eligibility, Severe/High/No Travel/Unknown
 * miles, mileage risk breakdown, average risk, travel time, and ETA.
 */
export function RouteList({
  routes,
  recommendedRouteId,
  selectedRouteId,
  onSelectRoute,
}) {
  if (!routes || routes.length === 0) return null;

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-[#94A3B8]">
          Evaluated Truck Routes ({routes.length})
        </h2>
        <span className="text-[11px] text-[#94A3B8]/80">Select to inspect</span>
      </div>

      <div className="space-y-3">
        {routes.map((route) => {
          const isRecommended = route.id === recommendedRouteId;
          const isSelected = route.id === selectedRouteId;
          const summary = route.summary;
          const avgStyle = getRiskStyle(summary.average_risk_label);
          const segments = buildRiskDistribution(summary);

          return (
            <button
              key={route.id}
              type="button"
              onClick={() => onSelectRoute(route.id)}
              aria-pressed={isSelected}
              className={`w-full rounded-2xl border p-4 text-left transition ${
                isSelected
                  ? "border-[#38BDF8] bg-[#172438] shadow-lg shadow-[#38BDF8]/10 ring-1 ring-[#38BDF8]/40"
                  : isRecommended
                    ? "border-[#10B981]/50 bg-[#111C2E] hover:border-[#10B981]"
                    : "border-[#26364A] bg-[#111C2E]/90 hover:border-[#38BDF8]/45 hover:bg-[#172438]/70"
              }`}
            >
              <div className="space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex min-w-0 items-center gap-2">
                    <span className="shrink-0 rounded-md border border-[#26364A] bg-[#080F1D] px-1.5 py-0.5 font-mono text-[11px] font-bold text-[#F1F5F9]">
                      #{route.rank}
                    </span>
                    <span className="truncate text-sm font-semibold text-[#F1F5F9]">
                      {route.label}
                    </span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] tabular-nums text-[#94A3B8]">
                    <span className="rounded bg-[#080F1D]/80 px-1.5 py-0.5 font-sans text-[10px] font-semibold uppercase tracking-wide text-[#94A3B8]">
                      {route.provider}
                    </span>
                    <span>{formatMiles(summary.distance_miles)}</span>
                    <span aria-hidden="true">•</span>
                    <span className="inline-flex items-center gap-1 text-[#F1F5F9]/90">
                      <Clock className="h-3 w-3 text-[#38BDF8]" />
                      {formatDuration(summary.duration_seconds)}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    {isRecommended ? (
                      <span className="inline-flex items-center gap-1 rounded-full border border-[#10B981]/45 bg-[#10B981]/15 px-2.5 py-0.5 text-[11px] font-semibold text-[#10B981]">
                        <CheckCircle2 className="h-3 w-3" />
                        Recommended
                      </span>
                    ) : !route.is_safe_eligible ? (
                      <span className="inline-flex items-center gap-1 rounded-full border border-fuchsia-500/45 bg-fuchsia-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-fuchsia-300">
                        {summary.no_travel_miles > 0 ? (
                          <>
                            <AlertOctagon className="h-3 w-3" />
                            No Travel Blocked
                          </>
                        ) : (
                          <>
                            <CloudOff className="h-3 w-3" />
                            Incomplete Forecast
                          </>
                        )}
                      </span>
                    ) : (
                      <span className="rounded-full border border-[#26364A] bg-[#080F1D]/70 px-2.5 py-0.5 text-[11px] text-[#94A3B8]">
                        Safe Alternative
                      </span>
                    )}

                    <span
                      className={`rounded-md border px-2 py-0.5 font-mono text-[11px] font-medium tabular-nums ${avgStyle.badge}`}
                    >
                      Avg: {summary.average_risk_label} (
                      {summary.average_risk_score !== null
                        ? summary.average_risk_score.toFixed(2)
                        : "N/A"}
                      )
                    </span>
                  </div>
                </div>
              </div>

              {segments.length > 0 && (
                <div className="mt-3 space-y-1.5">
                  <div
                    className="flex h-2 w-full overflow-hidden rounded-full bg-[#080F1D]"
                    aria-label="Route mileage risk distribution"
                  >
                    {segments.map((seg) => (
                      <div
                        key={seg.level}
                        style={{ width: `${seg.widthPct}%` }}
                        title={`${seg.level}: ${seg.miles.toFixed(1)} mi (${seg.pct}%)`}
                        className={`${seg.barClass} transition-all`}
                      />
                    ))}
                  </div>
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[10px] text-[#94A3B8]">
                    {segments.map((seg) => (
                      <span
                        key={seg.level}
                        className="inline-flex items-center gap-1 font-mono tabular-nums"
                      >
                        <span className={`h-1.5 w-1.5 rounded-full ${seg.dotClass}`} />
                        <span>
                          {seg.level} {seg.pct}%
                        </span>
                      </span>
                    ))}
                  </div>
                </div>
              )}

              <div className="mt-3 grid grid-cols-4 gap-2 border-t border-[#26364A]/80 pt-2.5 text-[11px]">
                <div>
                  <span className="block text-[10px] uppercase tracking-wide text-[#94A3B8]">
                    Severe
                  </span>
                  <span
                    className={`font-mono font-semibold tabular-nums ${
                      summary.severe_miles > 0 ? "text-red-400" : "text-[#F1F5F9]"
                    }`}
                  >
                    {formatMiles(summary.severe_miles)}
                  </span>
                </div>
                <div>
                  <span className="block text-[10px] uppercase tracking-wide text-[#94A3B8]">
                    High
                  </span>
                  <span
                    className={`font-mono font-semibold tabular-nums ${
                      summary.high_miles > 0 ? "text-orange-400" : "text-[#F1F5F9]"
                    }`}
                  >
                    {formatMiles(summary.high_miles)}
                  </span>
                </div>
                <div>
                  <span className="block text-[10px] uppercase tracking-wide text-[#94A3B8]">
                    No Travel
                  </span>
                  <span
                    className={`font-mono font-semibold tabular-nums ${
                      summary.no_travel_miles > 0
                        ? "text-fuchsia-400"
                        : "text-[#F1F5F9]"
                    }`}
                  >
                    {formatMiles(summary.no_travel_miles)}
                  </span>
                </div>
                <div>
                  <span className="block text-[10px] uppercase tracking-wide text-[#94A3B8]">
                    Unknown
                  </span>
                  <span
                    className={`font-mono font-semibold tabular-nums ${
                      summary.unknown_miles > 0 ? "text-amber-300" : "text-[#F1F5F9]"
                    }`}
                  >
                    {formatMiles(summary.unknown_miles)}
                  </span>
                </div>
              </div>

              <p className="mt-2.5 flex items-center justify-between text-[11px] text-[#94A3B8]">
                <span>Estimated Arrival</span>
                <span className="font-mono tabular-nums text-[#F1F5F9]">
                  {formatUtcDateTime(summary.eta)}
                </span>
              </p>
            </button>
          );
        })}
      </div>
    </div>
  );
}
