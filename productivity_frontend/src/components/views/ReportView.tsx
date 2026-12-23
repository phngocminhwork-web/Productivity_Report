"use client";

import { useMemo, useState } from "react";
import { ArrowDown, ArrowUp, ArrowUpDown, Download } from "lucide-react";
import type { ColumnDef } from "@tanstack/react-table";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
import { fmt, fmtPct, formatDate, workingShiftName } from "@/lib/formatters";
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

export function buildTravellingRowsForAll(payloads: ReportPayload[]): TravellingRow[] {
  return payloads
    .flatMap((payload) => buildTravellingRows(payload))
    .sort(
      (a, b) =>
        b.date.localeCompare(a.date) ||
        a.machineNo.localeCompare(b.machineNo) ||
        a.shift.localeCompare(b.shift),
    );
}

// Khoảng ngày lọc theo ngày mới nhất có trong dữ liệu: 3 ngày / tuần / tháng / năm.
export const TRAVELLING_RANGE_DAYS: Record<string, number> = {
  "3": 3,
  "7": 7,
  "30": 30,
  "365": 365,
};

export function travellingToday(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

export function travellingCutoffDate(maxDate: string, rangeDays: number): string {
  const cutoff = new Date(`${maxDate}T00:00:00`);
  cutoff.setDate(cutoff.getDate() - (rangeDays - 1));
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${cutoff.getFullYear()}-${pad(cutoff.getMonth() + 1)}-${pad(cutoff.getDate())}`;
}

export type TravellingSortOrder = "" | "asc" | "desc";

export function sortTravellingRows(rows: TravellingRow[], order: TravellingSortOrder): TravellingRow[] {
  if (!order) return rows;
  const direction = order === "asc" ? 1 : -1;
  return [...rows].sort(
    (a, b) =>
      direction * (a.travelling_pct - b.travelling_pct) ||
      b.date.localeCompare(a.date) ||
      a.machineNo.localeCompare(b.machineNo) ||
      a.shift.localeCompare(b.shift),
  );
}

const TYPE_PILL_CLASSES: Record<string, string> = {
  EM: "bg-sky-100 text-sky-800 dark:bg-sky-500/15 dark:text-sky-300",
  Atom: "bg-violet-100 text-violet-800 dark:bg-violet-500/15 dark:text-violet-300",
  "Auto Marking": "bg-amber-100 text-amber-800 dark:bg-amber-500/15 dark:text-amber-300",
  "Laser Punching": "bg-emerald-100 text-emerald-800 dark:bg-emerald-500/15 dark:text-emerald-300",
};

function travellingBarClass(pct: number): string {
  if (pct >= 50) return "bg-emerald-500";
  if (pct >= 30) return "bg-sky-500";
  if (pct >= 15) return "bg-amber-500";
  return "bg-rose-400";
}

const FILTER_INPUT_CLASS =
  "rounded-md border border-[#cbd5e1] bg-white px-2.5 py-1.5 text-xs text-[#0f172a] dark:border-[#334155] dark:bg-[#1e293b] dark:text-[#f1f5f9]";

export function ReportView({ data, allData }: { data?: ReportPayload; allData?: ReportPayload[] }) {
  const { t } = useLang();
  const allRows = useMemo(() => {
    const payloads = allData && allData.length > 0 ? allData : data ? [data] : [];
    return buildTravellingRowsForAll(payloads);
  }, [allData, data]);
  const [shiftFilter, setShiftFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [rangeDays, setRangeDays] = useState("");
  const [sortOrder, setSortOrder] = useState<TravellingSortOrder>("");
  const shifts = useMemo(() => [...new Set(allRows.map((r) => r.shift))].sort(), [allRows]);
  const machineTypes = useMemo(() => {
    const present = new Set(allRows.map((r) => r.machineType));
    return Object.values(MACHINE_TYPES).filter((type) => present.has(type));
  }, [allRows]);
  const rangeDayCount = TRAVELLING_RANGE_DAYS[rangeDays];
  const isToday = rangeDays === "today";
  const cutoffDate = isToday
    ? travellingToday()
    : rangeDayCount && allRows.length > 0
      ? travellingCutoffDate(allRows[0].date, rangeDayCount)
      : "";
  const rows = sortTravellingRows(
    allRows.filter(
      (r) =>
        (!shiftFilter || r.shift === shiftFilter) &&
        (!typeFilter || r.machineType === typeFilter) &&
        (!cutoffDate || r.date >= cutoffDate) &&
        (!isToday || r.date === cutoffDate),
    ),
    sortOrder,
  );
  const SortIcon = sortOrder === "asc" ? ArrowUp : sortOrder === "desc" ? ArrowDown : ArrowUpDown;
  const summary = useMemo(() => {
    const machineCount = new Set(rows.map((r) => r.machineNo)).size;
    const avg = rows.length ? rows.reduce((sum, r) => sum + r.travelling_pct, 0) / rows.length : null;
    const maxRow = rows.reduce<TravellingRow | null>(
      (best, r) => (!best || r.travelling_pct > best.travelling_pct ? r : best),
      null,
    );
    return { machineCount, avg, maxRow };
  }, [rows]);

  const exportCsv = () => {
    const lines = [
      "Date,Shift,Machine Type,Machine No.,Travelling Time %",
      ...rows.map((r) => `${r.date},${r.shift},${r.machineType},${r.machineNo},${r.travelling_pct}`),
    ];
    const url = URL.createObjectURL(new Blob(["\uFEFF" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "bao_cao_travelling_time.csv";
    link.click();
    URL.revokeObjectURL(url);
  };

  const columns = useMemo<ColumnDef<TravellingRow, unknown>[]>(
    () => [
      {
        accessorKey: "date",
        header: t("Date", "Date"),
        cell: ({ getValue }) => <span className="font-mono whitespace-nowrap">{formatDate(getValue<string>())}</span>,
      },
      {
        accessorKey: "shift",
        header: t("Shift", "Shift"),
        cell: ({ getValue }) => (
          <span className="inline-flex rounded-full bg-[#eef2f7] px-2 py-0.5 text-[11px] font-semibold whitespace-nowrap text-[#334155] dark:bg-slate-700/60 dark:text-slate-200">
            {getValue<string>()}
          </span>
        ),
      },
      {
        accessorKey: "machineType",
        header: t("Machine Type", "Machine Type"),
        cell: ({ row }) => (
          <span
            className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-semibold whitespace-nowrap ${TYPE_PILL_CLASSES[row.original.machineType] ?? "bg-slate-100 text-slate-700"}`}
          >
            {row.original.machineType}
          </span>
        ),
      },
      {
        accessorKey: "machineNo",
        header: t("Machine No.", "Machine No."),
        cell: ({ getValue }) => <span className="font-mono font-semibold whitespace-nowrap">{getValue<string>()}</span>,
      },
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
        cell: ({ getValue }) => {
          const pct = getValue<number>();
          return (
            <span className="inline-flex items-center justify-end gap-2">
              <span
                className="report-bar hidden h-1.5 w-24 overflow-hidden rounded-full bg-[#e2e8f0] sm:inline-block dark:bg-slate-700"
                aria-hidden="true"
              >
                <i className={travellingBarClass(pct)} style={{ width: `${Math.min(Math.max(pct, 0), 100)}%` }} />
              </span>
              <span className="min-w-14 text-right font-semibold">{fmtPct(pct)}</span>
            </span>
          );
        },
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
            "Tất cả máy đang kết nối · Travelling Time % = giây máy chạy thực tế trong ca / 27000 (7,5h/ca)",
            "All connected machines · Travelling Time % = actual run seconds in shift / 27000 (7.5h/shift)",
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
            {t("Machine Type", "Machine Type")}
            <select
              aria-label={t("Lọc theo loại máy", "Filter by machine type")}
              className={`mt-1 block ${FILTER_INPUT_CLASS}`}
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
            >
              <option value="">{t("Tất cả", "All")}</option>
              {machineTypes.map((type) => (
                <option key={type} value={type}>
                  {type}
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs font-medium text-[#475569] dark:text-[#94a3b8]">
            {t("Khoảng ngày", "Date range")}
            <select
              aria-label={t("Lọc theo khoảng ngày", "Filter by date range")}
              className={`mt-1 block ${FILTER_INPUT_CLASS}`}
              value={rangeDays}
              onChange={(e) => setRangeDays(e.target.value)}
            >
              <option value="">{t("Tất cả", "All")}</option>
              <option value="today">{t("Hôm nay", "Today")}</option>
              <option value="3">{t("3 ngày", "3 days")}</option>
              <option value="7">{t("1 tuần", "1 week")}</option>
              <option value="30">{t("1 tháng", "1 month")}</option>
              <option value="365">{t("1 năm", "1 year")}</option>
            </select>
          </label>
          <span className="pb-1.5 text-xs text-[#64748b] dark:text-[#94a3b8]">
            {t(`Hiển thị ${rows.length}/${allRows.length} dòng`, `Showing ${rows.length}/${allRows.length} rows`)}
          </span>
          <button
            type="button"
            onClick={exportCsv}
            disabled={rows.length === 0}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#2563eb] px-3 py-1.5 text-xs font-semibold text-white shadow-xs transition hover:bg-[#1d4ed8] disabled:cursor-not-allowed disabled:opacity-50 cursor-pointer"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            {t("Xuất CSV", "Export CSV")}
          </button>
        </div>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {[
            {
              label: t("Máy hiển thị", "Machines shown"),
              value: fmt(summary.machineCount),
              note: t("máy đang kết nối", "connected machines"),
            },
            {
              label: t("Dòng dữ liệu", "Data rows"),
              value: fmt(rows.length),
              note: t(`trên tổng ${fmt(allRows.length)}`, `of ${fmt(allRows.length)} total`),
            },
            {
              label: t("Travelling TB", "Avg Travelling"),
              value: fmtPct(summary.avg),
              note: t("trung bình các dòng đang lọc", "average of filtered rows"),
            },
            {
              label: t("Travelling cao nhất", "Highest Travelling"),
              value: fmtPct(summary.maxRow?.travelling_pct),
              note: summary.maxRow
                ? `${summary.maxRow.machineNo} · ${formatDate(summary.maxRow.date)} · ${summary.maxRow.shift}`
                : t("chưa có dữ liệu", "no data"),
            },
          ].map((stat) => (
            <div
              key={stat.label}
              className="rounded-lg border border-[#e2e8f0] bg-[#f8fafc] px-3 py-2.5 dark:border-slate-700 dark:bg-slate-800/60"
            >
              <div className="text-[11px] font-semibold tracking-wide text-[#64748b] uppercase dark:text-[#94a3b8]">
                {stat.label}
              </div>
              <div className="mt-0.5 text-lg font-bold text-[#0f172a] tabular-nums dark:text-[#f1f5f9]">{stat.value}</div>
              <div className="truncate text-[11px] text-[#64748b] dark:text-[#94a3b8]" title={stat.note}>
                {stat.note}
              </div>
            </div>
          ))}
        </div>
        <div className="report-table">
          <DataTable
            columns={columns}
            data={rows}
            ariaLabel={t("Báo cáo travelling time", "Travelling time report")}
            emptyMessage={t("Chưa có dữ liệu.", "No data yet.")}
          />
        </div>
      </CardContent>
    </Card>
  );
}
