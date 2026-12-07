"use client";

import { Download, Printer, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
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
}: FilterDeckProps) {
  const groups = new Map<string, MachineItem[]>();
  for (const item of machines) {
    const list = groups.get(item.group) ?? [];
    list.push(item);
    groups.set(item.group, list);
  }

  return (
    <section
      aria-label="Bộ lọc báo cáo"
      className="no-print rounded-lg border border-[#dbeafe] bg-white px-4 py-3 shadow-xs"
    >
      <div className="flex flex-col gap-3 xl:flex-row xl:items-end xl:justify-between">
        <div>
          <h1 className="text-lg font-bold tracking-tight text-[#0f172a]">
            Báo cáo năng suất
          </h1>
          <p className="text-xs text-[#475569]">
            Ngày sản xuất tính 07:10→07:10. Sản lượng, giờ xử lý thực, cơ cấu sản phẩm và dừng máy đọc trực tiếp qua API JSON.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 md:flex md:flex-wrap md:items-end">
          <label className="flex flex-col gap-1 text-xs font-medium text-[#475569]">
            <span>Máy</span>
            <select
              id="machineSelect"
              value={machine}
              onChange={(e) => onMachineChange(e.target.value)}
              className="h-9 rounded-md border border-[#e2e8f0] bg-white px-2.5 text-sm text-[#0f172a] focus:border-[#1e40af] focus:outline-none focus:ring-2 focus:ring-[#1e40af]/20"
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

          <label className="flex flex-col gap-1 text-xs font-medium text-[#475569]">
            <span>Từ ngày</span>
            <input
              id="startDate"
              type="date"
              value={start}
              onChange={(e) => onStartChange(e.target.value)}
              className="h-9 rounded-md border border-[#e2e8f0] bg-white px-2.5 text-sm text-[#0f172a] focus:border-[#1e40af] focus:outline-none focus:ring-2 focus:ring-[#1e40af]/20"
            />
          </label>

          <label className="flex flex-col gap-1 text-xs font-medium text-[#475569]">
            <span>Đến ngày</span>
            <input
              id="endDate"
              type="date"
              value={end}
              onChange={(e) => onEndChange(e.target.value)}
              className="h-9 rounded-md border border-[#e2e8f0] bg-white px-2.5 text-sm text-[#0f172a] focus:border-[#1e40af] focus:outline-none focus:ring-2 focus:ring-[#1e40af]/20"
            />
          </label>

          <label className="flex flex-col gap-1 text-xs font-medium text-[#475569]">
            <span>Phạm vi</span>
            <select
              id="windowSelect"
              value={windowKey}
              onChange={(e) => onWindowChange(e.target.value as WindowKey)}
              className="h-9 rounded-md border border-[#e2e8f0] bg-white px-2.5 text-sm text-[#0f172a] focus:border-[#1e40af] focus:outline-none focus:ring-2 focus:ring-[#1e40af]/20"
            >
              <option value="full">3 ca</option>
              <option value="two_shifts">2 ca</option>
              <option value="admin">Hành chính 07:10–16:10</option>
            </select>
          </label>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              id="applyBtn"
              type="button"
              onClick={onApply}
              disabled={isFetching}
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${isFetching ? "animate-spin" : ""}`}
                aria-hidden="true"
              />
              Áp dụng
            </Button>
            <Button
              id="exportCsvBtn"
              type="button"
              variant="outline"
              onClick={onExportCsv}
              title="Tải xuống báo cáo ca (bao_cao_ca.csv)"
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              Xuất CSV
            </Button>
            <Button
              id="printBtn"
              type="button"
              variant="outline"
              onClick={() => window.print()}
            >
              <Printer className="h-3.5 w-3.5" aria-hidden="true" />
              In / PDF
            </Button>
          </div>
        </div>
      </div>
    </section>
  );
}
