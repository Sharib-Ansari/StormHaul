import { formatMiles, formatUtcDateTime } from "../utils/formatters.js";
import { getRiskStyle } from "../utils/riskColors.js";

/**
 * Scrollable checkpoint breakdown for the currently selected route.
 * Clicking a checkpoint focuses it on the map.
 */
export function CheckpointDrawer({ route, onSelectCheckpoint }) {
  if (!route) return null;

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Checkpoints — {route.label}
          </h3>
          <p className="text-[11px] text-slate-400">
            {route.checkpoints.length} checkpoints evaluated at route ETAs
          </p>
        </div>
      </div>

      <div className="max-h-60 overflow-y-auto rounded-lg border border-slate-800">
        <table className="w-full text-left text-xs">
          <thead className="sticky top-0 bg-slate-950 text-[11px] text-slate-400">
            <tr>
              <th className="px-3 py-2">Mile</th>
              <th className="px-3 py-2">ETA</th>
              <th className="px-3 py-2">Wind</th>
              <th className="px-3 py-2">Rain / Snow</th>
              <th className="px-3 py-2">Risk</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80 bg-slate-900/50">
            {route.checkpoints.map((cp) => {
              const riskStyle = getRiskStyle(cp.risk.level);
              const weather = cp.weather;
              return (
                <tr
                  key={cp.index}
                  onClick={() => onSelectCheckpoint?.(cp)}
                  className="cursor-pointer transition hover:bg-slate-800/70"
                >
                  <td className="px-3 py-2 font-mono text-slate-200">
                    {formatMiles(cp.mile_marker)}
                  </td>
                  <td className="px-3 py-2 text-slate-300">
                    {formatUtcDateTime(cp.eta)}
                  </td>
                  <td className="px-3 py-2 text-slate-200">
                    {weather.wind_mph !== null ? `${weather.wind_mph} mph` : "N/A"}
                  </td>
                  <td className="px-3 py-2 text-slate-300">
                    {weather.liquid_rain_in_hr !== null
                      ? `${weather.liquid_rain_in_hr.toFixed(2)} in`
                      : "N/A"}{" "}
                    /{" "}
                    {weather.snow_in_hr !== null
                      ? `${weather.snow_in_hr.toFixed(2)} in`
                      : "N/A"}
                  </td>
                  <td className="px-3 py-2">
                    <span
                      className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[11px] font-medium ${riskStyle.badge}`}
                    >
                      {cp.risk.level}
                      {cp.risk.load_rule_applied && " (Load)"}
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
