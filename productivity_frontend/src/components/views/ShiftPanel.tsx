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
import { chartActiveBarProps, fmt } from "@/lib/formatters";
import { useLang } from "@/lib/i18n";
import type { ShiftSummaryRow } from "@/lib/schemas";

interface ShiftPanelProps {
  shifts: ShiftSummaryRow[];
  marking: boolean;
  showPairs?: boolean;
  title?: string;
  note?: string;
  id?: string;
}

export function ShiftPanel({
  shifts,
  marking,
  showPairs,
  title,
  note,
  id = "shiftPanel",
}: ShiftPanelProps) {
  const hasPairs = showPairs ?? !marking;
  const { t } = useLang();
  const panelTitle = title || t("Sản lượng theo ca", "Output by Shift");
  const panelNote = note || t("Ngày và đêm", "Day & Night");
  const avg = useMemo(() => {
    if (!shifts.length) return 0;
    return shifts.reduce((sum, r) => sum + r.pieces, 0) / shifts.length;
  }, [shifts]);

  const columns = useMemo<ColumnDef<ShiftSummaryRow, unknown>[]>(() => {
    const base: ColumnDef<ShiftSummaryRow, unknown>[] = [
      { accessorKey: "shift", header: t("Ca", "Shift") },
      {
        accessorKey: "active_days",
        header: t("Ngày", "Days"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>()),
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
    if (hasPairs) {
      base.push({
        accessorKey: "pairs",
        header: t("Đôi", "Pairs"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>(), 1),
      });
    }
    base.push({
      accessorKey: "cut_h",
      header: marking ? t("Giờ phun", "Run Time (h)") : t("Giờ chạy (h)", "Run Time (h)"),
      meta: { align: "right" },
      cell: ({ getValue }) => fmt(getValue<number>(), 1),
    });
    return base;
  }, [hasPairs, marking, t]);

  return (
    <Card id={id}>
      <CardHeader>
        <CardTitle>{panelTitle}</CardTitle>
        <CardDescription>{panelNote}</CardDescription>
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
                  cursor={false}
                  formatter={(value) => [
                    fmt(Number(value)),
                    marking ? t("Sản phẩm", "Units") : t("Chi tiết", "Pieces"),
                  ]}
                  contentStyle={{ fontSize: "12px", borderRadius: "6px" }}
                />
                <ReferenceLine
                  y={avg}
                  stroke="#d97706"
                  strokeDasharray="4 4"
                  label={{
                    value: `${t("TB", "Avg")} ${fmt(avg)}`,
                    position: "insideTopRight",
                    fill: "#b45309",
                    fontSize: 11,
                  }}
                />
                <Bar
                  dataKey="pieces"
                  fill="#1e40af"
                  radius={[4, 4, 0, 0]}
                  maxBarSize={48}
                  activeBar={chartActiveBarProps("#1e40af")}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p className="py-4 text-center text-xs text-[#475569]">
            {t("Chưa có dữ liệu biểu đồ.", "No chart data available.")}
          </p>
        )}

        <DataTable columns={columns} data={shifts} ariaLabel={panelTitle} />
      </CardContent>
    </Card>
  );
}
