"use client";

import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { fmt, fmtPct, formatDate, isMarkingMachine } from "@/lib/formatters";
import { useLang } from "@/lib/i18n";
import type { MachineItem, ReportPayload } from "@/lib/schemas";
import { cn } from "@/lib/utils";

export type OverviewRangeKey = "day" | "3days" | "week" | "month";

const LOW_UTIL_THRESHOLD = 30;

const OVERVIEW_RANGES: Array<{
  key: OverviewRangeKey;
  days: number;
  label: string;
  labelEn: string;
}> = [
  { key: "day", days: 1, label: "Ngày", labelEn: "Day" },
  { key: "3days", days: 3, label: "3 ngày", labelEn: "3 Days" },
  { key: "week", days: 7, label: "Tuần", labelEn: "Week" },
  { key: "month", days: 30, label: "Tháng", labelEn: "Month" },
];

function shiftIsoDate(isoDate: string, deltaDays: number): string {
  const match = isoDate.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (!match) return isoDate;
  const dt = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3]) + deltaDays));
  return dt.toISOString().slice(0, 10);
}

function summarizeRange(data: ReportPayload, startDate: string, endDate: string) {
  let pieces = 0;
  let pairs = 0;
  let cutHours = 0;
  let windowHours = 0;

  for (const row of data.daily || []) {
    if (row.date >= startDate && row.date <= endDate) {
      pieces += row.pieces;
      pairs += row.pairs;
      cutHours += row.cut_h;
      windowHours += row.window_h;
    }
  }

  let stopCount = 0;
  for (const [day, gaps] of Object.entries(data.gaps_by_day || {})) {
    if (day >= startDate && day <= endDate) {
      stopCount += gaps.length;
    }
  }

  const utilPct = windowHours > 0 ? (cutHours / windowHours) * 100 : 0;
  return { pieces, pairs, cutHours, utilPct, stopCount };
}

export interface MachineReportEntry {
  machine: MachineItem;
  data?: ReportPayload;
  isLoading?: boolean;
}

interface OverviewViewProps {
  data: ReportPayload;
  activeMachine?: string;
  allMachineReports?: MachineReportEntry[];
  onSelectMachine?: (id: string, range?: { start: string; end: string }) => void;
}

function fallbackEntries(data: ReportPayload): MachineReportEntry[] {
  const id = data.machine.id || "EM_06";
  return [
    {
      machine: {
        id,
        name: data.machine.name || id,
        source: data.machine.source || "",
        status: "live",
        group: isMarkingMachine(data) ? "Auto Marking" : "Cắt",
        process: isMarkingMachine(data) ? "marking" : "cutting",
      },
      data,
      isLoading: false,
    },
  ];
}

export function OverviewView({
  data,
  activeMachine,
  allMachineReports,
  onSelectMachine,
}: OverviewViewProps) {
  const { lang, t } = useLang();
  const [rangeKey, setRangeKey] = useState<OverviewRangeKey>("day");

  const entries =
    allMachineReports && allMachineReports.length > 0
      ? allMachineReports
      : fallbackEntries(data);

  const liveEntries = entries.filter((e) => e.machine.status === "live");
  const lastDays = liveEntries
    .map((e) => e.data?.period?.last_day)
    .filter((d): d is string => Boolean(d));
  const anchorDay =
    lastDays.length > 0
      ? lastDays.reduce((max, d) => (d > max ? d : max), lastDays[0])
      : data.period?.last_day || new Date().toISOString().slice(0, 10);

  const selectedRange = OVERVIEW_RANGES.find((r) => r.key === rangeKey) ?? OVERVIEW_RANGES[0];
  const endDate = anchorDay;
  const startDate = shiftIsoDate(endDate, -(selectedRange.days - 1));

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#e2e8f0]/90 bg-white px-3.5 py-2.5 shadow-xs dark:border-[#1f2937] dark:bg-[#0d1320]">
        <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label={t("Khoảng thời gian", "Time range")}>
          {OVERVIEW_RANGES.map((opt) => {
            const active = opt.key === rangeKey;
            return (
              <button
                key={opt.key}
                type="button"
                data-overview-range={opt.key}
                onClick={() => setRangeKey(opt.key)}
                className={cn(
                  "rounded-lg px-3 py-1 text-xs font-semibold transition-colors cursor-pointer",
                  active
                    ? "bg-[#2563eb] text-white shadow-xs"
                    : "bg-[#f8fafc] text-[#475569] hover:bg-[#eff6ff] hover:text-[#1d4ed8] dark:bg-[#1e293b] dark:text-[#cbd5e1] dark:hover:bg-blue-500/15 dark:hover:text-blue-300",
                )}
              >
                {lang === "en" ? opt.labelEn : opt.label}
              </button>
            );
          })}
        </div>
        <span className="font-mono text-xs text-[#64748b] tabular-nums dark:text-[#94a3b8]">
          {selectedRange.days === 1
            ? formatDate(endDate)
            : `${formatDate(startDate)} → ${formatDate(endDate)}`}
        </span>
      </div>

      <p className="px-1 text-[11px] text-[#64748b] dark:text-[#94a3b8]">
        {t(
          `Chú thích: % góc phải là hiệu suất chạy máy (Giờ chạy / Thời gian mở máy; < ${LOW_UTIL_THRESHOLD}% sẽ cảnh báo) · % cạnh mã hàng là tỷ trọng sản lượng.`,
          `Note: Top-right % is machine utilization (Run / Machine-on hours; < ${LOW_UTIL_THRESHOLD}% triggers warning) · Model % is output share.`,
        )}
      </p>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
        {liveEntries.map(({ machine, data: mData, isLoading }) => {
          const selected = machine.id === activeMachine;
          const marking = machine.process === "marking" || isMarkingMachine(mData);
          const summary = mData ? summarizeRange(mData, startDate, endDate) : null;
          const util = Math.min(Math.max(summary?.utilPct || 0, 0), 100);
          const lowUtil = Boolean(summary && !isLoading && summary.utilPct < LOW_UTIL_THRESHOLD);
          const topModel = mData?.models?.[0];

          return (
            <Card
              key={machine.id}
              data-low-util={lowUtil ? "true" : "false"}
              onClick={() => onSelectMachine?.(machine.id, { start: startDate, end: endDate })}
              className={cn(
                "transition-all",
                onSelectMachine && "cursor-pointer hover:border-[#3b82f6]",
                lowUtil &&
                  "border-amber-300 bg-amber-50/40 shadow-[0_0_0_1px_rgba(245,158,11,0.18)] dark:border-amber-500/45 dark:bg-amber-500/5",
                selected && "ring-2 ring-[#2563eb]/40 border-[#2563eb] dark:border-[#3b82f6]",
              )}
            >
              <CardContent className="space-y-2.5 p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="relative flex h-2 w-2 shrink-0 items-center justify-center" aria-hidden="true">
                      {lowUtil ? (
                        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-amber-400 opacity-75 motion-reduce:animate-none" />
                      ) : null}
                      <span
                        className={cn(
                          "relative inline-flex h-2 w-2 rounded-full",
                          lowUtil ? "bg-amber-500" : "bg-emerald-500",
                        )}
                      />
                    </span>
                    <span className="truncate text-sm font-bold text-[#0f172a] dark:text-[#f1f5f9]">
                      {machine.name}
                    </span>
                    <Badge variant="secondary" className="text-[10px]">
                      {machine.group}
                    </Badge>
                  </div>
                  <span
                    title={t(
                      lowUtil
                        ? `Cảnh báo: hiệu suất dưới ${LOW_UTIL_THRESHOLD}% (Giờ chạy / Tổng thời gian mở máy)`
                        : "Hiệu suất chạy máy = Giờ chạy / Tổng thời gian mở máy",
                      lowUtil
                        ? `Warning: utilization below ${LOW_UTIL_THRESHOLD}% (Run / Machine-on hours)`
                        : "Utilization = Run hours / Machine-on hours",
                    )}
                    className={cn(
                      "font-mono text-xs font-semibold tabular-nums",
                      lowUtil
                        ? "animate-pulse text-amber-700 dark:text-amber-400 motion-reduce:animate-none"
                        : "text-[#1e40af] dark:text-[#60a5fa]",
                    )}
                  >
                    {summary ? fmtPct(summary.utilPct) : "—"}
                  </span>
                </div>

                {isLoading && !mData ? (
                  <div className="space-y-2 py-1">
                    <Skeleton className="h-2 w-full" />
                    <Skeleton className="h-8 w-full" />
                  </div>
                ) : (
                  <>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#e2e8f0] dark:bg-[#1e293b]">
                      <div
                        className={cn(
                          "h-full rounded-full transition-all",
                          lowUtil ? "bg-amber-500" : "bg-[#2563eb]",
                        )}
                        style={{ width: `${util.toFixed(1)}%` }}
                      />
                    </div>

                    <div className="grid grid-cols-3 gap-2 pt-0.5 text-xs">
                      <div>
                        <p className="text-[11px] text-[#64748b] dark:text-[#94a3b8]">
                          {marking ? t("Sản phẩm", "Units") : t("Sản lượng (đôi)", "Pairs")}
                        </p>
                        <p className="font-mono font-semibold text-[#0f172a] tabular-nums dark:text-[#f1f5f9]">
                          {summary
                            ? marking
                              ? fmt(summary.pieces)
                              : fmt(summary.pairs, 1)
                            : "—"}
                        </p>
                      </div>
                      <div>
                        <p className="text-[11px] text-[#64748b] dark:text-[#94a3b8]">
                          {marking ? t("Giờ phun", "Run (h)") : t("Giờ chạy", "Run (h)")}
                        </p>
                        <p className="font-mono font-semibold text-[#0f172a] tabular-nums dark:text-[#f1f5f9]">
                          {summary ? `${fmt(summary.cutHours, 1)}h` : "—"}
                        </p>
                      </div>
                      <div>
                        <p className="text-[11px] text-[#64748b] dark:text-[#94a3b8]">
                          {t("Dừng ≥ 3p", "Stops")}
                        </p>
                        <p className="font-mono font-semibold text-[#0f172a] tabular-nums dark:text-[#f1f5f9]">
                          {summary ? fmt(summary.stopCount) : "—"}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center justify-between gap-2 border-t border-[#f1f5f9] pt-2 text-[11px] text-[#64748b] dark:border-[#1f2937] dark:text-[#94a3b8]">
                      <span
                        title={
                          summary && summary.pieces > 0 && topModel
                            ? t("Mã hàng có tỷ trọng sản lượng cao nhất", "Top model by output share")
                            : undefined
                        }
                        className="truncate"
                      >
                        {summary && summary.pieces > 0
                          ? topModel
                            ? `${topModel.model} (${fmtPct(topModel.share_pct)})`
                            : t("Chưa có mã hàng", "No model data")
                          : t("Không có sản lượng", "No output in range")}
                      </span>
                      {!marking && summary ? (
                        <span className="shrink-0 font-mono tabular-nums text-[#475569] dark:text-[#cbd5e1]">
                          {fmt(summary.pieces)} {t("chi tiết", "pcs")}
                        </span>
                      ) : null}
                    </div>
                  </>
                )}
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
