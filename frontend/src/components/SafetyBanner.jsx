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
    weather_notice: weatherNotice,
    vehicle_restriction_note: restrictionNote,
  } = analysis;

  return (
    <div className="space-y-3">
      {status === "RECOMMENDED" && (
        <div
          role="status"
          className="rounded-2xl border border-[#10B981]/35 border-l-4 border-l-[#10B981] bg-[#111C2E] p-4 shadow-lg shadow-black/20"
        >
          <div className="flex items-start gap-3">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#10B981]/15 text-[#10B981]">
              <ShieldCheck className="h-4.5 w-4.5" />
            </span>
            <div className="min-w-0">
              <h3 className="text-xs font-bold uppercase tracking-wider text-[#10B981]">
                Safest Route Recommended
              </h3>
              <p className="mt-1 text-xs leading-relaxed text-[#F1F5F9]/90">
                {summary}
              </p>
            </div>
          </div>
        </div>
      )}

      {status === "NO_SAFE_ROUTE" && (
        <div
          role="alert"
          className="rounded-2xl border border-fuchsia-500/45 border-l-4 border-l-fuchsia-500 bg-[#111C2E] p-4 shadow-lg shadow-black/20"
        >
          <div className="flex items-start gap-3">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-fuchsia-500/15 text-fuchsia-300">
              <AlertTriangle className="h-4.5 w-4.5" />
            </span>
            <div className="min-w-0">
              <h3 className="text-xs font-bold uppercase tracking-wider text-fuchsia-300">
                No Safe Route — Do Not Travel
              </h3>
              <p className="mt-1 text-xs leading-relaxed text-[#F1F5F9]/90">
                {summary}
              </p>
            </div>
          </div>
        </div>
      )}

      {status === "INSUFFICIENT_FORECAST_COVERAGE" && (
        <div
          role="alert"
          className="rounded-2xl border border-amber-500/45 border-l-4 border-l-amber-400 bg-[#111C2E] p-4 shadow-lg shadow-black/20"
        >
          <div className="flex items-start gap-3">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-amber-500/15 text-amber-300">
              <CloudOff className="h-4.5 w-4.5" />
            </span>
            <div className="min-w-0">
              <h3 className="text-xs font-bold uppercase tracking-wider text-amber-300">
                Insufficient Forecast Coverage
              </h3>
              <p className="mt-1 text-xs leading-relaxed text-[#F1F5F9]/90">
                {summary}
              </p>
              {hasNoSafeRoute && (
                <p className="mt-1.5 text-xs font-medium text-fuchsia-300">
                  Additionally, one or more evaluated routes contain No Travel
                  weather segments.
                </p>
              )}
            </div>
          </div>
        </div>
      )}

      {(routeCountNotice || truckModeNotice || weatherNotice || restrictionNote) && (
        <div className="space-y-2 rounded-xl border border-[#26364A] bg-[#111C2E]/80 p-3 text-[11px] text-[#94A3B8]">
          {weatherNotice && (
            <p className="flex items-start gap-2 text-amber-300">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>{weatherNotice}</span>
            </p>
          )}
          {routeCountNotice && (
            <p className="flex items-start gap-2 text-amber-300">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>{routeCountNotice}</span>
            </p>
          )}
          {truckModeNotice && (
            <p className="flex items-start gap-2 text-[#F1F5F9]/90">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#38BDF8]" />
              <span>{truckModeNotice}</span>
            </p>
          )}
          {restrictionNote && (
            <p className="flex items-start gap-2 text-[#94A3B8]">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#94A3B8]/80" />
              <span>{restrictionNote}</span>
            </p>
          )}
        </div>
      )}
    </div>
  );
}
