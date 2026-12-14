import { useState } from "react";
import { ArrowUpDown, Loader2, Navigation, Scale } from "lucide-react";
import {
  getDefaultDepartureLocalInput,
  localInputToIsoUtc,
} from "../utils/formatters.js";
import { LocationInput } from "./LocationInput.jsx";

const INTERVAL_OPTIONS = [10, 25, 50];

/**
 * Dispatch trip configuration form:
 * - Origin & destination (with TomTom autocomplete)
 * - Departure date/time
 * - Cargo load weight (lbs)
 * - Checkpoint sampling interval (10 / 25 / 50 miles)
 */
export function TripForm({ onAnalyze, isLoading }) {
  const [origin, setOrigin] = useState("");
  const [destination, setDestination] = useState("");
  const [departureLocal, setDepartureLocal] = useState(
    getDefaultDepartureLocalInput,
  );
  const [loadWeightLbs, setLoadWeightLbs] = useState("42000");
  const [intervalMiles, setIntervalMiles] = useState(25);
  const [errors, setErrors] = useState({});

  function getLabel(loc) {
    return (typeof loc === "string" ? loc : loc?.label || "").trim();
  }

  function handleSwapLocations() {
    setOrigin(destination);
    setDestination(origin);
    setErrors((prev) => ({ ...prev, origin: null, destination: null }));
  }

  function validateForm() {
    const nextErrors = {};
    const originText = getLabel(origin);
    const destText = getLabel(destination);

    if (originText.length < 2) {
      nextErrors.origin = "Enter an origin city or address (at least 2 characters).";
    }
    if (destText.length < 2) {
      nextErrors.destination =
        "Enter a destination city or address (at least 2 characters).";
    }
    if (
      originText.length >= 2 &&
      destText.length >= 2 &&
      originText.toLowerCase() === destText.toLowerCase()
    ) {
      nextErrors.destination = "Destination must be different from origin.";
    }

    const departureIso = localInputToIsoUtc(departureLocal);
    if (!departureIso) {
      nextErrors.departureTime = "Select a valid departure date and time.";
    } else {
      const depMs = new Date(departureIso).getTime();
      const nowMs = Date.now();
      if (depMs < nowMs - 60 * 60 * 1000) {
        nextErrors.departureTime =
          "Departure time cannot be more than 1 hour in the past.";
      } else if (depMs > nowMs + 15 * 24 * 60 * 60 * 1000) {
        nextErrors.departureTime =
          "Departure time cannot exceed 15 days ahead (16-day forecast limit).";
      }
    }

    const parsedWeight = Number(loadWeightLbs);
    if (
      loadWeightLbs.trim() === "" ||
      Number.isNaN(parsedWeight) ||
      parsedWeight < 0 ||
      parsedWeight > 200000
    ) {
      nextErrors.loadWeight =
        "Enter a valid cargo load weight between 0 and 200,000 lbs.";
    }

    setErrors(nextErrors);
    return Object.keys(nextErrors).length === 0 ? departureIso : null;
  }

  function handleSubmit(event) {
    event.preventDefault();
    const departureIso = validateForm();
    if (!departureIso) return;

    onAnalyze({
      origin: typeof origin === "string" ? origin.trim() : origin,
      destination:
        typeof destination === "string" ? destination.trim() : destination,
      departure_time: departureIso,
      load_weight_lbs: Number(loadWeightLbs),
      checkpoint_interval_miles: intervalMiles,
    });
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <div className="space-y-2">
        <LocationInput
          id="origin-input"
          label="Origin"
          placeholder="e.g. Chicago, IL"
          value={origin}
          onChange={(val) => {
            setOrigin(val);
            setErrors((prev) => ({ ...prev, origin: null }));
          }}
          error={errors.origin}
        />

        <div className="flex justify-end">
          <button
            type="button"
            onClick={handleSwapLocations}
            className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800/80 px-2 py-1 text-[11px] text-slate-300 transition hover:border-slate-600 hover:text-white"
          >
            <ArrowUpDown className="h-3 w-3" />
            Swap
          </button>
        </div>

        <LocationInput
          id="destination-input"
          label="Destination"
          placeholder="e.g. Milwaukee, WI"
          value={destination}
          onChange={(val) => {
            setDestination(val);
            setErrors((prev) => ({ ...prev, destination: null }));
          }}
          error={errors.destination}
        />
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
        <div>
          <label
            htmlFor="departure-input"
            className="mb-1 block text-xs font-medium text-slate-300"
          >
            Departure (Local Time)
          </label>
          <input
            id="departure-input"
            type="datetime-local"
            value={departureLocal}
            onChange={(e) => {
              setDepartureLocal(e.target.value);
              setErrors((prev) => ({ ...prev, departureTime: null }));
            }}
            aria-invalid={Boolean(errors.departureTime)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
          />
          {errors.departureTime && (
            <p className="mt-1 text-xs text-rose-400">{errors.departureTime}</p>
          )}
        </div>

        <div>
          <label
            htmlFor="load-weight-input"
            className="mb-1 flex items-center gap-1 text-xs font-medium text-slate-300"
          >
            <Scale className="h-3.5 w-3.5 text-slate-400" />
            Cargo Load Weight (lbs)
          </label>
          <input
            id="load-weight-input"
            type="number"
            min="0"
            max="200000"
            step="500"
            value={loadWeightLbs}
            onChange={(e) => {
              setLoadWeightLbs(e.target.value);
              setErrors((prev) => ({ ...prev, loadWeight: null }));
            }}
            placeholder="e.g. 42000"
            aria-invalid={Boolean(errors.loadWeight)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 focus:border-sky-500 focus:outline-none"
          />
          {errors.loadWeight && (
            <p className="mt-1 text-xs text-rose-400">{errors.loadWeight}</p>
          )}
        </div>
      </div>

      <div>
        <span className="mb-1.5 block text-xs font-medium text-slate-300">
          Checkpoint Sampling Interval
        </span>
        <div
          role="group"
          aria-label="Checkpoint sampling interval"
          className="grid grid-cols-3 gap-2"
        >
          {INTERVAL_OPTIONS.map((miles) => {
            const active = intervalMiles === miles;
            return (
              <button
                key={miles}
                type="button"
                onClick={() => setIntervalMiles(miles)}
                aria-pressed={active}
                className={`rounded-lg border px-3 py-2 text-xs font-semibold transition ${
                  active
                    ? "border-sky-500 bg-sky-500/20 text-sky-300"
                    : "border-slate-700 bg-slate-950 text-slate-400 hover:border-slate-600 hover:text-slate-200"
                }`}
              >
                Every {miles} mi
              </button>
            );
          })}
        </div>
      </div>

      <button
        type="submit"
        disabled={isLoading}
        className="flex w-full items-center justify-center gap-2 rounded-lg bg-sky-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-sky-500 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {isLoading ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" />
            Analyzing Truck Routes & Weather...
          </>
        ) : (
          <>
            <Navigation className="h-4 w-4" />
            Analyze Truck Routes
          </>
        )}
      </button>
    </form>
  );
}
