import type { ReportPayload, WindowKey } from "./schemas";
import type { Lang } from "./i18n";

export type ViewKey = "overview" | "daily" | "stop" | "model";

export const VIEW_ITEMS: Array<{ key: ViewKey; label: string; labelEn: string }> = [
  { key: "overview", label: "Tổng quan", labelEn: "Overview" },
  { key: "daily", label: "Sản lượng", labelEn: "Production" },
  { key: "stop", label: "Dừng máy", labelEn: "Downtime" },
  { key: "model", label: "Sản phẩm", labelEn: "Models" },
];

export const WINDOW_META: Record<WindowKey, { label: string; labelEn: string; range: string }> = {
  full: { label: "3 ca", labelEn: "3 Shifts", range: "07:10→07:10" },
  two_shifts: { label: "2 ca", labelEn: "2 Shifts", range: "07:10–19:10 · 19:10–07:10" },
  admin: { label: "Hành chính", labelEn: "Day Shift", range: "07:10–16:10" },
};

const ADMIN_DEFAULT_MACHINES = new Set([
  "EM_01",
  "EM_06",
  "EM_07",
  "EM_08",
  "EM_09",
  "EM_10",
]);

export function defaultWindowForMachine(machineId?: string | null): WindowKey {
  return machineId && ADMIN_DEFAULT_MACHINES.has(machineId) ? "admin" : "full";
}

export function fmt(value: number | string | null | undefined, digits = 0): string {
  if (value === null || value === undefined || value === "") return "—";
  const num = Number(value);
  if (Number.isNaN(num)) return "—";
  return num.toLocaleString("vi-VN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function fmtPct(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return `${fmt(value, 1)}%`;
}

export function formatDuration(seconds: number | null | undefined, lang: Lang = "vi"): string {
  const total = Math.max(0, Math.round(Number(seconds) || 0));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const mUnit = lang === "en" ? "m" : "p";
  return hours ? `${hours}h ${minutes}${mUnit}` : `${minutes}${mUnit}`;
}

export function formatDate(value?: string | null): string {
  if (!value) return "—";
  const match = String(value).match(/^(\d{4})-(\d{2})-(\d{2})/);
  return match ? `${match[3]}-${match[2]}-${match[1]}` : String(value);
}

export function formatShortDate(value?: string | null): string {
  if (!value) return "—";
  const match = String(value).match(/^\d{4}-(\d{2})-(\d{2})/);
  return match ? `${match[2]}-${match[1]}` : String(value);
}

export function formatDateTime(value?: string | null, short = false): string {
  if (!value) return "—";
  const match = String(value).match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}:\d{2})(:\d{2})?/);
  if (!match) return String(value);
  if (short) return `${match[3]}-${match[2]} ${match[4]}`;
  return `${match[3]}-${match[2]}-${match[1]} ${match[4]}${match[5] || ""}`;
}

export function formatSyncTime(syncedAt?: string | null): string {
  if (!syncedAt) return "";
  const date = new Date(syncedAt);
  if (Number.isNaN(date.getTime())) return "";
  const hh = String(date.getHours()).padStart(2, "0");
  const mm = String(date.getMinutes()).padStart(2, "0");
  const dd = String(date.getDate()).padStart(2, "0");
  const mo = String(date.getMonth() + 1).padStart(2, "0");
  return `${hh}:${mm} ${dd}-${mo}`;
}

export function isMarkingMachine(payload?: ReportPayload | null): boolean {
  const machine = payload?.machine;
  if (!machine) return false;
  return (
    machine.process === "marking" ||
    machine.cut_type === "marking" ||
    machine.id === "AM_03"
  );
}

export function showsPairs(payload?: ReportPayload | null): boolean {
  return !isMarkingMachine(payload);
}

export function chartActiveBarProps(color: string) {
  return {
    fill: color,
    fillOpacity: 0.92,
    stroke: color,
    strokeWidth: 1.5,
    style: { filter: `drop-shadow(0 0 5px ${color}66)` },
  };
}

export function usesThreeShifts(payload?: ReportPayload | null): boolean {
  return (payload?.period?.window || "full") === "full" && (payload?.shifts_3?.length ?? 0) > 0;
}

export function usesTwoShifts(payload?: ReportPayload | null): boolean {
  return (payload?.period?.window || "full") === "two_shifts";
}

export function shiftRangeNote(payload?: ReportPayload | null, lang: Lang = "vi"): string {
  if (lang === "en") {
    if (usesThreeShifts(payload)) return "Shift 1 06:00–14:00 · Shift 2 14:00–22:00 · Shift 3 22:00–06:00";
    if (usesTwoShifts(payload)) return "Day 07:10–19:10 · Night 19:10–07:10";
    return "Shift 1 07:00–14:00 · Shift 2 14:00–22:00 · Shift 3 22:00–07:00";
  }
  if (usesThreeShifts(payload)) return "Ca 1 06:00–14:00 · Ca 2 14:00–22:00 · Ca 3 22:00–06:00";
  if (usesTwoShifts(payload)) return "Ngày 07:10–19:10 · Đêm 19:10–07:10";
  return "Ca 1 07:00–14:00 · Ca 2 14:00–22:00 · Ca 3 22:00–07:00";
}

export function workingShiftName(hour: number, payload?: ReportPayload | null): string {
  if (usesTwoShifts(payload)) return hour >= 7 && hour < 19 ? "Ca ngày" : "Ca đêm";
  const startHour = usesThreeShifts(payload) ? 6 : 7;
  if (hour >= startHour && hour < 14) return "Ca 1";
  if (hour >= 14 && hour < 22) return "Ca 2";
  return "Ca 3";
}
