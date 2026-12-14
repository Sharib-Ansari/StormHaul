import { Pause, Play } from "lucide-react";
import { addHoursToIso, formatUtcDateTime } from "../utils/formatters.js";

/**
 * Controls the 0-48h weather heatmap timeline relative to departure time.
 * Scrubbing this slider updates only the corridor heatmap layer; it never
 * recomputes route rankings or checkpoint risk summaries.
 */
export function HeatmapSlider({
  heatmap,
  sliderHour,
  isPlaying,
  onChangeHour,
  onTogglePlay,
}) {
  if (!heatmap) return null;

  const activeIso = addHoursToIso(heatmap.start_time, sliderHour);
  const isOutOfHorizon = (heatmap.out_of_horizon_hours || []).includes(sliderHour);

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/95 p-3.5 shadow-lg">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={onTogglePlay}
            aria-label={isPlaying ? "Pause forecast animation" : "Play forecast animation"}
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-700 bg-slate-800 text-sky-300 transition hover:border-sky-500 hover:text-white"
          >
            {isPlaying ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
          </button>

          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-white">
                0–48h Corridor Weather Heatmap
              </span>
              <span className="rounded bg-sky-500/20 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-sky-300">
                +{sliderHour}h
              </span>
              {isOutOfHorizon && (
                <span className="rounded bg-slate-700 px-1.5 py-0.5 text-[11px] text-slate-300">
                  Partial / Out of Horizon
                </span>
              )}
            </div>
            <p className="text-[11px] text-slate-400">
              Forecast window:{" "}
              <span className="text-slate-200">{formatUtcDateTime(activeIso)}</span>{" "}
              <span className="text-slate-500">
                (visual corridor overlay only; rankings use checkpoint ETAs)
              </span>
            </p>
          </div>
        </div>

        <span className="font-mono text-[11px] text-slate-400">
          {heatmap.points.length} corridor cells
        </span>
      </div>

      <div className="mt-3 flex items-center gap-3">
        <span className="font-mono text-[11px] text-slate-400">0h</span>
        <input
          type="range"
          min={0}
          max={48}
          step={1}
          value={sliderHour}
          onChange={(e) => onChangeHour(Number(e.target.value))}
          aria-label="Forecast hour offset"
          className="h-2 w-full cursor-pointer accent-sky-500"
        />
        <span className="font-mono text-[11px] text-slate-400">48h</span>
      </div>
    </div>
  );
}
