import type { ReportPayload, WindowKey } from "./schemas";

export type ViewKey = "overview" | "trend" | "model" | "daily" | "stop";

export const VIEW_ITEMS: Array<{ key: ViewKey; label: string }> = [
  { key: "overview", label: "Tổng quan" },
  { key: "trend", label: "Xu hướng" },
  { key: "model", label: "Sản phẩm" },
  { key: "daily", label: "Ngày & giờ" },
  { key: "stop", label: "Dừng máy" },
];

export const WINDOW_META: Record<WindowKey, { label: string; range: string }> = {
  full: { label: "3 ca", range: "07:10→07:10" },
  two_shifts: { label: "2 ca", range: "07:10–19:10 · 19:10–07:10" },
  admin: { label: "Hành chính", range: "07:10–16:10" },
};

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

export function formatDuration(seconds: number | null | undefined): string {
  const total = Math.max(0, Math.round(Number(seconds) || 0));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  return hours ? `${hours}h ${minutes}p` : `${minutes}p`;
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

export function usesThreeShifts(payload?: ReportPayload | null): boolean {
  return (payload?.period?.window || "full") === "full" && (payload?.shifts_3?.length ?? 0) > 0;
}

export function usesTwoShifts(payload?: ReportPayload | null): boolean {
  return (payload?.period?.window || "full") === "two_shifts";
}

export function shiftRangeNote(payload?: ReportPayload | null): string {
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
