"use client";

import { useMemo, useState } from "react";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import type { ColumnDef } from "@tanstack/react-table";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
import { fmtPct, formatDate, workingShiftName } from "@/lib/formatters";
import { useLang } from "@/lib/i18n";
import type { ReportPayload } from "@/lib/schemas";

// 27000 giây = 7,5h/ca — mẫu số của Travelling Time %.
export const SHIFT_BASIS_SECONDS = 27000;

const MACHINE_TYPES: Record<string, string> = {
  EM: "EM",
  ATOM: "Atom",
  AM: "Auto Marking",
  LP: "Laser Punching",
};

interface TravellingRow {
  date: string;
  shift: string;
  machineType: string;
  machineNo: string;
  travelling_pct: number;
}

export function buildTravellingRows(data: ReportPayload): TravellingRow[] {
  const machineType = MACHINE_TYPES[data.machine.id.split("_")[0]?.toUpperCase() ?? ""] ?? data.machine.id;
  const machineNo = data.machine.id;
  const totals = new Map<string, number>();
  for (const [date, hours] of Object.entries(data.daily_hours || {})) {
    for (const row of hours) {
      const shift = workingShiftName(row.hour, data);
      const key = `${date}|${shift}`;
      totals.set(key, (totals.get(key) ?? 0) + row.cut_h * 3600);
    }
  }
  return [...totals.entries()]
    .map(([key, seconds]) => {
      const [date, shift] = key.split("|");
      return { date, shift, machineType, machineNo, travelling_pct: Math.round((seconds / SHIFT_BASIS_SECONDS) * 1000) / 10 };
    })
    .sort((a, b) => b.date.localeCompare(a.date) || a.shift.localeCompare(b.shift));
}

export type TravellingSortOrder = "" | "asc" | "desc";

export function sortTravellingRows(rows: TravellingRow[], order: TravellingSortOrder): TravellingRow[] {
  if (!order) return rows;
  const direction = order === "asc" ? 1 : -1;
  return [...rows].sort(
    (a, b) =>
      direction * (a.travelling_pct - b.travelling_pct) ||
      b.date.localeCompare(a.date) ||
      a.shift.localeCompare(b.shift),
  );
}

const FILTER_INPUT_CLASS =
  "rounded-md border border-[#cbd5e1] bg-white px-2.5 py-1.5 text-xs text-[#0f172a] dark:border-[#334155] dark:bg-[#1e293b] dark:text-[#f1f5f9]";

export function ReportView({ data }: { data: ReportPayload }) {
  const { t } = useLang();
  const allRows = useMemo(() => buildTravellingRows(data), [data]);
  const [shiftFilter, setShiftFilter] = useState("");
  const [minPct, setMinPct] = useState("");
  const [sortOrder, setSortOrder] = useState<TravellingSortOrder>("");
  const shifts = useMemo(() => [...new Set(allRows.map((r) => r.shift))].sort(), [allRows]);
  const minPctValue = Number(minPct);
  const rows = sortTravellingRows(
    allRows.filter(
      (r) =>
        (!shiftFilter || r.shift === shiftFilter) &&
        (minPct === "" || Number.isNaN(minPctValue) || r.travelling_pct >= minPctValue),
    ),
    sortOrder,
  );
  const SortIcon = sortOrder === "asc" ? ArrowUp : sortOrder === "desc" ? ArrowDown : ArrowUpDown;

  const columns = useMemo<ColumnDef<TravellingRow, unknown>[]>(
    () => [
      {
        accessorKey: "date",
        header: t("Date", "Date"),
        cell: ({ getValue }) => formatDate(getValue<string>()),
      },
      { accessorKey: "shift", header: t("Shift", "Shift") },
      { accessorKey: "machineType", header: t("Machine Type", "Machine Type") },
      { accessorKey: "machineNo", header: t("Machine No.", "Machine No.") },
      {
        accessorKey: "travelling_pct",
        header: () => (
          <button
            type="button"
            className="inline-flex items-center gap-1 font-semibold text-inherit hover:underline cursor-pointer"
            aria-label={t(
              "Sắp xếp Travelling Time % từ nhỏ đến lớn",
              "Sort Travelling Time % ascending",
            )}
            title={t("Nhỏ → lớn", "Ascending")}
            onClick={() => setSortOrder((prev) => (prev === "asc" ? "desc" : "asc"))}
          >
            {t("Travelling Time %", "Travelling Time %")}
            <SortIcon className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        ),
        meta: { align: "right" },
        cell: ({ getValue }) => fmtPct(getValue<number>()),
      },
    ],
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [t, sortOrder],
  );

  return (
    <Card id="reportPanel">
      <CardHeader>
        <CardTitle>{t("Báo cáo", "Report")}</CardTitle>
        <CardDescription>
          {t(
            "Travelling Time % = giây máy chạy thực tế trong ca / 27000 (7,5h/ca)",
            "Travelling Time % = actual run seconds in shift / 27000 (7.5h/shift)",
          )}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-xs font-medium text-[#475569] dark:text-[#94a3b8]">
            {t("Ca", "Shift")}
            <select
              aria-label={t("Lọc theo ca", "Filter by shift")}
              className={`mt-1 block ${FILTER_INPUT_CLASS}`}
              value={shiftFilter}
              onChange={(e) => setShiftFilter(e.target.value)}
            >
              <option value="">{t("Tất cả ca", "All shifts")}</option>
              {shifts.map((shift) => (
                <option key={shift} value={shift}>
                  {shift}
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs font-medium text-[#475569] dark:text-[#94a3b8]">
            {t("Travelling Time % ≥", "Travelling Time % ≥")}
            <input
              aria-label={t("Lọc Travelling Time % tối thiểu", "Filter minimum Travelling Time %")}
              className={`mt-1 block w-28 ${FILTER_INPUT_CLASS}`}
              type="number"
              min={0}
              placeholder="0"
              value={minPct}
              onChange={(e) => setMinPct(e.target.value)}
            />
          </label>
          <span className="pb-1.5 text-xs text-[#64748b] dark:text-[#94a3b8]">
            {t(`Hiển thị ${rows.length}/${allRows.length} dòng`, `Showing ${rows.length}/${allRows.length} rows`)}
          </span>
        </div>
        <DataTable
          columns={columns}
          data={rows}
          ariaLabel={t("Báo cáo travelling time", "Travelling time report")}
          emptyMessage={t("Chưa có dữ liệu.", "No data yet.")}
        />
      </CardContent>
    </Card>
  );
}
