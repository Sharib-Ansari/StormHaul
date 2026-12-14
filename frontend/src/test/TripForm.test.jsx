import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { TripForm } from "../components/TripForm.jsx";

describe("TripForm", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("shows validation errors for missing locations, matching endpoints, and invalid load weight", async () => {
    const onAnalyze = vi.fn();
    render(<TripForm onAnalyze={onAnalyze} isLoading={false} />);

    // Empty submit -> origin and destination errors
    fireEvent.click(screen.getByRole("button", { name: /Analyze Truck Routes/i }));
    expect(await screen.findByText(/Enter an origin city/i)).toBeInTheDocument();
    expect(screen.getByText(/Enter a destination city/i)).toBeInTheDocument();
    expect(onAnalyze).not.toHaveBeenCalled();

    // Matching origin & destination + invalid negative weight
    fireEvent.change(screen.getByLabelText(/Origin/i), {
      target: { value: "Chicago, IL" },
    });
    fireEvent.change(screen.getByLabelText(/Destination/i), {
      target: { value: "chicago, il" },
    });
    fireEvent.change(screen.getByLabelText(/Cargo Load Weight/i), {
      target: { value: "-500" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Analyze Truck Routes/i }));

    expect(
      await screen.findByText(/Destination must be different from origin/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/between 0 and 200,000 lbs/i),
    ).toBeInTheDocument();
    expect(onAnalyze).not.toHaveBeenCalled();
  });

  it("submits selected autocomplete coordinates and 10/25/50 mile interval", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        results: [{ label: "Chicago, IL, USA", lat: 41.8781, lng: -87.6298 }],
      }),
    });

    const onAnalyze = vi.fn();
    render(<TripForm onAnalyze={onAnalyze} isLoading={false} />);

    // Type into Origin and pick suggestion
    fireEvent.change(screen.getByLabelText(/Origin/i), {
      target: { value: "Chicago" },
    });

    await waitFor(
      () => {
        expect(screen.getByText("Chicago, IL, USA")).toBeInTheDocument();
      },
      { timeout: 2000 },
    );
    fireEvent.click(screen.getByText("Chicago, IL, USA"));

    fireEvent.change(screen.getByLabelText(/Destination/i), {
      target: { value: "Milwaukee, WI" },
    });
    fireEvent.change(screen.getByLabelText(/Cargo Load Weight/i), {
      target: { value: "44000" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Every 10 mi/i }));
    fireEvent.click(screen.getByRole("button", { name: /Analyze Truck Routes/i }));

    expect(onAnalyze).toHaveBeenCalledTimes(1);
    const payload = onAnalyze.mock.calls[0][0];
    expect(payload.origin).toEqual({
      label: "Chicago, IL, USA",
      lat: 41.8781,
      lng: -87.6298,
    });
    expect(payload.destination).toBe("Milwaukee, WI");
    expect(payload.load_weight_lbs).toBe(44000);
    expect(payload.checkpoint_interval_miles).toBe(10);
  });

  it("disambiguates similar place names with country information while preserving coordinates and country code", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      if (String(url).includes("q=China")) {
        return {
          ok: true,
          json: async () => ({
            results: [
              { label: "China, ME", lat: 44.4787, lng: -69.517, country: "US" },
              { label: "China, Nuevo León", lat: 25.706, lng: -99.237, country: "MX" },
            ],
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({
          results: [
            { label: "Bengaluru, Karnataka, India", lat: 12.9716, lng: 77.5946, country: "IN" },
          ],
        }),
      };
    });

    const onAnalyze = vi.fn();
    render(<TripForm onAnalyze={onAnalyze} isLoading={false} />);

    fireEvent.change(screen.getByLabelText(/Origin/i), {
      target: { value: "Bengaluru, Karnataka, India" },
    });
    fireEvent.change(screen.getByLabelText(/Destination/i), {
      target: { value: "China" },
    });

    await waitFor(
      () => {
        expect(screen.getByText("China, Maine, USA")).toBeInTheDocument();
      },
      { timeout: 2000 },
    );
    expect(screen.getByText("China, Nuevo León, MX")).toBeInTheDocument();

    fireEvent.click(screen.getByText("China, Maine, USA"));
    fireEvent.click(screen.getByRole("button", { name: /Analyze Truck Routes/i }));

    expect(onAnalyze).toHaveBeenCalledTimes(1);
    expect(onAnalyze.mock.calls[0][0].destination).toEqual({
      label: "China, Maine, USA",
      lat: 44.4787,
      lng: -69.517,
      country: "US",
    });
  });
});
