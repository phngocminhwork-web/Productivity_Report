"use client";

import { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Rectangle,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDate, fmt, fmtPct, chartActiveBarProps, isMarkingMachine } from "@/lib/formatters";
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

export type CutSource = "vamp" | "component";

export interface MachineReportEntry {
  machine: MachineItem;
  /** Component-cut data, or the only data for non-dual machines. */
  data?: ReportPayload;
  /** Vamp-cut data for EM_06/EM_07; shown by default when present on the Overview. */
  vampData?: ReportPayload;
  isLoading?: boolean;
}

interface OverviewViewProps {
  data?: ReportPayload;
  activeMachine?: string;
  allMachineReports?: MachineReportEntry[];
  onSelectMachine?: (
    id: string,
    range?: { start: string; end: string },
    source?: CutSource,
  ) => void;
}

const DUAL_CUT_MACHINES = new Set(["EM_06", "EM_07"]);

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
  const [cutSourceByMachine, setCutSourceByMachine] = useState<Record<string, CutSource>>({});

  const entries =
    allMachineReports && allMachineReports.length > 0
      ? allMachineReports
      : data
        ? fallbackEntries(data)
        : [];

  const entrySource = (e: MachineReportEntry): CutSource => {
    const picked = cutSourceByMachine[e.machine.id];
    if (picked === "component") return "component";
    return e.vampData ? "vamp" : "component";
  };
  const entryData = (e: MachineReportEntry): ReportPayload | undefined =>
    entrySource(e) === "vamp" ? e.vampData : e.data;

  const liveEntries = entries.filter((e) => e.machine.status === "live");
  const lastDays = liveEntries
    .flatMap((e) => [e.data?.period?.last_day, e.vampData?.period?.last_day])
    .filter((d): d is string => Boolean(d));
  const anchorDay =
    lastDays.length > 0
      ? lastDays.reduce((max, d) => (d > max ? d : max), lastDays[0])
      : data?.period?.last_day || new Date().toISOString().slice(0, 10);

  const selectedRange = OVERVIEW_RANGES.find((r) => r.key === rangeKey) ?? OVERVIEW_RANGES[0];
  const endDate = anchorDay;
  const startDate = shiftIsoDate(endDate, -(selectedRange.days - 1));

  const { machineBars, avgMachineCutHours, kpi } = useMemo(() => {
    const bars: Array<{
      id: string;
      name: string;
      utilPct: number;
      cutHours: number;
      stopCount: number;
      fill: string;
    }> = [];

    for (const entry of liveEntries) {
      const { machine } = entry;
      const mData = entryData(entry);
      if (!mData) continue;
      const summary = summarizeRange(mData, startDate, endDate);
      const utilPct = Number(summary.utilPct.toFixed(1));
      const lowUtil = utilPct < LOW_UTIL_THRESHOLD;
      bars.push({
        id: machine.id,
        name: machine.name,
        utilPct,
        cutHours: Number(summary.cutHours.toFixed(1)),
        stopCount: summary.stopCount,
        fill: lowUtil ? "#f59e0b" : "#2563eb",
      });
    }

    const loadedCount = bars.length;
    const lowUtilCount = bars.filter((b) => b.utilPct < LOW_UTIL_THRESHOLD).length;
    const avgUtilPct =
      loadedCount > 0 ? bars.reduce((s, b) => s + b.utilPct, 0) / loadedCount : 0;
    const totalCutHours = bars.reduce((s, b) => s + b.cutHours, 0);
    const avgCutHours = loadedCount > 0 ? totalCutHours / loadedCount : 0;
    const totalStops = bars.reduce((s, b) => s + b.stopCount, 0);

    return {
      machineBars: bars,
      avgMachineCutHours: avgCutHours,
      kpi: { loadedCount, lowUtilCount, avgUtilPct, totalCutHours, totalStops },
    };
  }, [liveEntries, startDate, endDate, cutSourceByMachine]);

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#e2e8f0]/90 bg-white px-3.5 py-2.5 shadow-xs dark:border-[#1f2937] dark:bg-[#0d1320]">
        <div className="flex items-center gap-2">
          <label
            htmlFor="overviewRange"
            className="text-xs font-medium text-[#64748b] dark:text-[#94a3b8]"
          >
            {t("Khoảng thời gian", "Time range")}
          </label>
          <select
            id="overviewRange"
            aria-label={t("Khoảng thời gian", "Time range")}
            value={rangeKey}
            onChange={(e) => setRangeKey(e.target.value as OverviewRangeKey)}
            className="h-8 rounded-lg border border-[#e2e8f0] bg-white px-2.5 text-xs font-semibold text-[#0f172a] focus:border-[#2563eb] focus:outline-none dark:border-[#334155] dark:bg-[#1e293b] dark:text-[#f1f5f9] cursor-pointer"
          >
            {OVERVIEW_RANGES.map((opt) => (
              <option key={opt.key} value={opt.key}>
                {lang === "en" ? opt.labelEn : opt.label}
              </option>
            ))}
          </select>
        </div>
        <span className="font-mono text-xs text-[#64748b] tabular-nums dark:text-[#94a3b8]">
          {selectedRange.days === 1
            ? formatDate(endDate)
            : `${formatDate(startDate)} → ${formatDate(endDate)}`}
        </span>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Card>
          <CardContent className="p-3.5">
            <p className="text-[11px] font-medium text-[#64748b] dark:text-[#94a3b8]">
              {t("Máy hoạt động", "Active Machines")}
            </p>
            <p className="mt-1 font-mono text-xl font-bold text-[#0f172a] tabular-nums dark:text-[#f1f5f9]">
              {kpi.loadedCount}/{liveEntries.length}
            </p>
            <p className="mt-0.5 text-[11px] text-[#64748b] dark:text-[#94a3b8]">
              {kpi.lowUtilCount > 0
                ? t(
                    `${kpi.lowUtilCount} máy < ${LOW_UTIL_THRESHOLD}%`,
                    `${kpi.lowUtilCount} below ${LOW_UTIL_THRESHOLD}%`,
                  )
                : t(`Đạt ngưỡng ≥ ${LOW_UTIL_THRESHOLD}%`, `All ≥ ${LOW_UTIL_THRESHOLD}%`)}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-3.5">
            <p className="text-[11px] font-medium text-[#64748b] dark:text-[#94a3b8]">
              {t("Hiệu suất TB", "Avg Utilization")}
            </p>
            <p className="mt-1 font-mono text-xl font-bold text-[#1e40af] tabular-nums dark:text-[#60a5fa]">
              {kpi.loadedCount > 0 ? fmtPct(kpi.avgUtilPct) : "—"}
            </p>
            <p className="mt-0.5 text-[11px] text-[#64748b] dark:text-[#94a3b8]">
              {t("Trung bình các máy", "Across live machines")}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-3.5">
            <p className="text-[11px] font-medium text-[#64748b] dark:text-[#94a3b8]">
              {t("Tổng giờ chạy", "Total Run Time")}
            </p>
            <p className="mt-1 font-mono text-xl font-bold text-[#0f172a] tabular-nums dark:text-[#f1f5f9]">
              {kpi.loadedCount > 0 ? `${fmt(kpi.totalCutHours, 1)}h` : "—"}
            </p>
            <p className="mt-0.5 text-[11px] text-[#64748b] dark:text-[#94a3b8]">
              {selectedRange.days === 1
                ? formatDate(endDate)
                : `${selectedRange.days} ${t("ngày", "days")}`}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-3.5">
            <p className="text-[11px] font-medium text-[#64748b] dark:text-[#94a3b8]">
              {t("Tổng dừng ≥ 3p", "Total Stops ≥ 3m")}
            </p>
            <p className="mt-1 font-mono text-xl font-bold text-[#0f172a] tabular-nums dark:text-[#f1f5f9]">
              {kpi.loadedCount > 0 ? fmt(kpi.totalStops) : "—"}
            </p>
            <p className="mt-0.5 text-[11px] text-[#64748b] dark:text-[#94a3b8]">
              {t("Khoảng dừng ≥ 3 phút", "Gaps ≥ 3 minutes")}
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">
              {t("Hiệu suất theo máy (%)", "Utilization by Machine (%)")}
            </CardTitle>
            <CardDescription className="text-xs">
              {t(
                `Ngưỡng cảnh báo ${LOW_UTIL_THRESHOLD}% (vàng)`,
                `Warning threshold ${LOW_UTIL_THRESHOLD}% (amber)`,
              )}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {machineBars.length > 0 ? (
              <div className="h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={machineBars} margin={{ top: 10, right: 12, left: -12, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#475569" }} />
                    <YAxis
                      domain={[0, 100]}
                      tick={{ fontSize: 11, fill: "#475569" }}
                      tickFormatter={(v: number) => `${v}%`}
                    />
                    <Tooltip
                      cursor={false}
                      formatter={(value, _name, item) => {
                        const row = item?.payload as { cutHours?: number } | undefined;
                        return [
                          `${fmtPct(Number(value))} · ${fmt(row?.cutHours ?? 0, 1)}h`,
                          t("Hiệu suất", "Utilization"),
                        ];
                      }}
                      contentStyle={{ fontSize: "12px", borderRadius: "6px" }}
                    />
                    <ReferenceLine
                      y={LOW_UTIL_THRESHOLD}
                      stroke="#d97706"
                      strokeDasharray="4 4"
                      label={{
                        value: `${LOW_UTIL_THRESHOLD}%`,
                        position: "insideTopRight",
                        fill: "#b45309",
                        fontSize: 11,
                      }}
                    />
                    <Bar
                      dataKey="utilPct"
                      radius={[4, 4, 0, 0]}
                      maxBarSize={36}
                      shape={(props) => (
                        <Rectangle
                          {...props}
                          fill={(props.payload as { fill?: string } | undefined)?.fill || "#2563eb"}
                        />
                      )}
                      activeBar={(props) => (
                        <Rectangle
                          {...props}
                          {...chartActiveBarProps(
                            (props.payload as { fill?: string } | undefined)?.fill || "#2563eb",
                          )}
                        />
                      )}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="py-6 text-center text-xs text-[#64748b]">
                {t("Chưa có dữ liệu biểu đồ.", "No chart data available.")}
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">
              {t("Tổng giờ chạy theo máy", "Total Run Hours by Machine")}
            </CardTitle>
            <CardDescription className="text-xs">
              {selectedRange.days === 1
                ? formatDate(endDate)
                : `${formatDate(startDate)} → ${formatDate(endDate)}`}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {machineBars.length > 0 ? (
              <div className="h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={machineBars} margin={{ top: 10, right: 12, left: -12, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#475569" }} />
                    <YAxis
                      tick={{ fontSize: 11, fill: "#475569" }}
                      tickFormatter={(v: number) => `${fmt(v)}h`}
                    />
                    <Tooltip
                      cursor={false}
                      formatter={(value, _name, item) => {
                        const row = item?.payload as { utilPct?: number } | undefined;
                        return [
                          `${fmt(Number(value), 1)}h · ${fmtPct(row?.utilPct ?? 0)}`,
                          t("Giờ chạy", "Run Hours"),
                        ];
                      }}
                      contentStyle={{ fontSize: "12px", borderRadius: "6px" }}
                    />
                    <ReferenceLine
                      y={avgMachineCutHours}
                      stroke="#d97706"
                      strokeDasharray="4 4"
                      label={{
                        value: `${t("TB", "Avg")} ${fmt(avgMachineCutHours, 1)}h`,
                        position: "insideTopRight",
                        fill: "#b45309",
                        fontSize: 11,
                      }}
                    />
                    <Bar
                      dataKey="cutHours"
                      fill="#2563eb"
                      radius={[4, 4, 0, 0]}
                      maxBarSize={36}
                      activeBar={chartActiveBarProps("#2563eb")}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="py-6 text-center text-xs text-[#64748b]">
                {t("Chưa có dữ liệu biểu đồ.", "No chart data available.")}
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      <p className="px-1 text-[11px] text-[#64748b] dark:text-[#94a3b8]">
        {t(
          `Chú thích: % góc phải là hiệu suất chạy máy (Giờ chạy / Thời gian mở máy; < ${LOW_UTIL_THRESHOLD}% sẽ cảnh báo) · % cạnh mã hàng là tỷ trọng sản lượng.`,
          `Note: Top-right % is machine utilization (Run / Machine-on hours; < ${LOW_UTIL_THRESHOLD}% triggers warning) · Model % is output share.`,
        )}
      </p>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
        {liveEntries.map((entry) => {
          const { machine, isLoading } = entry;
          const source = entrySource(entry);
          const mData = entryData(entry);
          const hasDualCut = DUAL_CUT_MACHINES.has(machine.id) && Boolean(entry.vampData);
          const selected = machine.id === activeMachine;
          const marking = machine.process === "marking" || isMarkingMachine(mData);
          const hasPairs = !marking;
          const summary = mData ? summarizeRange(mData, startDate, endDate) : null;
          const util = Math.min(Math.max(summary?.utilPct || 0, 0), 100);
          const lowUtil = Boolean(summary && !isLoading && summary.utilPct < LOW_UTIL_THRESHOLD);
          const topModel = mData?.models?.[0];

          return (
            <Card
              key={machine.id}
              data-low-util={lowUtil ? "true" : "false"}
              onClick={() =>
                onSelectMachine?.(machine.id, { start: startDate, end: endDate }, source)
              }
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

                {hasDualCut ? (
                  <div
                    role="group"
                    aria-label={t("Loại dữ liệu cắt", "Cutting data source")}
                    data-overview-cut-source={machine.id}
                    className="no-print inline-flex rounded-md border border-[#dbeafe] bg-[#f8fafc] p-0.5 dark:border-[#334155] dark:bg-[#1e293b]"
                  >
                    {(
                      [
                        ["vamp", t("Cắt vamp", "Vamp cutting")],
                        ["component", t("Cắt chi tiết", "Component cutting")],
                      ] as const
                    ).map(([key, label]) => (
                      <button
                        key={key}
                        type="button"
                        data-cut-source={key}
                        aria-pressed={source === key}
                        onClick={(e) => {
                          e.stopPropagation();
                          setCutSourceByMachine((prev) => ({ ...prev, [machine.id]: key }));
                        }}
                        className={cn(
                          "rounded px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer",
                          source === key
                            ? "bg-[#1e40af] text-white shadow-xs dark:bg-[#3b82f6]"
                            : "text-[#334155] hover:text-[#0f172a] dark:text-[#94a3b8] dark:hover:text-white",
                        )}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                ) : null}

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
                          {marking ? t("Sản phẩm", "Units") : hasPairs ? t("Sản lượng (đôi)", "Pairs") : t("Chi tiết", "Pieces")}
                        </p>
                        <p className="font-mono font-semibold text-[#0f172a] tabular-nums dark:text-[#f1f5f9]">
                          {summary
                            ? hasPairs
                              ? fmt(summary.pairs, 1)
                              : fmt(summary.pieces)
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
                      {hasPairs && summary ? (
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
