import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../App.jsx";

describe("App health check", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("displays backend health metadata when /api/health/ succeeds", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        status: "ok",
        service: "stormhaul-backend",
        django_version: "5.2.20",
        python_version: "3.13.7",
        providers: {
          primary_routing: { name: "tomtom", configured: false },
          fallback_routing: { name: "here", configured: false },
          weather: { name: "open-meteo", configured: true },
        },
      }),
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/Connected \(OK\)/i)).toBeInTheDocument();
    });

    expect(screen.getByText("stormhaul-backend")).toBeInTheDocument();
    expect(screen.getByText("5.2.20")).toBeInTheDocument();
    expect(screen.getByText("open-meteo")).toBeInTheDocument();
  });

  it("displays an error alert when the backend is unreachable", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(
      new Error("Network error"),
    );

    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeInTheDocument();
    });

    expect(screen.getByText(/Backend Unreachable/i)).toBeInTheDocument();
    expect(screen.getByText("Network error")).toBeInTheDocument();
  });
});
