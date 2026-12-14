import { AlertTriangle, CloudOff, Info, ShieldCheck } from "lucide-react";

/**
 * Displays the safety-gate outcome (RECOMMENDED, NO_SAFE_ROUTE, or
 * INSUFFICIENT_FORECAST_COVERAGE) along with honest provider/limitation notices.
 */
export function SafetyBanner({ analysis }) {
  if (!analysis) return null;

  const {
    recommendation_status: status,
    recommendation_summary: summary,
    has_no_safe_route: hasNoSafeRoute,
    route_count_notice: routeCountNotice,
    truck_mode_notice: truckModeNotice,
    vehicle_restriction_note: restrictionNote,
  } = analysis;

  return (
    <div className="space-y-2.5">
      {status === "RECOMMENDED" && (
        <div
          role="status"
          className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3.5"
        >
          <div className="flex items-start gap-2.5">
            <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-emerald-400" />
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-emerald-300">
                Safest Route Recommended
              </h3>
              <p className="mt-1 text-xs leading-relaxed text-slate-200">
                {summary}
              </p>
            </div>
          </div>
        </div>
      )}

      {status === "NO_SAFE_ROUTE" && (
        <div
          role="alert"
          className="rounded-xl border border-fuchsia-500/50 bg-fuchsia-500/15 p-3.5"
        >
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-fuchsia-300" />
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-fuchsia-200">
                No Safe Route — Do Not Travel
              </h3>
              <p className="mt-1 text-xs leading-relaxed text-slate-100">
                {summary}
              </p>
            </div>
          </div>
        </div>
      )}

      {status === "INSUFFICIENT_FORECAST_COVERAGE" && (
        <div
          role="alert"
          className="rounded-xl border border-amber-500/50 bg-amber-500/15 p-3.5"
        >
          <div className="flex items-start gap-2.5">
            <CloudOff className="mt-0.5 h-5 w-5 shrink-0 text-amber-300" />
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-amber-200">
                Insufficient Forecast Coverage
              </h3>
              <p className="mt-1 text-xs leading-relaxed text-slate-100">
                {summary}
              </p>
              {hasNoSafeRoute && (
                <p className="mt-1 text-xs font-medium text-fuchsia-300">
                  Additionally, one or more evaluated routes contain No Travel
                  weather segments.
                </p>
              )}
            </div>
          </div>
        </div>
      )}

      {(routeCountNotice || truckModeNotice || restrictionNote) && (
        <div className="space-y-1.5 rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-[11px] text-slate-400">
          {routeCountNotice && (
            <p className="flex items-start gap-1.5 text-amber-300">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>{routeCountNotice}</span>
            </p>
          )}
          {truckModeNotice && (
            <p className="flex items-start gap-1.5 text-slate-300">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sky-400" />
              <span>{truckModeNotice}</span>
            </p>
          )}
          {restrictionNote && (
            <p className="flex items-start gap-1.5">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-500" />
              <span>{restrictionNote}</span>
            </p>
          )}
        </div>
      )}
    </div>
  );
}
