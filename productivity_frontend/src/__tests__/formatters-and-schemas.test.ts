import { describe, expect, it } from "vitest";
import { parseWorkingShiftCsv } from "@/lib/api";
import { buildShiftCsvContent } from "@/lib/export";
import {
  defaultWindowForMachine,
  fmt,
  fmtPct,
  formatDate,
  formatDateTime,
  formatDuration,
  formatShortDate,
  formatSyncTime,
  isMarkingMachine,
  workingShiftName,
} from "@/lib/formatters";
import { ReportPayloadSchema, type ReportPayload } from "@/lib/schemas";

const basePayload: ReportPayload = {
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
    cycles: 10,
    pieces: 14,
    pairs: 7,
    cut_hours: 1.5,
    window_hours: 24,
    idle_hours: 22.5,
    cut_util_pct: 6.3,
    pieces_per_cut_hour: 9.3,
    pairs_per_cut_hour: 4.7,
    pairs_per_12h: 56,
    pieces_per_active_day: 14,
  },
  daily: [],
  daily_hours: {},
  models: [],
  shifts: [],
  shifts_3: [
    { shift: "Ca 1 06:00-14:00", active_days: 1, cycles: 5, pieces: 7, pairs: 3.5, cut_h: 0.8 },
  ],
  daily_shifts: {},
  daily_shifts_3: {},
  weekly: [],
  gaps_by_day: {},
  top_gaps: [],
};

describe("formatters & schemas", () => {
  it("formats numbers, percentages, and durations in Vietnamese", () => {
    expect(fmt(1234)).toBe("1.234");
    expect(fmt(null)).toBe("—");
    expect(fmtPct(25.34)).toBe("25,3%");
    expect(formatDuration(3900)).toBe("1h 5p");
    expect(formatDuration(240)).toBe("4p");
    expect(formatSyncTime("2026-12-08T07:40:12")).toBe("07:40 08-12");
    expect(formatSyncTime(null)).toBe("");
    expect(formatSyncTime("invalid")).toBe("");
    expect(formatDate("2026-12-08")).toBe("08-12-2026");
    expect(formatShortDate("2026-12-08")).toBe("08-12");
    expect(formatDateTime("2026-12-08 07:40:12")).toBe("08-12-2026 07:40:12");
    expect(formatDateTime("2026-12-08 07:40:12", true)).toBe("08-12 07:40");
  });

  it("distinguishes cutting and marking machines", () => {
    expect(isMarkingMachine(basePayload)).toBe(false);
    expect(
      isMarkingMachine({
        ...basePayload,
        machine: { id: "AM_03", process: "marking" },
      }),
    ).toBe(true);
  });

  it("maps hours to shifts accurately across windows", () => {
    expect(workingShiftName(6, basePayload)).toBe("Ca 1");
    expect(workingShiftName(14, basePayload)).toBe("Ca 2");
    expect(workingShiftName(23, basePayload)).toBe("Ca 3");
    const twoShift = { ...basePayload, period: { ...basePayload.period, window: "two_shifts" } };
    expect(workingShiftName(7, twoShift)).toBe("Ca ngày");
    expect(workingShiftName(20, twoShift)).toBe("Ca đêm");
  });

  it("parses and builds bao_cao_ca.csv preserving required columns", () => {
    const csv = "\uFEFFmay,ngay,ca,thoi_gian_may_chay,thoi_gian_may_dung,san_luong_thuc_te\nEM_06,2026-11-02,Ca 1,1.171,4.984,553\n";
    const rows = parseWorkingShiftCsv(csv);
    expect(rows).toHaveLength(1);
    expect(rows[0].san_luong_thuc_te).toBe("553");
    const rebuilt = buildShiftCsvContent(rows);
    expect(rebuilt).toContain("may,ngay,ca,thoi_gian_may_chay,thoi_gian_may_dung,san_luong_thuc_te");
    expect(rebuilt).toContain("EM_06,2026-11-02,Ca 1,1.171,4.984,553");
  });

  it("validates report payload via Zod", () => {
    expect(() => ReportPayloadSchema.parse(basePayload)).not.toThrow();
  });

  it("picks default time range per EM machine", () => {
    for (const id of ["EM_01", "EM_06", "EM_07", "EM_08", "EM_09", "EM_10"]) {
      expect(defaultWindowForMachine(id)).toBe("admin");
    }
    for (const id of ["EM_02", "EM_03", "EM_04", "EM_05", "ATOM_01", "AM_01"]) {
      expect(defaultWindowForMachine(id)).toBe("full");
    }
    expect(defaultWindowForMachine(undefined)).toBe("full");
  });
});
