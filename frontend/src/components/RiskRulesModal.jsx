import { useEffect } from "react";
import { Scale, ShieldAlert, Wind, X } from "lucide-react";
import { getRiskStyle } from "../utils/riskColors.js";

const WEATHER_THRESHOLDS = [
  {
    level: "Low",
    wind: "< 15 mph",
    rain: "< 0.10 in/hr",
    snow: "0.00 in/hr",
    meaning: "Normal truck operating conditions.",
  },
  {
    level: "Moderate",
    wind: "15–24 mph",
    rain: "0.10–0.29 in/hr",
    snow: "0.01–0.24 in/hr",
    meaning: "Noticeable crosswinds or light precipitation.",
  },
  {
    level: "High",
    wind: "25–34 mph",
    rain: "0.30–0.49 in/hr",
    snow: "0.25–0.74 in/hr",
    meaning: "Elevated braking distance & high-profile sway risk.",
  },
  {
    level: "Severe",
    wind: "35–49 mph",
    rain: "≥ 0.50 in/hr",
    snow: "0.75–1.99 in/hr",
    meaning: "Hazardous highway conditions; avoid if alternatives exist.",
  },
  {
    level: "No Travel",
    wind: "≥ 50 mph",
    rain: "—",
    snow: "≥ 2.00 in/hr",
    meaning: "Unsafe for freight transit; route is blocked from recommendation.",
  },
  {
    level: "Unknown",
    wind: "Unavailable",
    rain: "Unavailable",
    snow: "Unavailable",
    meaning: "Missing forecast or outside horizon; blocks safe recommendation.",
  },
];

export function RiskRulesModal({ isOpen, onClose }) {
  useEffect(() => {
    if (!isOpen) return;
    function handleKeyDown(event) {
      if (event.key === "Escape") {
        onClose();
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-labelledby="risk-rules-title"
    >
      <div
        className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-[#26364A] bg-[#111C2E] p-5 shadow-2xl sm:p-6"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 border-b border-[#26364A] pb-4">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#38BDF8]/30 bg-[#38BDF8]/10 text-[#38BDF8]">
              <ShieldAlert className="h-4.5 w-4.5" />
            </span>
            <div>
              <h2 id="risk-rules-title" className="text-base font-semibold text-[#F1F5F9]">
                StormHaul Risk Engine &amp; Ranking Rules
              </h2>
              <p className="text-xs text-[#94A3B8]">
                Deterministic thresholds evaluated at each checkpoint ETA
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close risk rules"
            className="rounded-lg border border-[#26364A] bg-[#172438] p-1.5 text-[#94A3B8] transition hover:border-[#38BDF8]/50 hover:text-[#F1F5F9]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-4 space-y-5">
          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-[#94A3B8]">
              1. Weather Severity Thresholds (Highest Factor Wins)
            </h3>
            <div className="overflow-x-auto rounded-xl border border-[#26364A] bg-[#080F1D]/70">
              <table className="w-full border-collapse text-left text-xs">
                <thead className="border-b border-[#26364A] bg-[#172438]/80 text-[11px] uppercase tracking-wider text-[#94A3B8]">
                  <tr>
                    <th className="px-3 py-2">Level</th>
                    <th className="px-3 py-2">Wind</th>
                    <th className="px-3 py-2">Rain + Showers</th>
                    <th className="px-3 py-2">Snowfall</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#26364A]/60 font-mono tabular-nums">
                  {WEATHER_THRESHOLDS.map((row) => {
                    const style = getRiskStyle(row.level);
                    return (
                      <tr key={row.level}>
                        <td className="px-3 py-2 font-sans">
                          <span
                            className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium ${style.badge}`}
                          >
                            {row.level}
                          </span>
                        </td>
                        <td className="px-3 py-2 text-[#F1F5F9]">{row.wind}</td>
                        <td className="px-3 py-2 text-[#F1F5F9]">{row.rain}</td>
                        <td className="px-3 py-2 text-[#F1F5F9]">{row.snow}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-[#26364A] bg-[#172438]/70 p-3.5">
              <div className="flex items-center gap-2 text-xs font-semibold text-[#F1F5F9]">
                <Scale className="h-4 w-4 text-[#38BDF8]" />
                <span>Cargo Weight Wind Escalation</span>
              </div>
              <ul className="mt-2 space-y-1.5 text-xs text-[#94A3B8]">
                <li>
                  • Cargo &gt; <span className="font-mono text-[#F1F5F9]">30,000 lbs</span> &amp; wind ≥{" "}
                  <span className="font-mono text-[#F1F5F9]">25 mph</span>: escalates to at least{" "}
                  <span className="font-semibold text-yellow-300">Moderate</span>.
                </li>
                <li>
                  • Cargo &gt; <span className="font-mono text-[#F1F5F9]">40,000 lbs</span> &amp; wind ≥{" "}
                  <span className="font-mono text-[#F1F5F9]">35 mph</span>: escalates to at least{" "}
                  <span className="font-semibold text-red-300">Severe</span>.
                </li>
              </ul>
            </div>

            <div className="rounded-xl border border-[#26364A] bg-[#172438]/70 p-3.5">
              <div className="flex items-center gap-2 text-xs font-semibold text-[#F1F5F9]">
                <Wind className="h-4 w-4 text-[#10B981]" />
                <span>Safety Gate &amp; Route Ranking</span>
              </div>
              <p className="mt-2 text-xs text-[#94A3B8]">
                Eligible routes must have <span className="font-mono text-[#F1F5F9]">0 No Travel</span> and{" "}
                <span className="font-mono text-[#F1F5F9]">0 Unknown</span> miles. Eligible routes are ranked by:
              </p>
              <ol className="mt-1.5 list-inside list-decimal space-y-0.5 font-mono text-[11px] text-[#F1F5F9]">
                <li>Lowest Severe miles</li>
                <li>Lowest High miles</li>
                <li>Lowest Average risk score</li>
                <li>Shortest travel duration</li>
              </ol>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
