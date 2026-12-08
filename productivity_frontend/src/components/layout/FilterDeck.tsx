"use client";

import { Download, Printer, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useLang } from "@/lib/i18n";
import type { MachineItem, WindowKey } from "@/lib/schemas";

interface FilterDeckProps {
  machines: MachineItem[];
  machine: string;
  start: string;
  end: string;
  windowKey: WindowKey;
  onMachineChange: (machine: string) => void;
  onStartChange: (start: string) => void;
  onEndChange: (end: string) => void;
  onWindowChange: (windowKey: WindowKey) => void;
  onApply: () => void;
  onExportCsv: () => void;
  isFetching?: boolean;
  hideMachineSelect?: boolean;
}

export function FilterDeck({
  machines,
  machine,
  start,
  end,
  windowKey,
  onMachineChange,
  onStartChange,
  onEndChange,
  onWindowChange,
  onApply,
  onExportCsv,
  isFetching,
  hideMachineSelect = false,
}: FilterDeckProps) {
  const { t } = useLang();
  const groups = new Map<string, MachineItem[]>();
  for (const item of machines) {
    const list = groups.get(item.group) ?? [];
    list.push(item);
    groups.set(item.group, list);
  }

  return (
    <section
      aria-label="Bộ lọc báo cáo"
      className="no-print rounded-xl border border-[#e2e8f0]/90 bg-white px-3.5 py-2.5 shadow-[0_1px_3px_rgba(15,23,42,0.05),0_6px_18px_-8px_rgba(37,99,235,0.08)] dark:border-[#1f2937] dark:bg-[#111827] dark:shadow-[0_1px_3px_rgba(0,0,0,0.4)]"
    >
      <div className="flex flex-col gap-2.5 xl:flex-row xl:items-end xl:justify-between">
        <div className="flex items-center gap-2">
          <h1 className="text-base font-bold tracking-tight text-[#0f172a] dark:text-[#f1f5f9]">
            {t("Bộ lọc", "Filters")}
          </h1>
          <span className="rounded bg-[#f1f5f9] px-1.5 py-0.5 text-[11px] font-medium text-[#64748b] dark:bg-[#1e293b] dark:text-[#94a3b8]">
            07:10→07:10
          </span>
        </div>

        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 md:flex md:flex-wrap md:items-end">
          {!hideMachineSelect ? (
            <label className="flex flex-col gap-0.5 text-[11px] font-medium text-[#475569] dark:text-[#94a3b8]">
              <span>{t("Máy", "Machine")}</span>
              <select
                id="machineSelect"
                value={machine}
                onChange={(e) => onMachineChange(e.target.value)}
                className="h-8 rounded-md border border-[#e2e8f0] bg-white px-2 text-xs text-[#0f172a] focus:border-[#1e40af] focus:outline-none focus:ring-2 focus:ring-[#1e40af]/20 dark:border-[#334155] dark:bg-[#1e293b] dark:text-[#f1f5f9]"
              >
                {[...groups.entries()].map(([group, items]) => (
                  <optgroup key={group} label={group}>
                    {items.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.name}
                      </option>
                    ))}
                  </optgroup>
                ))}
              </select>
            </label>
          ) : null}

          <label className="flex flex-col gap-0.5 text-[11px] font-medium text-[#475569] dark:text-[#94a3b8]">
            <span>{t("Từ ngày", "From")}</span>
            <input
              id="startDate"
              type="date"
              value={start}
              onChange={(e) => onStartChange(e.target.value)}
              className="h-8 rounded-md border border-[#e2e8f0] bg-white px-2 text-xs text-[#0f172a] focus:border-[#1e40af] focus:outline-none focus:ring-2 focus:ring-[#1e40af]/20 dark:border-[#334155] dark:bg-[#1e293b] dark:text-[#f1f5f9]"
            />
          </label>

          <label className="flex flex-col gap-0.5 text-[11px] font-medium text-[#475569] dark:text-[#94a3b8]">
            <span>{t("Đến ngày", "To")}</span>
            <input
              id="endDate"
              type="date"
              value={end}
              onChange={(e) => onEndChange(e.target.value)}
              className="h-8 rounded-md border border-[#e2e8f0] bg-white px-2 text-xs text-[#0f172a] focus:border-[#1e40af] focus:outline-none focus:ring-2 focus:ring-[#1e40af]/20 dark:border-[#334155] dark:bg-[#1e293b] dark:text-[#f1f5f9]"
            />
          </label>

          <label className="flex flex-col gap-0.5 text-[11px] font-medium text-[#475569] dark:text-[#94a3b8]">
            <span>{t("Phạm vi", "Shift Scope")}</span>
            <select
              id="windowSelect"
              value={windowKey}
              onChange={(e) => onWindowChange(e.target.value as WindowKey)}
              className="h-8 rounded-md border border-[#e2e8f0] bg-white px-2 text-xs text-[#0f172a] focus:border-[#1e40af] focus:outline-none focus:ring-2 focus:ring-[#1e40af]/20 dark:border-[#334155] dark:bg-[#1e293b] dark:text-[#f1f5f9]"
            >
              <option value="full">{t("3 ca", "3 Shifts")}</option>
              <option value="two_shifts">{t("2 ca", "2 Shifts")}</option>
              <option value="admin">{t("Hành chính 07:10–16:10", "Day Shift 07:10–16:10")}</option>
            </select>
          </label>

          <div className="flex flex-wrap items-center gap-1.5">
            <Button
              id="applyBtn"
              type="button"
              size="sm"
              onClick={onApply}
              disabled={isFetching}
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${isFetching ? "animate-spin" : ""}`}
                aria-hidden="true"
              />
              {t("Áp dụng", "Apply")}
            </Button>
            <Button
              id="exportCsvBtn"
              type="button"
              size="icon"
              variant="outline"
              onClick={onExportCsv}
              className="h-8 w-8"
              aria-label={t("Xuất CSV", "Export CSV")}
              title={t("Tải xuống báo cáo ca (bao_cao_ca.csv)", "Download shift report (bao_cao_ca.csv)")}
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
            <Button
              id="printBtn"
              type="button"
              size="icon"
              variant="outline"
              onClick={() => window.print()}
              className="h-8 w-8"
              aria-label={t("In / PDF", "Print / PDF")}
              title={t("In / PDF", "Print / PDF")}
            >
              <Printer className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </div>
        </div>
      </div>
    </section>
  );
}
