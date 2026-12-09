"use client";

import { useMemo } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
import { fmt, fmtPct, isMarkingMachine, showsPairs } from "@/lib/formatters";
import { useLang } from "@/lib/i18n";
import type { ModelRow, ReportPayload } from "@/lib/schemas";

const SHARE_COLORS = [
  "#1e40af",
  "#2563eb",
  "#3b82f6",
  "#60a5fa",
  "#0284c7",
  "#0ea5e9",
  "#d97706",
  "#64748b",
];

export function ModelView({ data }: { data: ReportPayload }) {
  const { t } = useLang();
  const marking = isMarkingMachine(data);
  const hasPairs = showsPairs(data);
  const models = data.models;
  const top8 = models.slice(0, 8);
  const totalPieces = models.reduce((sum, m) => sum + m.pieces, 0);
  const shownPieces = top8.reduce((sum, m) => sum + m.pieces, 0);
  const otherPieces = Math.max(0, totalPieces - shownPieces);
  const otherPct = totalPieces > 0 ? (otherPieces / totalPieces) * 100 : 0;

  const columns = useMemo<ColumnDef<ModelRow, unknown>[]>(() => {
    const cols: ColumnDef<ModelRow, unknown>[] = [
      {
        accessorKey: "model",
        header: marking ? t("Sản phẩm", "Product") : t("Mã hàng", "Model"),
        cell: ({ row }) => {
          const pct = Math.min(row.original.share_pct, 100);
          return (
            <div className="flex items-center gap-2">
              <div className="h-2 w-14 shrink-0 overflow-hidden rounded-full bg-[#e9eef6]">
                <div
                  className="h-full rounded-full bg-[#1e40af]"
                  style={{ width: `${pct.toFixed(1)}%` }}
                />
              </div>
              <span className="font-medium text-[#0f172a]">{row.original.model}</span>
            </div>
          );
        },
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
      cols.push({
        accessorKey: "pairs",
        header: t("Đôi", "Pairs"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>(), 1),
      });
    }
    cols.push(
      {
        accessorKey: "share_pct",
        header: t("Tỷ trọng", "Mix Share"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmtPct(getValue<number>()),
      },
      {
        accessorKey: "cut_h",
        header: marking ? t("Giờ phun", "Run Time (h)") : t("Giờ chạy (h)", "Run Time (h)"),
        meta: { align: "right" },
        cell: ({ getValue }) => fmt(getValue<number>(), 1),
      },
    );
    return cols;
  }, [hasPairs, marking, t]);

  const title = marking ? t("Cơ cấu sản phẩm", "Product Mix") : t("Cơ cấu mã hàng", "Model Mix");

  return (
    <Card id="modelPanel">
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>
          {fmt(models.length)} {marking ? t("sản phẩm", "products") : t("mã", "models")},{" "}
          {t(`hiển thị ${Math.min(models.length, 8)} đầu`, `top ${Math.min(models.length, 8)} shown`)}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {totalPieces > 0 ? (
          <div className="space-y-3 rounded-md border border-[#e2e8f0] bg-[#f8fafc] p-3">
            <div
              className="flex h-4 w-full overflow-hidden rounded-full bg-[#e2e8f0]"
              role="img"
              aria-label={`Cơ cấu ${top8.length} ${marking ? "sản phẩm" : "mã hàng"}`}
            >
              {top8.map((row, idx) => (
                <div
                  key={row.model}
                  style={{
                    width: `${(row.pieces / totalPieces) * 100}%`,
                    backgroundColor: SHARE_COLORS[idx % SHARE_COLORS.length],
                  }}
                  title={`${row.model}: ${fmtPct(row.share_pct)} (${fmt(row.pieces)})`}
                />
              ))}
              {otherPct > 0 ? (
                <div
                  style={{ width: `${otherPct}%`, backgroundColor: "#cbd5e1" }}
                  title={`Khác: ${fmtPct(otherPct)} (${fmt(otherPieces)})`}
                />
              ) : null}
            </div>

            <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2 lg:grid-cols-3">
              {top8.map((row, idx) => (
                <div
                  key={row.model}
                  className="flex items-center justify-between gap-2 rounded bg-white px-2.5 py-1 text-xs"
                >
                  <div className="flex min-w-0 items-center gap-2">
                    <span
                      className="h-2.5 w-2.5 shrink-0 rounded-xs"
                      style={{ backgroundColor: SHARE_COLORS[idx % SHARE_COLORS.length] }}
                      aria-hidden="true"
                    />
                    <span className="truncate font-medium text-[#0f172a]">{row.model}</span>
                  </div>
                  <span className="shrink-0 font-mono tabular-nums text-[#475569]">
                    {fmtPct(row.share_pct)} · {fmt(row.pieces)}
                  </span>
                </div>
              ))}
              {otherPct > 0 ? (
                <div className="flex items-center justify-between gap-2 rounded bg-white px-2.5 py-1 text-xs">
                  <div className="flex items-center gap-2">
                    <span className="h-2.5 w-2.5 shrink-0 rounded-xs bg-[#cbd5e1]" aria-hidden="true" />
                    <span className="font-medium text-[#475569]">{t("Khác", "Others")}</span>
                  </div>
                  <span className="font-mono tabular-nums text-[#475569]">
                    {fmtPct(otherPct)} · {fmt(otherPieces)}
                  </span>
                </div>
              ) : null}
            </div>
          </div>
        ) : (
          <p className="py-4 text-center text-xs text-[#475569]">Chưa có dữ liệu mã hàng.</p>
        )}

        <DataTable columns={columns} data={models} ariaLabel={title} />
      </CardContent>
    </Card>
  );
}
