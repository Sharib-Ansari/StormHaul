// Read the backend URL from frontend/.env, falling back to local Django dev port.
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
).replace(/\/+$/, "");

/**
 * Fetches backend health and readiness metadata from Django's /api/health/ endpoint.
 * Accepts an optional AbortSignal so React can cancel in-flight requests on unmount.
 */
export async function fetchHealthStatus(signal) {
  const response = await fetch(`${API_BASE_URL}/api/health/`, {
    method: "GET",
    headers: {
      Accept: "application/json",
    },
    signal,
  });

  if (!response.ok) {
    throw new Error(`Health check failed with HTTP ${response.status}`);
  }

  return await response.json();
}
