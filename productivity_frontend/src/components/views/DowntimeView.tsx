"use client";

import { useMemo } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ColumnDef } from "@tanstack/react-table";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
import { fmt, formatDuration, isMarkingMachine } from "@/lib/formatters";
import type { GapRow, ReportPayload } from "@/lib/schemas";

interface DowntimeViewProps {
  data: ReportPayload;
  hourDay: string;
  gapScope: "day" | "range";
  onSelectDay: (day: string) => void;
  onSelectRange: () => void;
}

export function DowntimeView({
  data,
  hourDay,
  gapScope,
  onSelectDay,
  onSelectRange,
}: DowntimeViewProps) {
  const marking = isMarkingMachine(data);
  const days = useMemo(
    () => Object.keys(data.daily_hours || {}).sort().reverse(),
    [data.daily_hours],
  );
  const activeDay = days.includes(hourDay) ? hourDay : (days[0] ?? "");
  const useRange = gapScope === "range";

  const gaps = useMemo(() => {
    if (useRange) {
      return Object.values(data.gaps_by_day || {})
        .flat()
        .sort((a, b) => String(b.start_at || "").localeCompare(String(a.start_at || "")));
    }
    return (data.gaps_by_day || {})[activeDay] || [];
  }, [activeDay, data.gaps_by_day, useRange]);

  const totalSeconds = gaps.reduce((s, r) => s + (Number(r.seconds) || 0), 0);
  const changeovers = gaps.filter((r) => r.changeover).length;

  const top10Chart = useMemo(() => {
    const source = useRange
      ? [...gaps].sort((a, b) => (Number(b.seconds) || 0) - (Number(a.seconds) || 0))
      : gaps;
    return source.slice(0, 10).map((row) => {
      const startStr = String(row.start_at || "");
      const endStr = String(row.end_at || "");
      const sameDay = startStr.slice(0, 10) === endStr.slice(0, 10);
      const startLabel = useRange ? startStr.slice(5, 16) : startStr.slice(11, 16);
      const endLabel = useRange && !sameDay ? endStr.slice(5, 16) : endStr.slice(11, 16);
      return {
        label: `${startLabel} → ${endLabel}`,
        minutes: row.minutes,
        detail: `${row.start_at} → ${row.end_at} · ${formatDuration(row.seconds)}`,
      };
    });
  }, [gaps, useRange]);

  const columns = useMemo<ColumnDef<GapRow, unknown>[]>(
    () => [
      {
        accessorKey: "start_at",
        header: "Bắt đầu",
        meta: { align: "right" },
      },
      {
        accessorKey: "end_at",
        header: "Kết thúc",
        meta: { align: "right" },
      },
      {
        accessorKey: "seconds",
        header: "Thời lượng",
        meta: { align: "right" },
        cell: ({ getValue }) => formatDuration(getValue<number>()),
      },
      { accessorKey: "prev_model", header: "Trước" },
      { accessorKey: "next_model", header: "Sau" },
      {
        accessorKey: "changeover",
        header: "Loại",
        cell: ({ getValue }) =>
          getValue<boolean>() ? (
            <Badge variant="amber">{marking ? "Đổi sản phẩm" : "Đổi mã"}</Badge>
          ) : (
            <Badge variant="secondary">{marking ? "Cùng sản phẩm" : "Cùng mã"}</Badge>
          ),
      },
    ],
    [marking],
  );

  return (
    <Card id="stopPanel">
      <CardHeader>
        <div>
          <CardTitle>Dừng máy</CardTitle>
          <CardDescription>
            Theo ngày, từ 3 phút · {fmt(gaps.length)} lần dừng, {formatDuration(totalSeconds)}
            {!marking ? `, ${fmt(changeovers)} đổi mã` : ""}
          </CardDescription>
        </div>
        {days.length > 0 ? (
          <select
            id="stopDay"
            aria-label="Chọn ngày dừng máy"
            value={useRange ? "" : activeDay}
            onChange={(e) => {
              if (!e.target.value) onSelectRange();
              else onSelectDay(e.target.value);
            }}
            className="h-8 rounded-md border border-[#e2e8f0] bg-white px-2.5 text-xs font-mono text-[#0f172a] focus:border-[#1e40af] focus:outline-none"
          >
            <option value="">Tất cả ngày ({days.length})</option>
            {days.map((day) => (
              <option key={day} value={day}>
                {day}
              </option>
            ))}
          </select>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">
        {gaps.length > 0 ? (
          <>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={top10Chart}
                  layout="vertical"
                  margin={{ top: 6, right: 24, left: 10, bottom: 6 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                  <XAxis type="number" tick={{ fontSize: 11, fill: "#475569" }} unit="p" />
                  <YAxis
                    type="category"
                    dataKey="label"
                    width={145}
                    tick={{ fontSize: 11, fill: "#475569" }}
                  />
                  <Tooltip
                    formatter={(value) => [`${fmt(Number(value))} phút`, "Thời lượng"]}
                    labelFormatter={(_, payload) => payload?.[0]?.payload?.detail || ""}
                    contentStyle={{ fontSize: "12px", borderRadius: "6px" }}
                  />
                  <Bar dataKey="minutes" fill="#d97706" radius={[0, 4, 4, 0]} maxBarSize={20} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <DataTable
              columns={columns}
              data={gaps}
              ariaLabel="Dừng máy theo ngày"
            />
          </>
        ) : (
          <p className="py-6 text-center text-xs text-[#475569]">
            {useRange
              ? "Không có lần dừng ≥ 3 phút trong khoảng ngày đã lọc."
              : "Không có lần dừng ≥ 3 phút trong ngày này."}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
