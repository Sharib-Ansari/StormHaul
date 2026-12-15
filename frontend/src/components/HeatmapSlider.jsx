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
  const progressPct = Math.round((sliderHour / 48) * 100);

  return (
    <div className="rounded-2xl border border-[#26364A] bg-[#111C2E] p-4 shadow-xl shadow-black/25">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <button
            type="button"
            onClick={onTogglePlay}
            aria-label={isPlaying ? "Pause forecast animation" : "Play forecast animation"}
            className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border transition ${
              isPlaying
                ? "border-[#38BDF8] bg-[#38BDF8]/15 text-[#38BDF8]"
                : "border-[#26364A] bg-[#172438] text-[#38BDF8] hover:border-[#38BDF8]/60 hover:text-[#F1F5F9]"
            }`}
          >
            {isPlaying ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
          </button>

          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-[#F1F5F9] sm:text-sm">
                0–48h Corridor Weather Heatmap
              </span>
              <span className="rounded-md border border-[#38BDF8]/40 bg-[#38BDF8]/15 px-2 py-0.5 font-mono text-[11px] font-semibold tabular-nums text-[#38BDF8]">
                +{sliderHour}h
              </span>
              {isOutOfHorizon && (
                <span className="rounded-md border border-[#26364A] bg-[#172438] px-2 py-0.5 text-[11px] text-[#94A3B8]">
                  Partial / Out of Horizon
                </span>
              )}
            </div>
            <p className="mt-1 text-[11px] text-[#94A3B8]">
              Forecast timestamp:{" "}
              <span className="font-mono tabular-nums text-[#F1F5F9]">
                {formatUtcDateTime(activeIso)}
              </span>{" "}
              <span className="text-[#94A3B8]/75">
                • Visual corridor overlay only; route rankings remain locked to checkpoint ETAs
              </span>
            </p>
          </div>
        </div>

        <span className="rounded-lg border border-[#26364A] bg-[#080F1D]/70 px-2.5 py-1 font-mono text-[11px] tabular-nums text-[#94A3B8]">
          {heatmap.points.length} corridor cells
        </span>
      </div>

      <div className="mt-4 space-y-1.5">
        <div className="flex items-center gap-3">
          <span className="font-mono text-[11px] tabular-nums text-[#94A3B8]">
            0h
          </span>
          <input
            type="range"
            min={0}
            max={48}
            step={1}
            value={sliderHour}
            onChange={(e) => onChangeHour(Number(e.target.value))}
            aria-label="Forecast hour offset"
            style={{
              background: `linear-gradient(to right, #38BDF8 ${progressPct}%, #172438 ${progressPct}%)`,
            }}
            className="stormhaul-slider w-full cursor-pointer"
          />
          <span className="font-mono text-[11px] tabular-nums text-[#94A3B8]">
            48h
          </span>
        </div>

        <div
          aria-hidden="true"
          className="flex items-center justify-between px-6 font-mono text-[10px] tabular-nums text-[#94A3B8]/60"
        >
          <span>Dep</span>
          <span>12h</span>
          <span>24h</span>
          <span>36h</span>
          <span>End</span>
        </div>
      </div>
    </div>
  );
}
