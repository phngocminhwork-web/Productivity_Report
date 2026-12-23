import { useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DashboardClient } from "@/components/DashboardClient";
import { OverviewView } from "@/components/views/OverviewView";
import { DowntimeView } from "@/components/views/DowntimeView";
import { DailyHourlyView, HourlyTooltip } from "@/components/views/DailyHourlyView";
import {
  buildTravellingRows,
  buildTravellingRowsForAll,
  ReportView,
  sortTravellingRows,
} from "@/components/views/ReportView";
import { ApiStatusChip, Sidebar } from "@/components/layout/Sidebar";
import { FilterDeck } from "@/components/layout/FilterDeck";
import { MachineDeck } from "@/components/layout/MachineDeck";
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
  it("builds travelling time rows per date/shift/machine type with /27000 basis", () => {
    const data: ReportPayload = {
      ...sampleCutting,
      daily_hours: {
        "2026-11-02": [
          { hour: 7, cycles: 2, pieces: 10, pairs: 5, cut_h: 1.08, first: "07:15:00", last: "08:15:00", models: [] },
          { hour: 15, cycles: 1, pieces: 5, pairs: 2.5, cut_h: 0.54, first: "15:10:00", last: "15:40:00", models: [] },
          { hour: 0, cycles: 1, pieces: 3, pairs: 1.5, cut_h: 0.54, first: "00:05:00", last: "00:35:00", models: [] },
        ],
      },
    };
    // 1.08h = 3888s → 14.4%; 0.54h = 1944s → 7.2% (Ca 2 và Ca 3 tách riêng).
    expect(buildTravellingRows(data)).toEqual([
      { date: "2026-11-02", shift: "Ca 1", machineType: "EM", machineNo: "EM_06", travelling_pct: 14.4 },
      { date: "2026-11-02", shift: "Ca 2", machineType: "EM", machineNo: "EM_06", travelling_pct: 7.2 },
      { date: "2026-11-02", shift: "Ca 3", machineType: "EM", machineNo: "EM_06", travelling_pct: 7.2 },
    ]);

    render(
      <LangProvider>
        <ReportView data={data} />
      </LangProvider>,
    );
    expect(screen.getAllByText("14,4%").filter((el) => el.closest("td"))).toHaveLength(1);
    expect(screen.getAllByText("7,2%").filter((el) => el.closest("td"))).toHaveLength(2);
    expect(screen.getAllByText("02-11-2026")).toHaveLength(3);
    expect(screen.getAllByText("EM_06")).toHaveLength(3);
    expect(screen.getByRole("button", { name: /Xuất CSV/ })).toBeInTheDocument();
    expect(screen.getByText("9,6%")).toBeInTheDocument();

    // Lọc theo ca: chỉ còn Ca 1.
    fireEvent.change(screen.getByLabelText("Lọc theo ca"), { target: { value: "Ca 1" } });
    expect(screen.getAllByText("14,4%").filter((el) => el.closest("td"))).toHaveLength(1);
    expect(screen.queryByText("7,2%")).not.toBeInTheDocument();

    // Lọc khoảng ngày 7 ngày: dữ liệu chỉ có 1 ngày nên dòng Ca 1 vẫn còn.
    fireEvent.change(screen.getByLabelText("Lọc theo khoảng ngày"), { target: { value: "7" } });
    expect(screen.getAllByText("14,4%").filter((el) => el.closest("td"))).toHaveLength(1);
  });

  it("filters travelling rows by date range anchored at the latest date", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date(2026, 10, 10, 12, 0, 0));
    const hourRow = (hour: number, cut_h: number) => ({
      hour,
      cycles: 1,
      pieces: 5,
      pairs: 2.5,
      cut_h,
      first: "07:15:00",
      last: "08:15:00",
      models: [],
    });
    const data: ReportPayload = {
      ...sampleCutting,
      daily_hours: {
        "2026-11-01": [hourRow(7, 1.08)],
        "2026-11-10": [hourRow(7, 0.54)],
      },
    };
    render(
      <LangProvider>
        <ReportView data={data} />
      </LangProvider>,
    );
    expect(screen.getByText("01-11-2026")).toBeInTheDocument();
    expect(screen.getByText("10-11-2026")).toBeInTheDocument();

    // 3 ngày tính từ 10-11 → chỉ còn dòng 10-11.
    fireEvent.change(screen.getByLabelText("Lọc theo khoảng ngày"), { target: { value: "3" } });
    expect(screen.queryByText("01-11-2026")).not.toBeInTheDocument();
    expect(screen.getByText("10-11-2026")).toBeInTheDocument();

    // 1 tháng bao lại cả hai ngày.
    fireEvent.change(screen.getByLabelText("Lọc theo khoảng ngày"), { target: { value: "30" } });
    expect(screen.getByText("01-11-2026")).toBeInTheDocument();
    expect(screen.getByText("10-11-2026")).toBeInTheDocument();

    // Hôm nay (mốc hệ thống 10-11-2026): chỉ còn dòng ngày 10-11.
    fireEvent.change(screen.getByLabelText("Lọc theo khoảng ngày"), { target: { value: "today" } });
    expect(screen.queryByText("01-11-2026")).not.toBeInTheDocument();
    expect(screen.getByText("10-11-2026")).toBeInTheDocument();
    vi.useRealTimers();
  });

  it("builds travelling rows for all machines with each machine type/no", () => {
    const hourRow = { hour: 7, cycles: 1, pieces: 5, pairs: 2.5, cut_h: 0.54, first: "07:15:00", last: "08:15:00", models: [] };
    const em: ReportPayload = {
      ...sampleCutting,
      machine: { ...sampleCutting.machine, id: "EM_06" },
      daily_hours: { "2026-11-02": [hourRow] },
    };
    const atom: ReportPayload = {
      ...sampleCutting,
      machine: { id: "ATOM_01", name: "ATOM 01", process: "cutting" },
      daily_hours: { "2026-11-02": [hourRow], "2026-11-01": [hourRow] },
    };
    expect(buildTravellingRowsForAll([em, atom])).toEqual([
      { date: "2026-11-02", shift: "Ca 1", machineType: "Atom", machineNo: "ATOM_01", travelling_pct: 7.2 },
      { date: "2026-11-02", shift: "Ca 1", machineType: "EM", machineNo: "EM_06", travelling_pct: 7.2 },
      { date: "2026-11-01", shift: "Ca 1", machineType: "Atom", machineNo: "ATOM_01", travelling_pct: 7.2 },
    ]);

    render(
      <LangProvider>
        <ReportView allData={[em, atom]} />
      </LangProvider>,
    );
    expect(screen.getAllByText("EM_06")).toHaveLength(1);
    expect(screen.getAllByText("ATOM_01")).toHaveLength(2);
    expect(screen.getAllByText("Atom").filter((el) => el.closest("td"))).toHaveLength(2);

    // Lọc theo Machine Type = Atom: mất dòng EM_06, giữ nguyên 2 dòng ATOM_01.
    fireEvent.change(screen.getByLabelText("Lọc theo loại máy"), { target: { value: "Atom" } });
    expect(screen.queryByText("EM_06")).not.toBeInTheDocument();
    expect(screen.getAllByText("ATOM_01")).toHaveLength(2);
  });

  it("sorts travelling rows ascending (small to large) then descending via header button", () => {
    const data: ReportPayload = {
      ...sampleCutting,
      daily_hours: {
        "2026-11-02": [
          { hour: 7, cycles: 2, pieces: 10, pairs: 5, cut_h: 1.08, first: "07:15:00", last: "08:15:00", models: [] },
          { hour: 15, cycles: 1, pieces: 5, pairs: 2.5, cut_h: 0.54, first: "15:10:00", last: "15:40:00", models: [] },
        ],
      },
    };
    const built = buildTravellingRows(data);
    expect(sortTravellingRows(built, "asc").map((r) => r.travelling_pct)).toEqual([7.2, 14.4]);
    expect(sortTravellingRows(built, "desc").map((r) => r.travelling_pct)).toEqual([14.4, 7.2]);
    expect(sortTravellingRows(built, "").map((r) => r.travelling_pct)).toEqual([14.4, 7.2]);

    const { container } = render(
      <LangProvider>
        <ReportView data={data} />
      </LangProvider>,
    );
    const pctCells = () =>
      [...container.querySelectorAll("td")]
        .map((td) => td.textContent ?? "")
        .filter((text) => /%$/.test(text));
    expect(pctCells()).toEqual(["14,4%", "7,2%"]);
    fireEvent.click(screen.getByLabelText("Sắp xếp Travelling Time % từ nhỏ đến lớn"));
    expect(pctCells()).toEqual(["7,2%", "14,4%"]);
    fireEvent.click(screen.getByLabelText("Sắp xếp Travelling Time % từ nhỏ đến lớn"));
    expect(pctCells()).toEqual(["14,4%", "7,2%"]);
  });

  it("renders compact machine cards in pairs with range filters and hides pairs for marking machine", () => {
    const multiDayCutting: ReportPayload = {
      ...sampleCutting,
      daily: [
        {
          ...sampleCutting.daily[0],
          date: "2026-10-31",
          pieces: 200,
          pairs: 100,
          cut_h: 5,
          window_h: 24,
        },
        sampleCutting.daily[0],
      ],
    };
    const onSelectMachine = vi.fn();
    const { container, rerender } = render(<OverviewView data={multiDayCutting} onSelectMachine={onSelectMachine} />);
    const card = () => container.querySelector("[data-low-util]")!;
    expect(screen.getAllByText("EM 06").length).toBeGreaterThan(0);
    expect(screen.getByText("Sản lượng (đôi)")).toBeInTheDocument();
    expect(screen.getByText("310,0")).toBeInTheDocument();
    expect(screen.getByText("620 chi tiết")).toBeInTheDocument();

    fireEvent.click(card());
    expect(onSelectMachine).toHaveBeenCalledWith(
      "EM_06",
      { start: "2026-11-02", end: "2026-11-02" },
      "component",
    );
    expect(card()).toHaveAttribute("data-low-util", "false");

    fireEvent.change(screen.getByLabelText("Khoảng thời gian"), { target: { value: "3days" } });
    expect(screen.getByText("410,0")).toBeInTheDocument();
    expect(screen.getByText("820 chi tiết")).toBeInTheDocument();

    fireEvent.click(card());
    expect(onSelectMachine).toHaveBeenLastCalledWith(
      "EM_06",
      { start: "2026-10-31", end: "2026-11-02" },
      "component",
    );

    const lowUtilPayload: ReportPayload = {
      ...sampleCutting,
      daily: [{ ...sampleCutting.daily[0], cut_h: 2, window_h: 24, cut_util_pct: 8.3 }],
    };
    rerender(<OverviewView data={lowUtilPayload} />);
    expect(card()).toHaveAttribute("data-low-util", "true");

    const markingPayload: ReportPayload = {
      ...sampleCutting,
      machine: { id: "AM_03", name: "Auto Marking 03", process: "marking" },
    };
    rerender(<OverviewView data={markingPayload} />);
    expect(screen.queryByText("Sản lượng (đôi)")).not.toBeInTheDocument();
    expect(screen.getAllByText("Auto Marking 03").length).toBeGreaterThan(0);
  });

  it("defaults EM_06 overview card to vamp and switches to component data", () => {
    const vamp: ReportPayload = {
      ...sampleCutting,
      daily: [
        {
          ...sampleCutting.daily[0],
          pieces: 1000,
          pairs: 500,
          cut_h: 10,
          window_h: 24,
        },
      ],
    };
    const onSelectMachine = vi.fn();
    render(
      <OverviewView
        data={sampleCutting}
        onSelectMachine={onSelectMachine}
        allMachineReports={[
          {
            machine: { id: "EM_06", name: "EM 06", source: "", status: "live", group: "Cắt · EM", process: "cutting" },
            data: sampleCutting,
            vampData: vamp,
          },
        ]}
      />,
    );
    expect(document.querySelector('[data-overview-cut-source="EM_06"]')).not.toBeNull();
    expect(screen.getByText("500,0")).toBeInTheDocument();
    expect(screen.getByText("1.000 chi tiết")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Cắt chi tiết" }));
    expect(screen.getByText("310,0")).toBeInTheDocument();
    expect(onSelectMachine).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Cắt vamp" }));
    expect(screen.getByText("500,0")).toBeInTheDocument();
  });

  it("renders overview summary KPIs and chart cards across live machines", () => {
    const secondMachine: ReportPayload = {
      ...sampleCutting,
      machine: { id: "EM_07", name: "EM 07", source: "20261127_EM07", process: "cutting" },
      daily: [{ ...sampleCutting.daily[0], cut_h: 2, window_h: 24, cut_util_pct: 8.3 }],
    };
    const { rerender } = render(
      <OverviewView
        data={sampleCutting}
        allMachineReports={[
          {
            machine: { id: "EM_06", name: "EM 06", source: "", status: "live", group: "Cắt", process: "cutting" },
            data: sampleCutting,
          },
          {
            machine: { id: "EM_07", name: "EM 07", source: "", status: "live", group: "Cắt", process: "cutting" },
            data: secondMachine,
          },
        ]}
      />,
    );
    expect(screen.getByText("2/2")).toBeInTheDocument();
    expect(screen.getByText("1 máy < 30%")).toBeInTheDocument();
    expect(screen.getByText("12,5h")).toBeInTheDocument();
    expect(screen.getByText("Hiệu suất theo máy (%)")).toBeInTheDocument();
    expect(screen.getByText("Tổng giờ chạy theo máy")).toBeInTheDocument();

    const em02Payload: ReportPayload = {
      ...sampleCutting,
      machine: { id: "EM_02", name: "EM 02", process: "cutting" },
    };
    rerender(<OverviewView data={em02Payload} />);
    expect(screen.getByText("Sản lượng (đôi)")).toBeInTheDocument();
    expect(screen.queryByText("Chi tiết")).not.toBeInTheDocument();
    expect(screen.getByText("Giờ chạy")).toBeInTheDocument();
  });

  it("renders downtime table with changeover badge for selected day", () => {
    render(
      <DowntimeView
        data={sampleCutting}
        stopDay="2026-11-02"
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
    expect(screen.getByText("07:40 08-12")).toBeInTheDocument();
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
      "Dừng máy",
      "Sản phẩm",
      "Báo cáo",
    ]);

    fireEvent.click(screen.getByRole("button", { name: /VI\/EN/i }));
    expect(navButtons.map((btn) => btn.textContent)).toEqual([
      "Overview",
      "Production",
      "Downtime",
      "Models",
      "Report",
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
    expect(screen.getByText("07:40 08-12")).toBeInTheDocument();

    fireEvent.click(document.getElementById("sidebarHideBtn")!);
    expect(document.getElementById("sidebarHideBtn")).not.toBeInTheDocument();
    expect(document.getElementById("sidebarShowBtn")).toBeInTheDocument();
    expect(document.getElementById("apiChip")).toBeInTheDocument();
    expect(screen.getByText("07:40 08-12")).toBeInTheDocument();

    fireEvent.click(document.getElementById("sidebarShowBtn")!);
    expect(document.getElementById("sidebarHideBtn")).toBeInTheDocument();
    expect(document.getElementById("sidebarShowBtn")).not.toBeInTheDocument();
  });

  it("renders pulsing animation on live #apiChip and displays server host", () => {
    render(
      <Sidebar
        activeView="overview"
        onSelectView={() => {}}
        apiOk={true}
        syncedAt="2026-12-08T07:40:12"
        serverHost="192.168.43.90:8765"
      />,
    );
    const chip = document.getElementById("apiChip")!;
    expect(chip.querySelector(".animate-ping")).toBeInTheDocument();
    expect(document.getElementById("serverHost")).toHaveTextContent("192.168.43.90:8765");
  });

  it("renders FilterDeck always expanded with icon-only Export CSV and Print buttons", () => {
    render(
      <FilterDeck
        machines={[
          {
            id: "EM_06",
            name: "EM 06",
            source: "EM_06",
            status: "live",
            group: "Cắt",
            process: "cutting",
          },
        ]}
        machine="EM_06"
        start="2026-12-01"
        end="2026-12-08"
        windowKey="full"
        onMachineChange={() => {}}
        onStartChange={() => {}}
        onEndChange={() => {}}
        onWindowChange={() => {}}
        onApply={() => {}}
        onExportCsv={() => {}}
      />,
    );
    expect(screen.getByText("Bộ lọc")).toBeInTheDocument();
    expect(document.getElementById("filterToggleBtn")).not.toBeInTheDocument();
    expect(document.getElementById("machineSelect")).toBeInTheDocument();

    const exportBtn = document.getElementById("exportCsvBtn")!;
    const printBtn = document.getElementById("printBtn")!;
    expect(exportBtn).toHaveAttribute("aria-label", "Xuất CSV");
    expect(exportBtn.textContent?.trim()).toBe("");
    expect(printBtn).toHaveAttribute("aria-label", "In / PDF");
    expect(printBtn.textContent?.trim()).toBe("");
  });

  it("toggles dark mode on documentElement via #themeToggle", () => {
    localStorage.removeItem("em-productivity-theme");
    document.documentElement.classList.remove("dark");
    render(
      <Sidebar activeView="overview" onSelectView={() => {}} apiOk={true} />,
    );
    const themeBtn = document.getElementById("themeToggle")!;
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(themeBtn).toHaveTextContent("Sáng");

    fireEvent.click(themeBtn);
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(themeBtn).toHaveTextContent("Tối");
    expect(localStorage.getItem("em-productivity-theme")).toBe("dark");

    fireEvent.click(themeBtn);
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(themeBtn).toHaveTextContent("Sáng");
  });

  it("renders EM and ATOM on separate rows under Cắt in MachineDeck", () => {
    render(
      <MachineDeck
        machines={[
          {
            id: "EM_06",
            name: "EM 06",
            source: "EM_06",
            status: "live",
            group: "Cắt · EM",
            process: "cutting",
          },
          {
            id: "ATOM_01",
            name: "ATOM 01",
            source: "ATOM_01",
            status: "empty",
            group: "Cắt · ATOM",
            process: "cutting",
          },
        ]}
        activeMachine="EM_06"
        onSelectMachine={() => {}}
      />,
    );
    expect(screen.getByText("Cắt")).toBeInTheDocument();
    const emBtn = document.querySelector('[data-machine="EM_06"]')!;
    const atomBtn = document.querySelector('[data-machine="ATOM_01"]')!;
    expect(emBtn.parentElement).not.toBe(atomBtn.parentElement);
  });

  it("aggregates Hourly Breakdown across days and supports the #hourDay day filter", () => {
    const multiDay: ReportPayload = {
      ...sampleCutting,
      daily_hours: {
        "2026-11-01": [
          {
            hour: 8,
            cycles: 4,
            pieces: 100,
            pairs: 50,
            cut_h: 1.5,
            first: "08:05:00",
            last: "08:50:00",
            models: [{ model: "MODEL A", cycles: 4, pieces: 100 }],
          },
        ],
        "2026-11-02": [
          {
            hour: 8,
            cycles: 6,
            pieces: 150,
            pairs: 75,
            cut_h: 2.0,
            first: "08:01:00",
            last: "08:59:00",
            models: [{ model: "MODEL A", cycles: 6, pieces: 150 }],
          },
        ],
      },
    };
    render(<DailyHourlyView data={multiDay} workingShifts={[]} />);
    expect(document.getElementById("hourDay")).toBeInTheDocument();
    expect(screen.getByText("MODEL A (250)")).toBeInTheDocument();
    fireEvent.change(document.getElementById("hourDay")!, { target: { value: "2026-11-01" } });
    expect(screen.getByText("MODEL A (100)")).toBeInTheDocument();
    expect(screen.queryByText("MODEL A (250)")).not.toBeInTheDocument();
  });

  it("shows pairs below pieces in the hourly chart tooltip", () => {
    render(
      <HourlyTooltip
        active
        marking={false}
        hasPairs
        t={(vi) => vi}
        payload={[{ payload: { hourLabel: "08h", shiftName: "Ca 1", pieces: 250, pairs: 125 } }]}
      />,
    );
    expect(screen.getByText(/Chi tiết:/)).toBeInTheDocument();
    expect(screen.getByText(/Đôi:/)).toBeInTheDocument();
  });

  it("collapses daily shift subrows by default and aligns EM_02 subrow columns with headers", () => {
    const em02: ReportPayload = {
      ...sampleCutting,
      machine: { id: "EM_02", name: "EM 02", source: "EM_02", process: "cutting", pair_threshold: 0 },
      daily_shifts_3: {
        "2026-11-02": [
          {
            shift: "Ca 1 06:00-14:00",
            first: "07:15",
            last: "13:55",
            cycles: 50,
            pieces: 310,
            pairs: 0,
            cut_h: 5.2,
            cut_util_pct: 40.5,
            pairs_per_cut_h: 0,
          },
        ],
      },
    };
    render(<DailyHourlyView data={em02} workingShifts={[]} />);
    expect(screen.queryByText(/Ca 1 06:00-14:00/)).not.toBeInTheDocument();

    fireEvent.click(screen.getByLabelText("Ẩn/hiện ca ngày 2026-11-02"));
    const subCell = screen.getByText(/Ca 1 06:00-14:00/);
    const subRow = subCell.closest("tr")!;
    const table = subRow.closest("table")!;
    expect(subRow.querySelectorAll("td").length).toBe(table.querySelectorAll("thead th").length);
  });

  it("skips duplicate EM_06 query and lazy-loads bao_cao_ca.csv only after leaving overview", async () => {
    const requestedUrls: string[] = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      requestedUrls.push(url);
      if (url === "/api/machines") {
        return new Response(
          JSON.stringify({
            items: [
              { id: "EM_06", name: "EM 06", source: "20261127_EM06", status: "live", group: "Cắt · EM", process: "cutting" },
            ],
            connected: 1,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.startsWith("/api/report")) {
        return new Response(JSON.stringify(sampleCutting), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response("may,ngay,ca,thoi_gian_may_chay,thoi_gian_may_dung,san_luong_thuc_te\n", { status: 200 });
    });
    vi.stubGlobal("fetch", fetchMock);
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    try {
      render(
        <QueryClientProvider client={client}>
          <DashboardClient />
        </QueryClientProvider>,
      );

      await waitFor(() => {
        expect(requestedUrls.some((u) => u.startsWith("/api/report"))).toBe(true);
      });
      const reportUrls = requestedUrls.filter((u) => u.startsWith("/api/report"));
      // EM_06 is dual-cut: component (default) + vamp (Overview card toggle).
      expect(reportUrls).toHaveLength(2);
      expect(reportUrls.some((u) => u.includes("source=component"))).toBe(true);
      expect(reportUrls.some((u) => u.includes("source=vamp"))).toBe(true);
      expect(requestedUrls.some((u) => u.includes("window=admin"))).toBe(false);
      expect(requestedUrls).not.toContain("/bao_cao_ca.csv");

      const prodBtn = screen
        .getAllByRole("button")
        .find((b) => b.getAttribute("data-view") === "daily")!;
      fireEvent.click(prodBtn);

      await waitFor(() => {
        expect(requestedUrls).toContain("/bao_cao_ca.csv");
      });
    } finally {
      vi.unstubAllGlobals();
    }
  });
});
