import { AlertOctagon, CheckCircle2, Clock, CloudOff } from "lucide-react";
import { formatDuration, formatMiles, formatUtcDateTime } from "../utils/formatters.js";
import { getRiskStyle } from "../utils/riskColors.js";

/**
 * Displays every returned route card with safety eligibility, Severe/High/Unknown
 * miles, average risk, travel time, and ETA.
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
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          Evaluated Truck Routes ({routes.length})
        </h2>
        <span className="text-[11px] text-slate-500">Click to inspect</span>
      </div>

      <div className="space-y-2.5">
        {routes.map((route) => {
          const isRecommended = route.id === recommendedRouteId;
          const isSelected = route.id === selectedRouteId;
          const summary = route.summary;
          const avgStyle = getRiskStyle(summary.average_risk_label);

          return (
            <button
              key={route.id}
              type="button"
              onClick={() => onSelectRoute(route.id)}
              aria-pressed={isSelected}
              className={`w-full rounded-xl border p-3.5 text-left transition ${
                isSelected
                  ? "border-sky-500 bg-slate-800/80 ring-1 ring-sky-500/50"
                  : isRecommended
                    ? "border-emerald-500/40 bg-slate-900 hover:border-emerald-400/70"
                    : "border-slate-800 bg-slate-900/80 hover:border-slate-700"
              }`}
            >
              <div className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[11px] font-bold text-slate-300">
                      #{route.rank}
                    </span>
                    <span className="text-sm font-semibold text-white">
                      {route.label}
                    </span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
                    <span className="uppercase">{route.provider}</span>
                    <span>•</span>
                    <span>{formatMiles(summary.distance_miles)}</span>
                    <span>•</span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3" />
                      {formatDuration(summary.duration_seconds)}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    {isRecommended ? (
                      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/40 bg-emerald-500/15 px-2 py-0.5 text-[11px] font-semibold text-emerald-300">
                        <CheckCircle2 className="h-3 w-3" />
                        Recommended
                      </span>
                    ) : !route.is_safe_eligible ? (
                      <span className="inline-flex items-center gap-1 rounded-full border border-fuchsia-500/40 bg-fuchsia-500/15 px-2 py-0.5 text-[11px] font-semibold text-fuchsia-300">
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
                      <span className="rounded-full border border-slate-700 bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300">
                        Safe Alternative
                      </span>
                    )}

                    <span
                      className={`rounded border px-1.5 py-0.5 text-[11px] font-medium ${avgStyle.badge}`}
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

              <div className="mt-3 grid grid-cols-4 gap-2 border-t border-slate-800 pt-2.5 text-[11px]">
                <div>
                  <span className="block text-slate-500">Severe</span>
                  <span
                    className={`font-semibold ${
                      summary.severe_miles > 0 ? "text-red-400" : "text-slate-200"
                    }`}
                  >
                    {formatMiles(summary.severe_miles)}
                  </span>
                </div>
                <div>
                  <span className="block text-slate-500">High</span>
                  <span
                    className={`font-semibold ${
                      summary.high_miles > 0 ? "text-orange-400" : "text-slate-200"
                    }`}
                  >
                    {formatMiles(summary.high_miles)}
                  </span>
                </div>
                <div>
                  <span className="block text-slate-500">No Travel</span>
                  <span
                    className={`font-semibold ${
                      summary.no_travel_miles > 0
                        ? "text-fuchsia-400"
                        : "text-slate-200"
                    }`}
                  >
                    {formatMiles(summary.no_travel_miles)}
                  </span>
                </div>
                <div>
                  <span className="block text-slate-500">Unknown</span>
                  <span
                    className={`font-semibold ${
                      summary.unknown_miles > 0 ? "text-amber-300" : "text-slate-200"
                    }`}
                  >
                    {formatMiles(summary.unknown_miles)}
                  </span>
                </div>
              </div>

              <p className="mt-2 text-[11px] text-slate-400">
                ETA: <span className="text-slate-200">{formatUtcDateTime(summary.eta)}</span>
              </p>
            </button>
          );
        })}
      </div>
    </div>
  );
}
