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
  isMarkingMachine,
  shiftRangeNote,
  usesThreeShifts,
  usesTwoShifts,
  WINDOW_META,
} from "@/lib/formatters";
import type { ReportPayload, WindowKey } from "@/lib/schemas";
import { cn } from "@/lib/utils";
import { ShiftPanel } from "./ShiftPanel";

interface OverviewViewProps {
  data: ReportPayload;
}

export function OverviewView({ data }: OverviewViewProps) {
  const marking = isMarkingMachine(data);
  const kpis = data.kpis;
  const period = data.period;
  const windowKey = (period.window as WindowKey) || "full";
  const windowInfo = WINDOW_META[windowKey] ?? WINDOW_META.full;

  const sortedDaily = useMemo(
    () =>
      [...data.daily]
        .sort((a, b) => a.date.localeCompare(b.date))
        .map((row) => ({ ...row, shortDate: row.date.slice(5) })),
    [data.daily],
  );

  const dailyAvg = useMemo(() => {
    if (!sortedDaily.length) return 0;
    return sortedDaily.reduce((s, r) => s + r.pieces, 0) / sortedDaily.length;
  }, [sortedDaily]);

  const kpiCards = [
    {
      label: marking ? "Sản phẩm" : "Chi tiết",
      value: fmt(kpis.pieces),
      note: `${fmt(kpis.cycles)} ${marking ? "lượt phun" : "lượt cắt"}`,
      tone: "border-t-2 border-t-[#d97706]",
      iconBg: "bg-amber-50 text-[#d97706]",
      Icon: Package,
    },
    ...(!marking
      ? [
          {
            label: "Đôi",
            value: fmt(kpis.pairs, 1),
            note: "Ngưỡng đôi > 650",
            tone: "border-t-2 border-t-[#3b82f6]",
            iconBg: "bg-[#eff6ff] text-[#3b82f6]",
            Icon: Layers,
          },
        ]
      : []),
    {
      label: marking ? "Giờ phun thực" : "Giờ cắt thuần",
      value: `${fmt(kpis.cut_hours, 1)}h`,
      note: `Cửa sổ ${fmt(kpis.window_hours, 1)}h`,
      tone: "border-t-2 border-t-[#1e40af]",
      iconBg: "bg-[#eff6ff] text-[#1e40af]",
      Icon: Clock,
    },
    {
      label: marking ? "Hiệu suất phun" : "Hiệu suất cắt",
      value: fmtPct(kpis.cut_util_pct),
      note: `Chờ ${fmt(kpis.idle_hours, 1)}h`,
      tone: "border-t-2 border-t-[#16a34a]",
      iconBg: "bg-emerald-50 text-[#16a34a]",
      Icon: Gauge,
    },
    {
      label: marking ? "Sản phẩm/giờ phun" : "Đôi mỗi giờ cắt",
      value: fmt(
        marking ? kpis.pieces_per_cut_hour : kpis.pairs_per_cut_hour,
        1,
      ),
      note: marking
        ? `${fmt(kpis.pieces_per_active_day, 1)} sản phẩm/ngày`
        : `12h = ${fmt(kpis.pairs_per_12h)}`,
      tone: "border-t-2 border-t-[#3b82f6]",
      iconBg: "bg-[#eff6ff] text-[#1e40af]",
      Icon: Activity,
    },
    {
      label: "Ngày sản xuất",
      value: fmt(period.active_days),
      note: `${windowInfo.range}, ${fmt(period.calendar_days)} lịch`,
      tone: "border-t-2 border-t-[#64748b]",
      iconBg: "bg-slate-100 text-[#475569]",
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
                <span className={cn("rounded-md p-2", iconBg)}>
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
          <CardTitle>Xu hướng sản lượng</CardTitle>
          <CardDescription>
            Theo ngày · {sortedDaily.length} ngày hoạt động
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
                        ? `Ngày ${payload[0].payload.date}`
                        : ""
                    }
                    formatter={(value) => [
                      fmt(Number(value)),
                      marking ? "Sản phẩm" : "Chi tiết",
                    ]}
                    contentStyle={{ fontSize: "12px", borderRadius: "6px" }}
                  />
                  <ReferenceLine
                    y={dailyAvg}
                    stroke="#d97706"
                    strokeDasharray="4 4"
                    label={{
                      value: `TB ${fmt(dailyAvg, 1)}`,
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
              Chưa có dữ liệu xu hướng.
            </p>
          )}
        </CardContent>
      </Card>

      {threeShifts || twoShifts ? (
        <ShiftPanel
          id="overviewShiftPanel"
          shifts={shiftRows}
          marking={marking}
          title={threeShifts ? "Sản lượng theo 3 ca" : "Sản lượng theo 2 ca"}
          note={shiftRangeNote(data)}
        />
      ) : null}
    </div>
  );
}
