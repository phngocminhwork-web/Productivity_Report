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
import { fmt, isMarkingMachine, shiftRangeNote, usesThreeShifts } from "@/lib/formatters";
import type { ReportPayload, WeeklyRow } from "@/lib/schemas";
import { ShiftPanel } from "./ShiftPanel";

export function TrendView({ data }: { data: ReportPayload }) {
  const marking = isMarkingMachine(data);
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
      { accessorKey: "week", header: "Tuần" },
      {
        accessorKey: "active_days",
        header: "Ngày",
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>()),
      },
      {
        accessorKey: "pieces",
        header: marking ? "Sản phẩm" : "Chi tiết",
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>()),
      },
    ];
    if (!marking) {
      cols.push({
        accessorKey: "pairs",
        header: "Pairs",
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>(), 1),
      });
    }
    cols.push({
      accessorKey: "cut_h",
      header: marking ? "Giờ phun" : "Cắt h",
      meta: { align: "right" },
      cell: ({ getValue }) => fmt(getValue<number>(), 1),
    });
    if (!marking) {
      cols.push({
        accessorKey: "pairs_per_cut_h",
        header: "Pairs/h",
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number | null | undefined>(), 1),
      });
    }
    return cols;
  }, [marking]);

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
      <ShiftPanel
        shifts={shiftRows}
        marking={marking}
        note={shiftRangeNote(data)}
      />

      <Card id="weekPanel">
        <CardHeader>
          <CardTitle>Xu hướng tuần</CardTitle>
          <CardDescription>Theo tuần ISO</CardDescription>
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
                    labelFormatter={(_, payload) =>
                      payload?.[0]?.payload?.week
                        ? `Tuần ${payload[0].payload.week}`
                        : ""
                    }
                    formatter={(value) => [
                      fmt(Number(value)),
                      marking ? "Sản phẩm" : "Chi tiết",
                    ]}
                    contentStyle={{ fontSize: "12px", borderRadius: "6px" }}
                  />
                  <ReferenceLine
                    y={weekAvg}
                    stroke="#d97706"
                    strokeDasharray="4 4"
                    label={{
                      value: `TB ${fmt(weekAvg)}`,
                      position: "insideTopRight",
                      fill: "#b45309",
                      fontSize: 11,
                    }}
                  />
                  <Bar dataKey="pieces" fill="#3b82f6" radius={[4, 4, 0, 0]} maxBarSize={40} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="py-4 text-center text-xs text-[#475569]">Chưa có dữ liệu biểu đồ.</p>
          )}

          <DataTable columns={weekColumns} data={data.weekly} ariaLabel="Xu hướng tuần" />
        </CardContent>
      </Card>
    </div>
  );
}
