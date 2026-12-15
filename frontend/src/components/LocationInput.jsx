import { useEffect, useRef, useState } from "react";
import { CheckCircle2, Loader2, MapPin } from "lucide-react";
import { searchLocations } from "../api/client.js";

const US_STATE_NAMES = {
  AL: "Alabama", AK: "Alaska", AZ: "Arizona", AR: "Arkansas", CA: "California",
  CO: "Colorado", CT: "Connecticut", DE: "Delaware", DC: "District of Columbia",
  FL: "Florida", GA: "Georgia", HI: "Hawaii", ID: "Idaho", IL: "Illinois",
  IN: "Indiana", IA: "Iowa", KS: "Kansas", KY: "Kentucky", LA: "Louisiana",
  ME: "Maine", MD: "Maryland", MA: "Massachusetts", MI: "Michigan", MN: "Minnesota",
  MS: "Mississippi", MO: "Missouri", MT: "Montana", NE: "Nebraska", NV: "Nevada",
  NH: "New Hampshire", NJ: "New Jersey", NM: "New Mexico", NY: "New York",
  NC: "North Carolina", ND: "North Dakota", OH: "Ohio", OK: "Oklahoma", OR: "Oregon",
  PA: "Pennsylvania", RI: "Rhode Island", SC: "South Carolina", SD: "South Dakota",
  TN: "Tennessee", TX: "Texas", UT: "Utah", VT: "Vermont", VA: "Virginia",
  WA: "Washington", WV: "West Virginia", WI: "Wisconsin", WY: "Wyoming",
};

export function formatSuggestionLabel(item) {
  let label = String(item?.label || "").trim();
  const country = String(item?.country || "").trim().toUpperCase();
  if (!label) return "";

  if (country === "US") {
    const match = label.match(/,\s*([A-Z]{2})$/);
    if (match && US_STATE_NAMES[match[1]]) {
      label = `${label.slice(0, -match[0].length)}, ${US_STATE_NAMES[match[1]]}`;
    }
    if (!/,\s*(USA|United States|US)$/i.test(label)) {
      label = `${label}, USA`;
    }
  } else if (country && !label.toLowerCase().endsWith(`, ${country.toLowerCase()}`)) {
    const countryDisplay = country === "IN" ? "India" : country;
    if (!label.toLowerCase().endsWith(`, ${countryDisplay.toLowerCase()}`)) {
      label = `${label}, ${countryDisplay}`;
    }
  }

  return label;
}

/**
 * Location text input with debounced TomTom autocomplete suggestions via Django.
 *
 * Stores either:
 * - A verified suggestion object { label, lat, lng } when clicked from the dropdown, or
 * - Raw text so Django can still resolve it cleanly on form submit.
 */
export function LocationInput({
  id,
  label,
  placeholder,
  value,
  onChange,
  error,
}) {
  const [suggestions, setSuggestions] = useState([]);
  const [isOpen, setIsOpen] = useState(false);
  const [isSearching, setIsSearching] = useState(false);
  const [searchError, setSearchError] = useState(null);
  const containerRef = useRef(null);
  const skipNextFetchRef = useRef(false);

  const queryText = typeof value === "string" ? value : value?.label || "";
  const isVerifiedCoords =
    typeof value === "object" &&
    value !== null &&
    typeof value.lat === "number" &&
    typeof value.lng === "number";

  useEffect(() => {
    function handleOutsideClick(event) {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setIsOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  useEffect(() => {
    if (skipNextFetchRef.current) {
      skipNextFetchRef.current = false;
      return;
    }

    const trimmed = queryText.trim();
    if (isVerifiedCoords || trimmed.length < 2) {
      setSuggestions([]);
      setSearchError(null);
      return;
    }

    const controller = new AbortController();
    const timerId = setTimeout(async () => {
      setIsSearching(true);
      setSearchError(null);
      try {
        const data = await searchLocations(trimmed, 5, controller.signal);
        setSuggestions(data.results || []);
        setIsOpen(true);
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        setSuggestions([]);
        setSearchError(
          err instanceof Error ? err.message : "Autocomplete unavailable.",
        );
      } finally {
        setIsSearching(false);
      }
    }, 350);

    return () => {
      clearTimeout(timerId);
      controller.abort();
    };
  }, [queryText, isVerifiedCoords]);

  function handleTextChange(event) {
    setIsOpen(true);
    onChange(event.target.value);
  }

  function handleSelect(item) {
    skipNextFetchRef.current = true;
    setSuggestions([]);
    setIsOpen(false);
    setSearchError(null);
    onChange({
      label: formatSuggestionLabel(item),
      lat: item.lat,
      lng: item.lng,
      ...(item.country ? { country: item.country } : {}),
    });
  }

  return (
    <div ref={containerRef} className="relative">
      <div className="mb-1.5 flex items-center justify-between gap-2">
        <label htmlFor={id} className="text-xs font-medium text-[#F1F5F9]">
          {label}
        </label>
        {isVerifiedCoords && (
          <span className="inline-flex items-center gap-1 rounded-full border border-[#10B981]/35 bg-[#10B981]/10 px-2 py-0.5 text-[10px] font-medium text-[#10B981]">
            <CheckCircle2 className="h-3 w-3" />
            Verified
          </span>
        )}
      </div>

      <div className="relative">
        <MapPin className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-[#38BDF8]/80" />
        <input
          id={id}
          type="text"
          value={queryText}
          onChange={handleTextChange}
          onFocus={() => {
            if (suggestions.length > 0) setIsOpen(true);
          }}
          placeholder={placeholder}
          autoComplete="off"
          aria-invalid={Boolean(error)}
          className="w-full rounded-xl border border-[#26364A] bg-[#172438] py-2 pr-9 pl-9 text-sm text-[#F1F5F9] placeholder-[#94A3B8]/60 transition focus:border-[#38BDF8] focus:ring-2 focus:ring-[#38BDF8]/20 focus:outline-none"
        />
        {isSearching && (
          <Loader2 className="absolute top-2.5 right-3 h-4 w-4 animate-spin text-[#38BDF8]" />
        )}
      </div>

      {error && <p className="mt-1.5 text-xs text-rose-400">{error}</p>}
      {!error && searchError && (
        <p className="mt-1.5 text-xs text-amber-400">
          Autocomplete note: {searchError} (you can still submit place text)
        </p>
      )}

      {isOpen && suggestions.length > 0 && (
        <ul
          role="listbox"
          aria-label={`${label} suggestions`}
          className="absolute z-30 mt-1.5 max-h-56 w-full overflow-y-auto rounded-xl border border-[#26364A] bg-[#111C2E] py-1 shadow-2xl shadow-black/60"
        >
          {suggestions.map((item, idx) => {
            const displayLabel = formatSuggestionLabel(item);
            return (
              <li key={`${item.lat}-${item.lng}-${idx}`}>
                <button
                  type="button"
                  onClick={() => handleSelect(item)}
                  className="flex w-full items-start justify-between gap-2 px-3 py-2 text-left text-xs text-[#F1F5F9] transition hover:bg-[#172438]"
                >
                  <span className="flex items-start gap-2">
                    <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#38BDF8]" />
                    <span className="leading-snug">{displayLabel}</span>
                  </span>
                  {item.country && (
                    <span className="shrink-0 rounded-md border border-[#26364A] bg-[#080F1D] px-1.5 py-0.5 font-mono text-[10px] text-[#94A3B8]">
                      {item.country}
                    </span>
                  )}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
