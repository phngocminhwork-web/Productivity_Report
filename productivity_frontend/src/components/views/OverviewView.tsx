"use client";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { fmt, fmtPct, isMarkingMachine } from "@/lib/formatters";
import { useLang } from "@/lib/i18n";
import type { MachineItem, ReportPayload } from "@/lib/schemas";
import { cn } from "@/lib/utils";

export interface MachineReportEntry {
  machine: MachineItem;
  data?: ReportPayload;
  isLoading?: boolean;
}

interface OverviewViewProps {
  data: ReportPayload;
  activeMachine?: string;
  allMachineReports?: MachineReportEntry[];
  onSelectMachine?: (id: string) => void;
}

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
  const { t } = useLang();
  const entries =
    allMachineReports && allMachineReports.length > 0
      ? allMachineReports
      : fallbackEntries(data);

  const liveEntries = entries.filter((e) => e.machine.status === "live");

  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
      {liveEntries.map(({ machine, data: mData, isLoading }) => {
        const selected = machine.id === activeMachine;
        const marking = machine.process === "marking" || isMarkingMachine(mData);
        const util = Math.min(Math.max(Number(mData?.kpis.cut_util_pct) || 0, 0), 100);
        const stopCount = mData
          ? Object.values(mData.gaps_by_day || {}).reduce((s, g) => s + g.length, 0)
          : 0;
        const topModel = mData?.models?.[0];

        return (
          <Card
            key={machine.id}
            onClick={() => onSelectMachine?.(machine.id)}
            className={cn(
              "transition-colors",
              onSelectMachine && "cursor-pointer hover:border-[#3b82f6]",
              selected && "ring-2 ring-[#2563eb]/40 border-[#2563eb] dark:border-[#3b82f6]",
            )}
          >
            <CardContent className="space-y-2.5 p-3.5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 min-w-0">
                  <span
                    className="h-2 w-2 shrink-0 rounded-full bg-emerald-500"
                    aria-hidden="true"
                  />
                  <span className="truncate text-sm font-bold text-[#0f172a] dark:text-[#f1f5f9]">
                    {machine.name}
                  </span>
                  <Badge variant="secondary" className="text-[10px]">
                    {machine.group}
                  </Badge>
                </div>
                <span className="font-mono text-xs font-semibold text-[#1e40af] tabular-nums dark:text-[#60a5fa]">
                  {mData ? fmtPct(mData.kpis.cut_util_pct) : "—"}
                </span>
              </div>

              {isLoading && !mData ? (
                <div className="space-y-2 py-1">
                  <Skeleton className="h-2 w-full" />
                  <Skeleton className="h-8 w-full" />
                </div>
              ) : (
                <>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#e2e8f0] dark:bg-[#1e293b]">
                    <div
                      className="h-full rounded-full bg-[#2563eb]"
                      style={{ width: `${util.toFixed(1)}%` }}
                    />
                  </div>

                  <div className="grid grid-cols-3 gap-2 pt-0.5 text-xs">
                    <div>
                      <p className="text-[11px] text-[#64748b] dark:text-[#94a3b8]">
                        {marking ? t("Sản phẩm", "Units") : t("Chi tiết", "Pieces")}
                      </p>
                      <p className="font-mono font-semibold text-[#0f172a] tabular-nums dark:text-[#f1f5f9]">
                        {mData ? fmt(mData.kpis.pieces) : "—"}
                      </p>
                    </div>
                    <div>
                      <p className="text-[11px] text-[#64748b] dark:text-[#94a3b8]">
                        {marking ? t("Giờ phun", "Run (h)") : t("Giờ chạy", "Run (h)")}
                      </p>
                      <p className="font-mono font-semibold text-[#0f172a] tabular-nums dark:text-[#f1f5f9]">
                        {mData ? `${fmt(mData.kpis.cut_hours, 1)}h` : "—"}
                      </p>
                    </div>
                    <div>
                      <p className="text-[11px] text-[#64748b] dark:text-[#94a3b8]">
                        {t("Dừng ≥ 3p", "Stops")}
                      </p>
                      <p className="font-mono font-semibold text-[#0f172a] tabular-nums dark:text-[#f1f5f9]">
                        {mData ? fmt(stopCount) : "—"}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center justify-between gap-2 border-t border-[#f1f5f9] pt-2 text-[11px] text-[#64748b] dark:border-[#1f2937] dark:text-[#94a3b8]">
                    <span className="truncate">
                      {topModel
                        ? `${topModel.model} (${fmtPct(topModel.share_pct)})`
                        : t("Chưa có mã hàng", "No model data")}
                    </span>
                    {!marking && mData ? (
                      <span className="shrink-0 font-mono tabular-nums text-[#475569] dark:text-[#cbd5e1]">
                        {fmt(mData.kpis.pairs, 1)} {t("đôi", "pairs")}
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
  );
}
