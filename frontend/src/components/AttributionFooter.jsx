/**
 * Always displays required basemap, routing, and Open-Meteo CC BY 4.0 attributions.
 */
export function AttributionFooter({ backendAttributions }) {
  const hasCartoKey = Boolean((import.meta.env.VITE_CARTO_API_KEY || "").trim());
  const basemapCredit = hasCartoKey
    ? "© OpenStreetMap contributors, © CARTO"
    : "© OpenStreetMap contributors";

  const credits = [
    basemapCredit,
    ...(backendAttributions && backendAttributions.length > 0
      ? backendAttributions
      : ["Weather data by Open-Meteo.com (CC BY 4.0)"]),
  ];

  return (
    <footer className="border-t border-slate-800/80 bg-slate-950/80 px-6 py-3 text-center text-[11px] text-slate-400">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
        <span>StormHaul — Weather-Aware Truck Routing</span>
        <div className="flex flex-wrap items-center gap-3">
          {credits.map((text) => (
            <span key={text}>{text}</span>
          ))}
        </div>
      </div>
    </footer>
  );
}
