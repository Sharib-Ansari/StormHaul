import { formatMiles, formatUtcDateTime } from "../utils/formatters.js";
import { getRiskStyle } from "../utils/riskColors.js";

/**
 * Scrollable checkpoint breakdown for the currently selected route.
 * Clicking a checkpoint focuses it on the map and opens its telemetry popup.
 */
export function CheckpointDrawer({
  route,
  focusedCheckpointIndex = null,
  onSelectCheckpoint,
}) {
  if (!route) return null;

  return (
    <div className="rounded-2xl border border-[#26364A] bg-[#111C2E] p-4 shadow-xl shadow-black/25">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wider text-[#F1F5F9]">
            Checkpoints — {route.label}
          </h3>
          <p className="text-[11px] text-[#94A3B8]">
            {route.checkpoints.length} checkpoints evaluated at route ETAs • Click any row to locate on map
          </p>
        </div>
        <span className="rounded-md border border-[#26364A] bg-[#080F1D]/70 px-2 py-0.5 font-mono text-[11px] tabular-nums text-[#94A3B8]">
          {route.checkpoints.length} pts
        </span>
      </div>

      <div className="max-h-72 overflow-y-auto rounded-xl border border-[#26364A] bg-[#080F1D]/60">
        <table className="w-full border-collapse text-left text-[11px] sm:text-xs">
          <thead className="sticky top-0 z-10 border-b border-[#26364A] bg-[#172438] text-[10px] font-semibold uppercase tracking-wider text-[#94A3B8]">
            <tr>
              <th className="px-2.5 py-2.5 sm:px-3.5">Mile</th>
              <th className="hidden px-3.5 py-2.5 sm:table-cell">ETA</th>
              <th className="px-2 py-2.5 sm:px-3.5">Wind</th>
              <th className="px-2 py-2.5 sm:px-3.5">Rain / Snow</th>
              <th className="px-2.5 py-2.5 sm:px-3.5">Risk</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#26364A]/60">
            {route.checkpoints.map((cp) => {
              const riskStyle = getRiskStyle(cp.risk.level);
              const weather = cp.weather;
              const isFocused = focusedCheckpointIndex === cp.index;

              return (
                <tr
                  key={cp.index}
                  onClick={() => onSelectCheckpoint?.(cp)}
                  className={`cursor-pointer transition ${
                    isFocused
                      ? "bg-[#38BDF8]/15"
                      : "hover:bg-[#172438]/75"
                  }`}
                >
                  <td className="px-2.5 py-2.5 font-mono font-medium tabular-nums text-[#F1F5F9] sm:px-3.5">
                    <span>{formatMiles(cp.mile_marker)}</span>
                    <span className="mt-0.5 block text-[10px] font-normal text-[#94A3B8] sm:hidden">
                      {formatUtcDateTime(cp.eta)}
                    </span>
                  </td>
                  <td className="hidden px-3.5 py-2.5 font-mono text-[11px] tabular-nums text-[#94A3B8] sm:table-cell">
                    {formatUtcDateTime(cp.eta)}
                  </td>
                  <td className="px-2 py-2.5 font-mono tabular-nums text-[#F1F5F9] sm:px-3.5">
                    <span>
                      {weather.wind_mph !== null ? `${weather.wind_mph} mph` : "N/A"}
                    </span>
                    {weather.wind_gusts_mph !== null &&
                      weather.wind_gusts_mph !== undefined && (
                        <span className="block text-[10px] text-[#94A3B8] sm:ml-1.5 sm:inline">
                          (g {weather.wind_gusts_mph})
                        </span>
                      )}
                  </td>
                  <td className="px-2 py-2.5 font-mono tabular-nums text-[#F1F5F9]/90 sm:px-3.5">
                    {weather.liquid_rain_in_hr !== null
                      ? `${weather.liquid_rain_in_hr.toFixed(2)}`
                      : "N/A"}{" "}
                    <span className="text-[#94A3B8]">/</span>{" "}
                    {weather.snow_in_hr !== null
                      ? `${weather.snow_in_hr.toFixed(2)} in`
                      : "N/A"}
                  </td>
                  <td className="px-2.5 py-2.5 sm:px-3.5">
                    <span
                      className={`inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[10px] font-medium sm:gap-1.5 sm:px-2 sm:text-[11px] ${riskStyle.badge}`}
                    >
                      <span className={`h-1.5 w-1.5 rounded-full ${riskStyle.dot}`} />
                      <span>
                        {cp.risk.level}
                        {cp.risk.load_rule_applied && " (Load)"}
                      </span>
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
