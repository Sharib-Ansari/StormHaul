/**
 * Always displays required basemap, routing, Open-Meteo CC BY 4.0 attributions, and project ownership.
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

  const uniqueCredits = Array.from(new Set(credits));

  return (
    <footer className="mt-6 border-t border-[#26364A]/80 bg-[#080F1D]/95 px-4 py-5 text-[11px] text-[#94A3B8] sm:px-6">
      <div className="mx-auto flex max-w-[1440px] flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
          <span className="font-semibold text-[#F1F5F9]">StormHaul</span>
          <span className="text-[#26364A]" aria-hidden="true">
            •
          </span>
          <span>Weather-Aware Truck Routing</span>
          <span className="text-[#26364A]" aria-hidden="true">
            •
          </span>
          <span className="text-[#94A3B8]">
            Designed &amp; Developed by Sharib Ansari
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[#94A3B8]/90">
          {uniqueCredits.map((text) => (
            <span key={text}>{text}</span>
          ))}
        </div>
      </div>
    </footer>
  );
}
