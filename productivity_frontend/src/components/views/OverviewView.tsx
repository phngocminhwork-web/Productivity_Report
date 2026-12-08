"use client";

import { useMemo } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  CalendarDays,
  Clock,
  Gauge,
  Layers,
  Package,
} from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  fmt,
  fmtPct,
  formatDate,
  formatShortDate,
  isMarkingMachine,
  shiftRangeNote,
  usesThreeShifts,
  usesTwoShifts,
  WINDOW_META,
} from "@/lib/formatters";
import { useLang } from "@/lib/i18n";
import type { ReportPayload, WindowKey } from "@/lib/schemas";
import { cn } from "@/lib/utils";
import { ShiftPanel } from "./ShiftPanel";

interface OverviewViewProps {
  data: ReportPayload;
}

export function OverviewView({ data }: OverviewViewProps) {
  const { lang, t } = useLang();
  const marking = isMarkingMachine(data);
  const kpis = data.kpis;
  const period = data.period;
  const windowKey = (period.window as WindowKey) || "full";
  const windowInfo = WINDOW_META[windowKey] ?? WINDOW_META.full;

  const sortedDaily = useMemo(
    () =>
      [...data.daily]
        .sort((a, b) => a.date.localeCompare(b.date))
        .map((row) => ({ ...row, shortDate: formatShortDate(row.date) })),
    [data.daily],
  );

  const dailyAvg = useMemo(() => {
    if (!sortedDaily.length) return 0;
    return sortedDaily.reduce((s, r) => s + r.pieces, 0) / sortedDaily.length;
  }, [sortedDaily]);

  const kpiCards = [
    {
      label: marking ? t("Sản phẩm", "Marked Units") : t("Chi tiết", "Total Pieces"),
      value: fmt(kpis.pieces),
      note: `${fmt(kpis.cycles)} ${marking ? t("lượt phun", "marking cycles") : t("lượt cắt", "cut cycles")}`,
      tone: "",
      iconBg: "bg-amber-50 text-amber-600",
      Icon: Package,
    },
    ...(!marking
      ? [
          {
            label: t("Đôi", "Pairs"),
            value: fmt(kpis.pairs, 1),
            note: t("Ngưỡng đôi > 650", "Pair threshold > 650"),
            tone: "",
            iconBg: "bg-blue-50 text-blue-600",
            Icon: Layers,
          },
        ]
      : []),
    {
      label: marking ? t("Giờ phun thực", "Net Marking Time") : t("Giờ chạy máy thực", "Net Run Time"),
      value: `${fmt(kpis.cut_hours, 1)}h`,
      note: `${t("Khung ca", "Shift window")} ${fmt(kpis.window_hours, 1)}h`,
      tone: "",
      iconBg: "bg-indigo-50 text-indigo-600",
      Icon: Clock,
    },
    {
      label: marking ? t("Hiệu suất phun", "Marking Utilization") : t("Tỷ lệ chạy máy", "Machine Utilization"),
      value: fmtPct(kpis.cut_util_pct),
      note: `${t("Dừng / chờ", "Idle & downtime")} ${fmt(kpis.idle_hours, 1)}h`,
      tone: "",
      iconBg: "bg-emerald-50 text-emerald-600",
      Icon: Gauge,
    },
    {
      label: marking ? t("Sản phẩm/giờ phun", "Units / Run Hour") : t("Đôi / giờ chạy máy", "Pairs / Run Hour"),
      value: fmt(
        marking ? kpis.pieces_per_cut_hour : kpis.pairs_per_cut_hour,
        1,
      ),
      note: marking
        ? `${fmt(kpis.pieces_per_active_day, 1)} ${t("sp/ngày", "units/day")}`
        : `${t("Quy đổi 12h", "12h rate")} = ${fmt(kpis.pairs_per_12h)}`,
      tone: "",
      iconBg: "bg-sky-50 text-sky-600",
      Icon: Activity,
    },
    {
      label: t("Ngày sản xuất", "Production Days"),
      value: fmt(period.active_days),
      note: `${windowInfo.range}, ${fmt(period.calendar_days)} ${t("ngày lịch", "calendar days")}`,
      tone: "",
      iconBg: "bg-slate-100 text-slate-600",
      Icon: CalendarDays,
    },
  ];

  const threeShifts = usesThreeShifts(data);
  const twoShifts = usesTwoShifts(data);
  const shiftRows = threeShifts ? data.shifts_3 : data.shifts;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {kpiCards.map(({ label, value, note, tone, iconBg, Icon }) => (
          <Card key={label} className={cn("kpi", tone)}>
            <CardContent className="p-3.5">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-xs font-medium text-[#475569]">{label}</p>
                  <p className="mt-1 font-mono text-2xl font-bold tracking-tight text-[#0f172a] tabular-nums">
                    {value}
                  </p>
                </div>
                <span className={cn("rounded-lg p-2.5", iconBg)}>
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </span>
              </div>
              <p className="mt-1.5 text-xs text-[#64748b]">{note}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      <Card id="trendPanel">
        <CardHeader>
          <CardTitle>{t("Xu hướng sản lượng", "Daily Output Trend")}</CardTitle>
          <CardDescription>
            {t(`Theo ngày · ${sortedDaily.length} ngày hoạt động`, `Daily · ${sortedDaily.length} active days`)}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {sortedDaily.length > 0 ? (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart
                  data={sortedDaily}
                  margin={{ top: 12, right: 16, left: 4, bottom: 4 }}
                >
                  <defs>
                    <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#1e40af" stopOpacity={0.22} />
                      <stop offset="95%" stopColor="#1e40af" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis
                    dataKey="shortDate"
                    tick={{ fontSize: 11, fill: "#475569" }}
                    minTickGap={20}
                  />
                  <YAxis
                    tick={{ fontSize: 11, fill: "#475569" }}
                    tickFormatter={(v: number) => fmt(v)}
                  />
                  <Tooltip
                    labelFormatter={(_, payload) =>
                      payload?.[0]?.payload?.date
                        ? `${t("Ngày", "Date")} ${formatDate(payload[0].payload.date)}`
                        : ""
                    }
                    formatter={(value) => [
                      fmt(Number(value)),
                      marking ? t("Sản phẩm", "Units") : t("Chi tiết", "Pieces"),
                    ]}
                    contentStyle={{ fontSize: "12px", borderRadius: "6px" }}
                  />
                  <ReferenceLine
                    y={dailyAvg}
                    stroke="#d97706"
                    strokeDasharray="4 4"
                    label={{
                      value: `${t("TB", "Avg")} ${fmt(dailyAvg, 1)}`,
                      position: "insideTopRight",
                      fill: "#b45309",
                      fontSize: 11,
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="pieces"
                    stroke="#1e40af"
                    strokeWidth={2}
                    fill="url(#trendFill)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="py-8 text-center text-xs text-[#475569]">
              {t("Chưa có dữ liệu xu hướng.", "No trend data available.")}
            </p>
          )}
        </CardContent>
      </Card>

      {threeShifts || twoShifts ? (
        <ShiftPanel
          id="overviewShiftPanel"
          shifts={shiftRows}
          marking={marking}
          title={
            threeShifts
              ? t("Sản lượng theo 3 ca", "Output by 3 Shifts")
              : t("Sản lượng theo 2 ca", "Output by 2 Shifts")
          }
          note={shiftRangeNote(data, lang)}
        />
      ) : null}
    </div>
  );
}
