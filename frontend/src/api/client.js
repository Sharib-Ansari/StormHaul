// Read the backend URL from frontend/.env, falling back to local Django dev port.
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
).replace(/\/+$/, "");

async function buildApiError(response, fallbackMessage) {
  let message = `${fallbackMessage} (HTTP ${response.status})`;
  let fallbackNote = null;
  let errorCode = null;

  try {
    const errorData = await response.json();
    if (errorData?.detail) {
      message = errorData.detail;
      fallbackNote = errorData.fallback_note || null;
      errorCode = errorData.error_code || null;
    } else if (typeof errorData === "object" && errorData !== null) {
      const firstKey = Object.keys(errorData)[0];
      const firstVal = errorData[firstKey];
      if (Array.isArray(firstVal) && firstVal.length > 0) {
        message = `${firstKey}: ${firstVal[0]}`;
      } else if (typeof firstVal === "string") {
        message = `${firstKey}: ${firstVal}`;
      }
    }
  } catch {
    // Response was not JSON; keep fallback HTTP error message.
  }

  const err = new Error(message);
  err.fallbackNote = fallbackNote;
  err.errorCode = errorCode;
  return err;
}

/**
 * Fetches backend health and readiness metadata from Django's /api/health/ endpoint.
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
    throw await buildApiError(response, "Health check failed");
  }

  return await response.json();
}

/**
 * Searches place suggestions via Django's /api/geocode/ endpoint (TomTom proxy).
 */
export async function searchLocations(query, limit = 5, signal) {
  const params = new URLSearchParams({
    q: query,
    limit: String(limit),
  });

  const response = await fetch(`${API_BASE_URL}/api/geocode/?${params.toString()}`, {
    method: "GET",
    headers: {
      Accept: "application/json",
    },
    signal,
  });

  if (!response.ok) {
    throw await buildApiError(response, "Location search failed");
  }

  return await response.json();
}

/**
 * Submits trip parameters to Django's POST /api/routes/analyze/ endpoint.
 */
export async function analyzeRoutes(payload, signal) {
  const response = await fetch(`${API_BASE_URL}/api/routes/analyze/`, {
    method: "POST",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
    signal,
  });

  if (!response.ok) {
    throw await buildApiError(response, "Route analysis failed");
  }

  return await response.json();
}
