"use client";

import { useMemo, useState } from "react";
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  Rectangle,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ColumnDef } from "@tanstack/react-table";
import { ChevronDown, ChevronRight } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
import {
  chartActiveBarProps,
  fmt,
  fmtPct,
  formatDate,
  formatShortDate,
  isMarkingMachine,
  shiftRangeNote,
  showsPairs,
  usesThreeShifts,
  usesTwoShifts,
  workingShiftName,
} from "@/lib/formatters";
import { useLang } from "@/lib/i18n";
import type {
  DailyHourRow,
  DailyRow,
  DailyShiftRow,
  ReportPayload,
  WorkingShiftRow,
} from "@/lib/schemas";

interface DailyHourlyViewProps {
  data: ReportPayload;
  workingShifts: WorkingShiftRow[];
}

function shiftColor(shiftName: string): string {
  if (shiftName === "Ca 1" || shiftName === "Ca ngày") return "#2563eb";
  if (shiftName === "Ca 2") return "#10b981";
  return "#8b5cf6";
}

type HourlyTooltipPayload = {
  hourLabel?: string;
  shiftName?: string;
  pieces?: number;
  pairs?: number;
};

export function HourlyTooltip({
  active,
  payload,
  marking,
  hasPairs,
  t,
}: {
  active?: boolean;
  payload?: ReadonlyArray<{ payload?: HourlyTooltipPayload }>;
  marking: boolean;
  hasPairs: boolean;
  t: (vi: string, en: string) => string;
}) {
  const p = payload?.[0]?.payload;
  if (!active || !p) return null;
  return (
    <div className="rounded-md border border-[#e2e8f0] bg-white px-2.5 py-1.5 text-xs shadow-xs">
      <p className="font-semibold text-[#0f172a]">
        {p.hourLabel} · {p.shiftName}
      </p>
      <p className="text-[#475569]">
        {marking ? t("Sản phẩm", "Units") : t("Chi tiết", "Pieces")}:{" "}
        <span className="font-mono font-semibold tabular-nums text-[#0f172a]">{fmt(p.pieces ?? 0)}</span>
      </p>
      {hasPairs ? (
        <p className="text-[#475569]">
          {t("Đôi", "Pairs")}:{" "}
          <span className="font-mono font-semibold tabular-nums text-[#0f172a]">{fmt(p.pairs ?? 0, 1)}</span>
        </p>
      ) : null}
    </div>
  );
}

export function DailyHourlyView({
  data,
  workingShifts,
}: DailyHourlyViewProps) {
  const { lang, t } = useLang();
  const marking = isMarkingMachine(data);
  const hasPairs = showsPairs(data);
  const hasLayers = useMemo(() => data.daily.some((r) => (r.layers?.length ?? 0) > 0), [data.daily]);
  const [expandedDays, setExpandedDays] = useState<Set<string>>(() => new Set());
  const [hourDayFilter, setHourDayFilter] = useState<string>("");

  const recentDaily = useMemo(
    () =>
      [...data.daily]
        .sort((a, b) => a.date.localeCompare(b.date))
        .slice(-14)
        .map((r) => ({ ...r, shortDate: formatShortDate(r.date) })),
    [data.daily],
  );

  const sortedDailyDesc = useMemo(
    () => [...data.daily].sort((a, b) => b.date.localeCompare(a.date)),
    [data.daily],
  );

  const hourDays = useMemo(
    () => Object.keys(data.daily_hours || {}).sort().reverse(),
    [data.daily_hours],
  );

  const dailyShiftMap = useMemo<Record<string, DailyShiftRow[]>>(() => {
    if (usesThreeShifts(data)) return data.daily_shifts_3 || {};
    if (usesTwoShifts(data)) return data.daily_shifts || {};
    return {};
  }, [data]);

  const toggleExpand = (day: string) => {
    setExpandedDays((prev) => {
      const next = new Set(prev);
      if (next.has(day)) next.delete(day);
      else next.add(day);
      return next;
    });
  };

  const dailyColumns = useMemo<ColumnDef<DailyRow, unknown>[]>(() => {
    const cols: ColumnDef<DailyRow, unknown>[] = [
      {
        accessorKey: "date",
        header: t("Ngày", "Date"),
        cell: ({ row }) => {
          const shifts = dailyShiftMap[row.original.date] || [];
          const expanded = expandedDays.has(row.original.date);
          return (
            <div className="flex items-center gap-1.5 font-mono">
              {shifts.length > 0 ? (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    toggleExpand(row.original.date);
                  }}
                  aria-expanded={expanded}
                  aria-label={`Ẩn/hiện ca ngày ${row.original.date}`}
                  className="rounded p-0.5 text-[#475569] hover:bg-[#e9eef6] cursor-pointer"
                >
                  {expanded ? (
                    <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                  ) : (
                    <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                </button>
              ) : (
                <span className="inline-block w-4" />
              )}
              <span>{formatDate(row.original.date)}</span>
            </div>
          );
        },
      },
      { accessorKey: "weekday", header: t("Thứ", "Day") },
      {
        id: "range",
        header: t("Đầu ca – Cuối ca", "First – Last"),
        meta: { align: "right" },
        cell: ({ row }) => `${row.original.first}–${row.original.last}`,
      },
      {
        accessorKey: "cycles",
        header: marking ? t("Lượt phun", "Cycles") : t("Lượt cắt", "Cycles"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>()),
      },
      {
        accessorKey: "pieces",
        header: marking ? t("Sản phẩm", "Units") : t("Chi tiết", "Pieces"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>()),
      },
    ];
    if (hasLayers) {
      cols.push({
        accessorKey: "layers",
        header: t("Layer", "Layer"),
        meta: { align: "right" },
        cell: ({ row }) => (row.original.layers?.length ? row.original.layers.join(", ") : "—"),
      });
    }
    if (hasPairs) {
      cols.push({
        accessorKey: "pairs",
        header: t("Đôi", "Pairs"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>(), 1),
      });
    }
    cols.push(
      {
        accessorKey: "cut_h",
        header: marking ? t("Giờ phun", "Run Time (h)") : t("Giờ chạy (h)", "Run Time (h)"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>(), 2),
      },
      {
        accessorKey: "cut_util_pct",
        header: t("Hiệu suất", "Util %"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmtPct(getValue<number | null>()),
      },
    );
    if (hasPairs) {
      cols.push({
        accessorKey: "pairs_per_cut_h",
        header: t("Đôi/giờ", "Pairs/h"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number | null | undefined>(), 1),
      });
    }
    return cols;
  }, [dailyShiftMap, expandedDays, hasLayers, hasPairs, marking, t]);

  const hourlyRows = useMemo(() => {
    const byHour = new Map<
      number,
      DailyHourRow & { modelMap: Map<string, { model: string; cycles: number; pieces: number }> }
    >();
    const dayRowsList = hourDayFilter
      ? [data.daily_hours[hourDayFilter] ?? []]
      : Object.values(data.daily_hours || {});
    for (const dayRows of dayRowsList) {
      for (const row of dayRows) {
        let acc = byHour.get(row.hour);
        if (!acc) {
          acc = {
            hour: row.hour,
            cycles: 0,
            pieces: 0,
            layers: [],
            pairs: 0,
            cut_h: 0,
            first: row.first,
            last: row.last,
            models: [],
            modelMap: new Map(),
          };
          byHour.set(row.hour, acc);
        }
        acc.cycles += row.cycles;
        acc.pieces += row.pieces;
        for (const layer of row.layers || []) {
          if (!acc.layers?.includes(layer)) acc.layers?.push(layer);
        }
        acc.pairs = Math.round((acc.pairs + row.pairs) * 10) / 10;
        acc.cut_h = Math.round((acc.cut_h + row.cut_h) * 100) / 100;
        if (row.first && (!acc.first || row.first < acc.first)) acc.first = row.first;
        if (row.last && (!acc.last || row.last > acc.last)) acc.last = row.last;
        for (const m of row.models || []) {
          const prev = acc.modelMap.get(m.model);
          if (prev) {
            prev.cycles += m.cycles;
            prev.pieces += m.pieces;
          } else {
            acc.modelMap.set(m.model, { ...m });
          }
        }
      }
    }
    return [...byHour.values()]
      .sort((a, b) => ((a.hour - 7 + 24) % 24) - ((b.hour - 7 + 24) % 24))
      .map(({ modelMap, ...rest }) => {
        const shiftName = workingShiftName(rest.hour, data);
        return {
          ...rest,
          layers: [...(rest.layers || [])].sort((a, b) => a - b),
          models: [...modelMap.values()].sort((a, b) => b.pieces - a.pieces).slice(0, 2),
          hourLabel: `${String(rest.hour).padStart(2, "0")}h`,
          shiftName,
          fill: shiftColor(shiftName),
        };
      });
  }, [data, hourDayFilter]);

  const hourlyColumns = useMemo<
    ColumnDef<DailyHourRow & { shiftName: string }, unknown>[]
  >(() => {
    const cols: ColumnDef<DailyHourRow & { shiftName: string }, unknown>[] = [
      {
        accessorKey: "shiftName",
        header: t("Ca", "Shift"),
        cell: ({ row }) => (
          <span className="inline-flex items-center gap-1.5 font-medium">
            <span
              className="h-2 w-2 shrink-0 rounded-full"
              style={{ backgroundColor: shiftColor(row.original.shiftName) }}
              aria-hidden="true"
            />
            {row.original.shiftName}
          </span>
        ),
      },
      {
        accessorKey: "hour",
        header: t("Giờ", "Hour"),
        meta: { align: "right" },
        cell: ({ getValue }) => `${String(getValue<number>()).padStart(2, "0")}:00`,
      },
      {
        id: "range",
        header: t("Đầu – Cuối", "First – Last"),
        meta: { align: "right" },
        cell: ({ row }) => `${row.original.first}–${row.original.last}`,
      },
      {
        accessorKey: "cycles",
        header: marking ? t("Lượt phun", "Cycles") : t("Lượt cắt", "Cycles"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>()),
      },
      {
        accessorKey: "pieces",
        header: marking ? t("Sản phẩm", "Units") : t("Chi tiết", "Pieces"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>()),
      },
    ];
    if (hasLayers) {
      cols.push({
        accessorKey: "layers",
        header: t("Layer", "Layer"),
        meta: { align: "right" },
        cell: ({ row }) => (row.original.layers?.length ? row.original.layers.join(", ") : "—"),
      });
    }
    if (hasPairs) {
      cols.push({
        accessorKey: "pairs",
        header: t("Đôi", "Pairs"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>(), 1),
      });
    }
    cols.push(
      {
        accessorKey: "cut_h",
        header: marking ? t("Giờ phun", "Run Time (h)") : t("Giờ chạy (h)", "Run Time (h)"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>(), 2),
      },
      {
        id: "models",
        header: marking ? t("Sản phẩm", "Product") : t("Mã hàng", "Model"),
        cell: ({ row }) =>
          row.original.models.length > 0 ? (
            <div className="space-y-0.5 whitespace-normal">
              {row.original.models.map((m) => (
                <div key={m.model} className="text-xs">
                  {m.model} ({fmt(m.pieces)})
                </div>
              ))}
            </div>
          ) : (
            "—"
          ),
      },
    );
    return cols;
  }, [hasLayers, hasPairs, marking, t]);

  const filteredWorkingShifts = useMemo(() => {
    const machineId = data.machine.id;
    const start = data.period.start || data.period.first_day || "";
    const end = data.period.end || data.period.last_day || "";
    return workingShifts.filter(
      (r) =>
        r.may === machineId &&
        (!start || r.ngay >= start) &&
        (!end || r.ngay <= end),
    );
  }, [data.machine.id, data.period, workingShifts]);

  const workingShiftColumns = useMemo<ColumnDef<WorkingShiftRow, unknown>[]>(
    () => [
      { accessorKey: "ngay", header: t("Ngày", "Date"), cell: ({ getValue }) => formatDate(getValue<string>()) },
      { accessorKey: "ca", header: t("Ca", "Shift") },
      {
        accessorKey: "thoi_gian_may_chay",
        header: t("Thời gian máy chạy", "Machine Run Time"),
        meta: { align: "right" },
        cell: ({ getValue }) => `${fmt(getValue<string>(), 3)}h`,
      },
      {
        accessorKey: "thoi_gian_may_dung",
        header: t("Thời gian máy dừng", "Machine Downtime"),
        meta: { align: "right" },
        cell: ({ getValue }) => `${fmt(getValue<string>(), 3)}h`,
      },
      {
        accessorKey: "san_luong_thuc_te",
        header: t("Sản lượng thực tế", "Actual Output"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<string>()),
      },
    ],
    [t],
  );

  const legendItems = usesTwoShifts(data)
    ? [
        { color: "#2563eb", label: t("Ca ngày 07:10–19:10", "Day 07:10–19:10") },
        { color: "#8b5cf6", label: t("Ca đêm 19:10–07:10", "Night 19:10–07:10") },
      ]
    : usesThreeShifts(data)
      ? [
          { color: "#2563eb", label: t("Ca 1 06:00–14:00", "Shift 1 06:00–14:00") },
          { color: "#10b981", label: t("Ca 2 14:00–22:00", "Shift 2 14:00–22:00") },
          { color: "#8b5cf6", label: t("Ca 3 22:00–06:00", "Shift 3 22:00–06:00") },
        ]
      : [
          { color: "#2563eb", label: t("Ca 1 07:00–14:00", "Shift 1 07:00–14:00") },
          { color: "#10b981", label: t("Ca 2 14:00–22:00", "Shift 2 14:00–22:00") },
          { color: "#8b5cf6", label: t("Ca 3 22:00–07:00", "Shift 3 22:00–07:00") },
        ];

  return (
    <div className="space-y-4">
      <Card id="dailyPanel">
        <CardHeader>
          <CardTitle>{t("Sản lượng theo ngày & giờ", "Daily & Hourly Output")}</CardTitle>
          <CardDescription>{t("Toàn kỳ", "Full period")} · {shiftRangeNote(data, lang)}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          {recentDaily.length > 0 ? (
            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={recentDaily} margin={{ top: 10, right: 16, left: 4, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="shortDate" tick={{ fontSize: 11, fill: "#475569" }} />
                  <YAxis
                    tick={{ fontSize: 11, fill: "#475569" }}
                    tickFormatter={(v: number) => fmt(v)}
                  />
                  <Tooltip
                    cursor={false}
                    labelFormatter={(_, payload) =>
                      payload?.[0]?.payload?.date ? `${t("Ngày", "Date")} ${formatDate(payload[0].payload.date)}` : ""
                    }
                    formatter={(value) => [
                      fmt(Number(value)),
                      marking ? t("Sản phẩm", "Units") : t("Chi tiết", "Pieces"),
                    ]}
                    contentStyle={{ fontSize: "12px", borderRadius: "6px" }}
                  />
                  <Bar
                    dataKey="pieces"
                    fill="#3b82f6"
                    radius={[4, 4, 0, 0]}
                    maxBarSize={36}
                    activeBar={chartActiveBarProps("#3b82f6")}
                  />
                  <Line
                    type="monotone"
                    dataKey="pieces"
                    tooltipType="none"
                    stroke="#f59e0b"
                    strokeWidth={2}
                    dot={{ r: 2.5, fill: "#f59e0b", strokeWidth: 0 }}
                    activeDot={false}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          ) : null}

          <DataTable
            columns={dailyColumns}
            data={sortedDailyDesc}
            ariaLabel="Dữ liệu ngày"
            renderSubRows={(row) => {
              const shifts = dailyShiftMap[row.date] || [];
              if (!shifts.length || !expandedDays.has(row.date)) return null;
              return shifts.map((s) => (
                <tr
                  key={`${row.date}-${s.shift}`}
                  className="bg-[#f8fafc] text-xs text-[#475569]"
                >
                  <td className="whitespace-nowrap px-3 py-1.5 pl-8">↳ {s.shift}</td>
                  <td className="px-3 py-1.5" />
                  <td className="whitespace-nowrap px-3 py-1.5 text-right font-mono tabular-nums">
                    {s.first || "—"}–{s.last || "—"}
                  </td>
                  <td className="whitespace-nowrap px-3 py-1.5 text-right font-mono tabular-nums">
                    {fmt(s.cycles)}
                  </td>
                  <td className="whitespace-nowrap px-3 py-1.5 text-right font-mono tabular-nums">
                    {fmt(s.pieces)}
                  </td>
                  {hasLayers ? (
                    <td className="whitespace-nowrap px-3 py-1.5 text-right font-mono tabular-nums">
                      {s.layers?.length ? s.layers.join(", ") : "—"}
                    </td>
                  ) : null}
                  {hasPairs ? (
                    <td className="whitespace-nowrap px-3 py-1.5 text-right font-mono tabular-nums">
                      {fmt(s.pairs, 1)}
                    </td>
                  ) : null}
                  <td className="whitespace-nowrap px-3 py-1.5 text-right font-mono tabular-nums">
                    {fmt(s.cut_h, 2)}
                  </td>
                  <td className="whitespace-nowrap px-3 py-1.5 text-right font-mono tabular-nums">
                    {fmtPct(s.cut_util_pct ?? null)}
                  </td>
                  {hasPairs ? (
                    <td className="whitespace-nowrap px-3 py-1.5 text-right font-mono tabular-nums">
                      {fmt(s.pairs_per_cut_h, 1)}
                    </td>
                  ) : null}
                </tr>
              ));
            }}
          />

          <section id="hourPanel" className="space-y-3 border-t border-[#e2e8f0] pt-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-sm font-semibold text-[#0f172a]">
                {t("Chi tiết theo giờ", "Hourly Breakdown")} ·{" "}
                {marking
                  ? t("Theo giờ và sản phẩm", "By hour & product")
                  : t("Theo giờ và mã hàng", "By hour & model")}
              </h4>
              {hourDays.length > 0 ? (
                <select
                  id="hourDay"
                  aria-label={t("Chọn ngày chi tiết theo giờ", "Select hourly date")}
                  value={hourDayFilter}
                  onChange={(e) => setHourDayFilter(e.target.value)}
                  className="h-8 rounded-md border border-[#e2e8f0] bg-white px-2.5 text-xs font-mono text-[#0f172a] focus:border-[#1e40af] focus:outline-none"
                >
                  <option value="">{t("Tất cả ngày", "All days")}</option>
                  {hourDays.map((day) => (
                    <option key={day} value={day}>
                      {formatDate(day)}
                    </option>
                  ))}
                </select>
              ) : null}
            </div>

            {hourlyRows.length > 0 ? (
              <>
                <div className="flex flex-wrap gap-4 text-xs text-[#475569]">
                  {legendItems.map((item) => (
                    <span key={item.label} className="inline-flex items-center gap-1.5">
                      <span
                        className="h-2.5 w-2.5 rounded-xs"
                        style={{ backgroundColor: item.color }}
                        aria-hidden="true"
                      />
                      {item.label}
                    </span>
                  ))}
                </div>
                <div className="h-52 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={hourlyRows} margin={{ top: 10, right: 16, left: 4, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="hourLabel" tick={{ fontSize: 11, fill: "#475569" }} />
                      <YAxis
                        tick={{ fontSize: 11, fill: "#475569" }}
                        tickFormatter={(v: number) => fmt(v)}
                      />
                      <Tooltip
                        cursor={false}
                        content={(props) => (
                          <HourlyTooltip {...props} marking={marking} hasPairs={hasPairs} t={t} />
                        )}
                      />
                      <Bar
                        dataKey="pieces"
                        radius={[4, 4, 0, 0]}
                        maxBarSize={32}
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
                      <Line
                        type="monotone"
                        dataKey="pieces"
                        tooltipType="none"
                        stroke="#f59e0b"
                        strokeWidth={2}
                        dot={{ r: 2.5, fill: "#f59e0b", strokeWidth: 0 }}
                        activeDot={false}
                      />
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>
              </>
            ) : (
              <p className="py-4 text-center text-xs text-[#475569]">
                {t("Chưa có dữ liệu theo giờ.", "No hourly data available.")}
              </p>
            )}

            <DataTable
              columns={hourlyColumns}
              data={hourlyRows}
              ariaLabel={t("Chi tiết theo giờ", "Hourly Breakdown")}
            />
          </section>
        </CardContent>
      </Card>

      <Card id="workingShiftPanel">
        <CardHeader>
          <CardTitle>{t("Phân tích theo ca làm việc", "Shift Performance")}</CardTitle>
          <CardDescription>
            {t(
              "Ca 1 07:00–14:00 · Ca 2 14:00–22:00 · Ca 3 22:00–07:00",
              "Shift 1 07:00–14:00 · Shift 2 14:00–22:00 · Shift 3 22:00–07:00",
            )}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <DataTable
            columns={workingShiftColumns}
            data={filteredWorkingShifts}
            ariaLabel={t("Phân tích theo ca làm việc", "Shift Performance")}
          />
        </CardContent>
      </Card>
    </div>
  );
}
