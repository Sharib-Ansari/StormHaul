import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { HeatmapSlider } from "../components/HeatmapSlider.jsx";

describe("HeatmapSlider", () => {
  const heatmap = {
    start_time: "2026-12-14T12:00:00Z",
    hours: Array.from({ length: 49 }, (_, i) => i),
    points: [
      [-87.63, 41.88],
      [-87.91, 43.04],
    ],
    weights: [Array(49).fill(0.25), Array(49).fill(0.5)],
    out_of_horizon_hours: [47, 48],
  };

  it("displays relative hour, timestamp, out-of-horizon badge, and Play/Pause toggle", () => {
    const onChangeHour = vi.fn();
    const onTogglePlay = vi.fn();

    const { rerender } = render(
      <HeatmapSlider
        heatmap={heatmap}
        sliderHour={12}
        isPlaying={false}
        onChangeHour={onChangeHour}
        onTogglePlay={onTogglePlay}
      />,
    );

    expect(screen.getByText("+12h")).toBeInTheDocument();
    expect(screen.getByText(/2 corridor cells/i)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Forecast hour offset/i), {
      target: { value: "24" },
    });
    expect(onChangeHour).toHaveBeenCalledWith(24);

    fireEvent.click(screen.getByRole("button", { name: /Play forecast animation/i }));
    expect(onTogglePlay).toHaveBeenCalledTimes(1);

    rerender(
      <HeatmapSlider
        heatmap={heatmap}
        sliderHour={48}
        isPlaying={true}
        onChangeHour={onChangeHour}
        onTogglePlay={onTogglePlay}
      />,
    );
    expect(screen.getByText(/Partial \/ Out of Horizon/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Pause forecast animation/i })).toBeInTheDocument();
  });
});
