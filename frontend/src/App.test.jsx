import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import RouteCard from "./components/RouteCard";
import { formatDuration, getRiskMeta } from "./utils/riskColors";

describe("riskColors", () => {
  it("maps risk levels 0..4 to expected labels and colors", () => {
    expect(getRiskMeta(0).label).toBe("Low");
    expect(getRiskMeta(0).color).toBe("#22c55e");
    expect(getRiskMeta(3).label).toBe("Severe");
    expect(getRiskMeta(4).label).toBe("No Travel");
    expect(getRiskMeta(4).color).toBe("#450a0a");
  });

  it("formats duration in hours and minutes", () => {
    expect(formatDuration(45)).toBe("45m");
    expect(formatDuration(135)).toBe("2h 15m");
  });
});

describe("RouteCard", () => {
  it("renders route stats and Recommended badge", () => {
    const route = {
      id: "1",
      distance_miles: 810.5,
      duration_minutes: 720,
      arrival_time: "2026-12-19T00:00:00Z",
      summary: {
        low_miles: 700,
        moderate_miles: 100,
        high_miles: 10,
        severe_miles: 0,
        no_travel_miles: 0,
        avg_risk: 0.15,
        has_no_travel: false,
      },
    };
    render(
      <RouteCard
        route={route}
        index={0}
        isRecommended={true}
        isSelected={true}
        onSelect={vi.fn()}
      />
    );
    expect(screen.getByText("Route 1")).toBeInTheDocument();
    expect(screen.getByText("Recommended")).toBeInTheDocument();
    expect(screen.getByText("811 mi")).toBeInTheDocument();
    expect(screen.getByText("12h 0m")).toBeInTheDocument();
  });
});
