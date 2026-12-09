"use client";

import { useMemo } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ColumnDef } from "@tanstack/react-table";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
import { chartActiveBarProps, fmt, isMarkingMachine, shiftRangeNote, showsPairs, usesThreeShifts } from "@/lib/formatters";
import { useLang } from "@/lib/i18n";
import type { ReportPayload, WeeklyRow } from "@/lib/schemas";
import { ShiftPanel } from "./ShiftPanel";

export function TrendView({ data }: { data: ReportPayload }) {
  const { lang, t } = useLang();
  const marking = isMarkingMachine(data);
  const hasPairs = showsPairs(data);
  const threeShifts = usesThreeShifts(data);
  const shiftRows = threeShifts ? data.shifts_3 : data.shifts;

  const weekly = useMemo(
    () => data.weekly.map((w) => ({ ...w, shortWeek: w.week.slice(-3) })),
    [data.weekly],
  );

  const weekAvg = useMemo(() => {
    if (!weekly.length) return 0;
    return weekly.reduce((s, r) => s + r.pieces, 0) / weekly.length;
  }, [weekly]);

  const weekColumns = useMemo<ColumnDef<WeeklyRow, unknown>[]>(() => {
    const cols: ColumnDef<WeeklyRow, unknown>[] = [
      { accessorKey: "week", header: t("Tuần", "Week") },
      {
        accessorKey: "active_days",
        header: t("Ngày", "Days"),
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
    if (hasPairs) {
      cols.push({
        accessorKey: "pairs",
        header: t("Đôi", "Pairs"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>(), 1),
      });
    }
    cols.push({
      accessorKey: "cut_h",
      header: marking ? t("Giờ phun", "Run Time (h)") : t("Giờ chạy (h)", "Run Time (h)"),
      meta: { align: "right" },
      cell: ({ getValue }) => fmt(getValue<number>(), 1),
    });
    if (hasPairs) {
      cols.push({
        accessorKey: "pairs_per_cut_h",
        header: t("Đôi/giờ", "Pairs/h"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number | null | undefined>(), 1),
      });
    }
    return cols;
  }, [hasPairs, marking, t]);

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
      <ShiftPanel
        shifts={shiftRows}
        marking={marking}
        showPairs={hasPairs}
        note={shiftRangeNote(data, lang)}
      />

      <Card id="weekPanel">
        <CardHeader>
          <CardTitle>{t("Xu hướng tuần", "Weekly Output Trend")}</CardTitle>
          <CardDescription>{t("Theo tuần ISO", "By ISO Week")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {weekly.length > 0 ? (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={weekly} margin={{ top: 10, right: 16, left: 4, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="shortWeek" tick={{ fontSize: 11, fill: "#475569" }} />
                  <YAxis
                    tick={{ fontSize: 11, fill: "#475569" }}
                    tickFormatter={(v: number) => fmt(v)}
                  />
                  <Tooltip
                    cursor={false}
                    labelFormatter={(_, payload) =>
                      payload?.[0]?.payload?.week
                        ? `${t("Tuần", "Week")} ${payload[0].payload.week}`
                        : ""
                    }
                    formatter={(value) => [
                      fmt(Number(value)),
                      marking ? t("Sản phẩm", "Units") : t("Chi tiết", "Pieces"),
                    ]}
                    contentStyle={{ fontSize: "12px", borderRadius: "6px" }}
                  />
                  <ReferenceLine
                    y={weekAvg}
                    stroke="#d97706"
                    strokeDasharray="4 4"
                    label={{
                      value: `${t("TB", "Avg")} ${fmt(weekAvg)}`,
                      position: "insideTopRight",
                      fill: "#b45309",
                      fontSize: 11,
                    }}
                  />
                  <Bar
                    dataKey="pieces"
                    fill="#3b82f6"
                    radius={[4, 4, 0, 0]}
                    maxBarSize={40}
                    activeBar={chartActiveBarProps("#3b82f6")}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="py-4 text-center text-xs text-[#475569]">
              {t("Chưa có dữ liệu biểu đồ.", "No chart data available.")}
            </p>
          )}

          <DataTable columns={weekColumns} data={data.weekly} ariaLabel={t("Xu hướng tuần", "Weekly Output Trend")} />
        </CardContent>
      </Card>
    </div>
  );
}
