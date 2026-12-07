import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { OverviewView } from "@/components/views/OverviewView";
import { DowntimeView } from "@/components/views/DowntimeView";
import type { ReportPayload } from "@/lib/schemas";

const sampleCutting: ReportPayload = {
  machine: { id: "EM_06", name: "EM 06", source: "20261127_EM06", process: "cutting" },
  period: {
    start: null,
    end: null,
    window: "full",
    first_day: "2026-11-02",
    last_day: "2026-11-02",
    calendar_days: 1,
    active_days: 1,
    missing_days: [],
  },
  kpis: {
    cycles: 100,
    pieces: 620,
    pairs: 310,
    cut_hours: 10.5,
    window_hours: 24,
    idle_hours: 13.5,
    cut_util_pct: 43.8,
    pieces_per_cut_hour: 59,
    pairs_per_cut_hour: 29.5,
    pairs_per_12h: 354,
    pieces_per_active_day: 620,
  },
  daily: [
    {
      date: "2026-11-02",
      weekday: "T2",
      first: "07:15",
      last: "22:00",
      cycles: 100,
      pieces: 620,
      pairs: 310,
      cut_h: 10.5,
      window_h: 24,
      cut_util_pct: 43.8,
    },
  ],
  daily_hours: {
    "2026-11-02": [],
  },
  models: [],
  shifts: [],
  shifts_3: [
    { shift: "Ca 1 06:00-14:00", active_days: 1, cycles: 50, pieces: 310, pairs: 155, cut_h: 5.2 },
  ],
  daily_shifts: {},
  daily_shifts_3: {},
  weekly: [],
  gaps_by_day: {
    "2026-11-02": [
      {
        start_at: "2026-11-02 10:00:00",
        end_at: "2026-11-02 10:15:00",
        seconds: 900,
        minutes: 15,
        prev_model: "MODEL A",
        next_model: "MODEL B",
        changeover: true,
      },
    ],
  },
  top_gaps: [],
};

describe("Dashboard views", () => {
  it("renders pairs KPI for cutting machine and hides it for marking machine", () => {
    const { rerender } = render(<OverviewView data={sampleCutting} />);
    expect(screen.getByText("Đôi")).toBeInTheDocument();
    expect(screen.getByText("Ngưỡng đôi > 650")).toBeInTheDocument();

    const markingPayload: ReportPayload = {
      ...sampleCutting,
      machine: { id: "AM_03", name: "Auto Marking 03", process: "marking" },
    };
    rerender(<OverviewView data={markingPayload} />);
    expect(screen.queryByText("Ngưỡng đôi > 650")).not.toBeInTheDocument();
    expect(screen.getByText("Hiệu suất phun")).toBeInTheDocument();
  });

  it("renders downtime table with changeover badge for selected day", () => {
    render(
      <DowntimeView
        data={sampleCutting}
        hourDay="2026-11-02"
        gapScope="day"
        onSelectDay={() => {}}
        onSelectRange={() => {}}
      />,
    );
    expect(screen.getByText("MODEL A")).toBeInTheDocument();
    expect(screen.getByText("Đổi mã")).toBeInTheDocument();
    expect(screen.getByText("15p")).toBeInTheDocument();
  });
});
