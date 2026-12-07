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
import { fmt } from "@/lib/formatters";
import type { ShiftSummaryRow } from "@/lib/schemas";

interface ShiftPanelProps {
  shifts: ShiftSummaryRow[];
  marking: boolean;
  title?: string;
  note?: string;
  id?: string;
}

export function ShiftPanel({
  shifts,
  marking,
  title = "Ca sản xuất",
  note = "Ngày và đêm",
  id = "shiftPanel",
}: ShiftPanelProps) {
  const avg = useMemo(() => {
    if (!shifts.length) return 0;
    return shifts.reduce((sum, r) => sum + r.pieces, 0) / shifts.length;
  }, [shifts]);

  const columns = useMemo<ColumnDef<ShiftSummaryRow, unknown>[]>(() => {
    const base: ColumnDef<ShiftSummaryRow, unknown>[] = [
      { accessorKey: "shift", header: "Ca" },
      {
        accessorKey: "active_days",
        header: "Ngày",
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>()),
      },
      {
        accessorKey: "cycles",
        header: marking ? "Lượt phun" : "Lượt cắt",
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
      base.push({
        accessorKey: "pairs",
        header: "Pairs",
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>(), 1),
      });
    }
    base.push({
      accessorKey: "cut_h",
      header: marking ? "Giờ phun" : "Cắt h",
      meta: { align: "right" },
      cell: ({ getValue }) => fmt(getValue<number>(), 1),
    });
    return base;
  }, [marking]);

  return (
    <Card id={id}>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{note}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {shifts.length > 0 ? (
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={shifts} margin={{ top: 10, right: 16, left: 4, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="shift" tick={{ fontSize: 11, fill: "#475569" }} />
                <YAxis
                  tick={{ fontSize: 11, fill: "#475569" }}
                  tickFormatter={(v: number) => fmt(v)}
                />
                <Tooltip
                  formatter={(value) => [
                    fmt(Number(value)),
                    marking ? "Sản phẩm" : "Chi tiết",
                  ]}
                  contentStyle={{ fontSize: "12px", borderRadius: "6px" }}
                />
                <ReferenceLine
                  y={avg}
                  stroke="#d97706"
                  strokeDasharray="4 4"
                  label={{
                    value: `TB ${fmt(avg)}`,
                    position: "insideTopRight",
                    fill: "#b45309",
                    fontSize: 11,
                  }}
                />
                <Bar dataKey="pieces" fill="#1e40af" radius={[4, 4, 0, 0]} maxBarSize={48} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p className="py-4 text-center text-xs text-[#475569]">Chưa có dữ liệu biểu đồ.</p>
        )}

        <DataTable columns={columns} data={shifts} ariaLabel={title} />
      </CardContent>
    </Card>
  );
}
