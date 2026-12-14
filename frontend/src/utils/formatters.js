/**
 * Format seconds into a compact human-readable travel duration (e.g. "1h 42m").
 */
export function formatDuration(totalSeconds) {
  if (totalSeconds === null || totalSeconds === undefined) return "—";
  const totalMinutes = Math.max(1, Math.round(totalSeconds / 60));
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  if (hours === 0) return `${minutes}m`;
  return `${hours}h ${minutes}m`;
}

/**
 * Format miles with one decimal place (e.g. "92.1 mi").
 */
export function formatMiles(miles) {
  if (miles === null || miles === undefined) return "—";
  return `${Number(miles).toFixed(1)} mi`;
}

/**
 * Format an ISO-8601 timestamp into a readable UTC string.
 */
export function formatUtcDateTime(isoString) {
  if (!isoString) return "—";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  const formatted = date.toLocaleString("en-US", {
    timeZone: "UTC",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
  return `${formatted} UTC`;
}

/**
 * Compute default departure value (1 hour from now) formatted for <input type="datetime-local">.
 */
export function getDefaultDepartureLocalInput() {
  const date = new Date(Date.now() + 60 * 60 * 1000);
  date.setSeconds(0, 0);
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${year}-${month}-${day}T${hours}:${minutes}`;
}

/**
 * Convert an HTML datetime-local value into a UTC ISO-8601 string.
 */
export function localInputToIsoUtc(localValue) {
  const parsed = new Date(localValue);
  if (Number.isNaN(parsed.getTime())) {
    return null;
  }
  return parsed.toISOString();
}

/**
 * Return an ISO UTC timestamp for `startIso + offsetHours`.
 */
export function addHoursToIso(startIso, offsetHours) {
  const base = new Date(startIso);
  if (Number.isNaN(base.getTime())) return null;
  return new Date(base.getTime() + offsetHours * 3600 * 1000).toISOString();
}
