// Shared color and badge styles for all weather risk levels across map, cards, and popups.
export const RISK_COLORS = {
  Low: {
    hex: "#22c55e",
    badge: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
    dot: "bg-emerald-400",
    bar: "bg-emerald-500",
  },
  Moderate: {
    hex: "#eab308",
    badge: "bg-yellow-500/15 text-yellow-300 border-yellow-500/40",
    dot: "bg-yellow-400",
    bar: "bg-yellow-500",
  },
  High: {
    hex: "#f97316",
    badge: "bg-orange-500/15 text-orange-300 border-orange-500/40",
    dot: "bg-orange-400",
    bar: "bg-orange-500",
  },
  Severe: {
    hex: "#ef4444",
    badge: "bg-red-500/15 text-red-300 border-red-500/40",
    dot: "bg-red-500",
    bar: "bg-red-500",
  },
  "No Travel": {
    hex: "#d946ef",
    badge: "bg-fuchsia-500/20 text-fuchsia-300 border-fuchsia-500/50",
    dot: "bg-fuchsia-400",
    bar: "bg-fuchsia-500",
  },
  Unknown: {
    hex: "#94a3b8",
    badge: "bg-slate-500/20 text-slate-300 border-slate-500/40",
    dot: "bg-slate-400",
    bar: "bg-slate-400",
  },
};

export function getRiskStyle(level) {
  return RISK_COLORS[level] || RISK_COLORS.Unknown;
}

export const RISK_LEGEND_ITEMS = [
  { level: "Low", label: "Low (0.00)", color: RISK_COLORS.Low.hex },
  { level: "Moderate", label: "Moderate (0.25)", color: RISK_COLORS.Moderate.hex },
  { level: "High", label: "High (0.50)", color: RISK_COLORS.High.hex },
  { level: "Severe", label: "Severe (0.75)", color: RISK_COLORS.Severe.hex },
  { level: "No Travel", label: "No Travel (1.00)", color: RISK_COLORS["No Travel"].hex },
  { level: "Unknown", label: "Unknown (Unavailable)", color: RISK_COLORS.Unknown.hex },
];
