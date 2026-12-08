import { useState } from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { OverviewView } from "@/components/views/OverviewView";
import { DowntimeView } from "@/components/views/DowntimeView";
import { ApiStatusChip, Sidebar } from "@/components/layout/Sidebar";
import { LangProvider } from "@/lib/i18n";

afterEach(cleanup);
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
    expect(screen.getAllByText("Đôi").length).toBeGreaterThan(0);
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

  it("shows last updated time and offline status in API chip", () => {
    const { rerender } = render(
      <Sidebar
        activeView="overview"
        onSelectView={() => {}}
        apiOk={true}
        syncedAt="2026-12-08T07:40:12"
      />,
    );
    expect(screen.getByText("Live · 07:40 08-12")).toBeInTheDocument();
    expect(document.getElementById("apiChip")).toHaveAttribute(
      "title",
      "API live · Cập nhật lần cuối: 2026-12-08T07:40:12",
    );

    rerender(
      <Sidebar
        activeView="overview"
        onSelectView={() => {}}
        apiOk={true}
        syncedAt="2026-12-08T07:40:12"
        factoryOffline={true}
      />,
    );
    expect(screen.getByText("Offline · 07:40 08-12")).toBeInTheDocument();
    expect(document.getElementById("apiChip")).toHaveAttribute(
      "title",
      "Server offline (dự phòng) · Cập nhật lần cuối: 2026-12-08T07:40:12",
    );

    rerender(
      <Sidebar
        activeView="overview"
        onSelectView={() => {}}
        apiOk={false}
      />,
    );
    expect(screen.getByText("Lỗi")).toBeInTheDocument();
    expect(document.getElementById("apiChip")).toHaveAttribute("title", "API lỗi");

    rerender(
      <Sidebar
        activeView="overview"
        onSelectView={() => {}}
        apiOk={null}
      />,
    );
    expect(screen.getByText("Chờ…")).toBeInTheDocument();
  });

  it("renders nav tabs in requested order and toggles VI/EN", () => {
    render(
      <LangProvider>
        <Sidebar activeView="overview" onSelectView={() => {}} apiOk={true} />
      </LangProvider>,
    );
    const navButtons = screen
      .getAllByRole("button")
      .filter((btn) => btn.hasAttribute("data-view"));
    expect(navButtons.map((btn) => btn.textContent)).toEqual([
      "Tổng quan",
      "Sản lượng",
      "Xu hướng",
      "Dừng máy",
      "Sản phẩm",
    ]);

    fireEvent.click(screen.getByRole("button", { name: /VI\/EN/i }));
    expect(navButtons.map((btn) => btn.textContent)).toEqual([
      "Overview",
      "Production",
      "Trends",
      "Downtime",
      "Models",
    ]);
  });

  it("toggles desktop sidebar visibility and keeps #apiChip visible when hidden", () => {
    function Harness() {
      const [hidden, setHidden] = useState(false);
      return (
        <div>
          <Sidebar
            activeView="overview"
            onSelectView={() => {}}
            apiOk={true}
            syncedAt="2026-12-08T07:40:12"
            desktopHidden={hidden}
            onToggleDesktop={() => setHidden((prev) => !prev)}
          />
          {hidden ? (
            <div>
              <button id="sidebarShowBtn" type="button" onClick={() => setHidden(false)}>
                Hiện menu
              </button>
              <ApiStatusChip apiOk={true} syncedAt="2026-12-08T07:40:12" />
            </div>
          ) : null}
        </div>
      );
    }

    render(<Harness />);
    expect(document.getElementById("sidebarHideBtn")).toBeInTheDocument();
    expect(document.getElementById("sidebarShowBtn")).not.toBeInTheDocument();
    expect(screen.getByText("Live · 07:40 08-12")).toBeInTheDocument();

    fireEvent.click(document.getElementById("sidebarHideBtn")!);
    expect(document.getElementById("sidebarHideBtn")).not.toBeInTheDocument();
    expect(document.getElementById("sidebarShowBtn")).toBeInTheDocument();
    expect(document.getElementById("apiChip")).toBeInTheDocument();
    expect(screen.getByText("Live · 07:40 08-12")).toBeInTheDocument();

    fireEvent.click(document.getElementById("sidebarShowBtn")!);
    expect(document.getElementById("sidebarHideBtn")).toBeInTheDocument();
    expect(document.getElementById("sidebarShowBtn")).not.toBeInTheDocument();
  });
});
