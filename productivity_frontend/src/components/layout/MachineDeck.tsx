"use client";

import { useState } from "react";
import { useLang } from "@/lib/i18n";
import type { MachineItem } from "@/lib/schemas";
import { cn } from "@/lib/utils";

interface MachineDeckProps {
  machines: MachineItem[];
  activeMachine: string;
  onSelectMachine: (id: string) => void;
}

export function MachineDeck({
  machines,
  activeMachine,
  onSelectMachine,
}: MachineDeckProps) {
  const { t } = useLang();
  const [showEmpty, setShowEmpty] = useState(true);

  if (!machines.length) return null;

  const visibleMachines = showEmpty
    ? machines
    : machines.filter((m) => m.status === "live" || m.id === activeMachine);

  const groups = new Map<string, MachineItem[]>();
  for (const item of visibleMachines) {
    const groupKey = item.group.startsWith("Cắt") ? "Cắt" : item.group;
    const list = groups.get(groupKey) ?? [];
    list.push(item);
    groups.set(groupKey, list);
  }

  const liveCount = machines.filter((m) => m.status === "live").length;

  return (
    <section
      id="machineDeck"
      aria-label="Chọn máy"
      className="no-print rounded-xl border border-[#e2e8f0]/90 bg-white px-4 py-3 shadow-[0_1px_3px_rgba(15,23,42,0.05),0_6px_18px_-8px_rgba(37,99,235,0.08)] dark:border-[#1f2937] dark:bg-[#111827] dark:shadow-[0_1px_3px_rgba(0,0,0,0.4)]"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs">
          <span className="font-semibold text-[#1e3a8a] dark:text-[#60a5fa]">{t("Danh sách máy", "Workstations")}</span>
          <span className="rounded-full bg-[#eff6ff] px-2 py-0.5 text-[11px] font-medium text-[#1e40af] dark:bg-blue-500/15 dark:text-blue-300 tabular-nums">
            <span className="font-mono">{liveCount}/{machines.length}</span> {t("đang kết nối", "online")}
          </span>
        </div>
        <label className="inline-flex items-center gap-1.5 text-xs text-[#475569] dark:text-[#94a3b8] cursor-pointer">
          <input
            type="checkbox"
            checked={showEmpty}
            onChange={(e) => setShowEmpty(e.target.checked)}
            className="h-3.5 w-3.5 rounded border-[#cbd5e1] text-[#1e40af] focus:ring-[#1e40af] dark:border-[#334155] dark:bg-[#1e293b]"
          />
          <span>{t("Hiện máy chưa có dữ liệu", "Show idle machines")}</span>
        </label>
      </div>

      <div className="mt-2.5 flex flex-col gap-2 border-t border-[#e2e8f0] pt-2.5 dark:border-[#1f2937]">
        {[...groups.entries()].map(([group, items]) => {
          const renderMachineButton = (item: MachineItem) => {
            const active = item.id === activeMachine;
            const empty = item.status === "empty";
            return (
              <button
                key={item.id}
                type="button"
                data-machine={item.id}
                aria-pressed={active}
                onClick={() => onSelectMachine(item.id)}
                title={`${item.name} · ${item.source} (${
                  empty ? "Chưa có WorkLog" : "Worklog trực tiếp"
                })`}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1e40af]",
                  active
                    ? "border-[#1e40af] bg-[#1e40af] text-white shadow-xs dark:border-[#3b82f6] dark:bg-[#3b82f6]"
                    : empty
                      ? "border-[#e2e8f0] bg-[#f8fafc] text-[#64748b] hover:border-[#cbd5e1] dark:border-[#1f2937] dark:bg-[#1e293b]/70 dark:text-[#94a3b8] dark:hover:border-[#334155]"
                      : "border-[#dbeafe] bg-[#f8fafc] text-[#0f172a] hover:border-[#3b82f6] hover:bg-[#eff6ff] dark:border-[#334155] dark:bg-[#1e293b] dark:text-[#f1f5f9] dark:hover:border-[#60a5fa] dark:hover:bg-blue-500/15",
                )}
              >
                <span
                  className={cn(
                    "h-1.5 w-1.5 rounded-full",
                    active
                      ? "bg-white"
                      : empty
                        ? "bg-[#cbd5e1] dark:bg-slate-600"
                        : "bg-[#16a34a] dark:bg-emerald-400",
                  )}
                  aria-hidden="true"
                />
                <span>{item.name}</span>
              </button>
            );
          };

          const emItems = group === "Cắt" ? items.filter((m) => m.id.startsWith("EM_")) : [];
          const atomItems = group === "Cắt" ? items.filter((m) => m.id.startsWith("ATOM_")) : [];
          const otherItems =
            group === "Cắt"
              ? items.filter((m) => !m.id.startsWith("EM_") && !m.id.startsWith("ATOM_"))
              : items;
          const rows =
            group === "Cắt"
              ? [emItems, atomItems, otherItems].filter((row) => row.length > 0)
              : [items];

          return (
            <div key={group} className="flex flex-col gap-1.5 sm:flex-row sm:items-start">
              <span className="w-28 shrink-0 pt-1 text-[11px] font-semibold uppercase tracking-wider text-[#475569] dark:text-[#94a3b8]">
                {group}
              </span>
              <div className="flex flex-col gap-1.5">
                {rows.map((row, rowIndex) => (
                  <div key={rowIndex} className="flex flex-wrap gap-1.5">
                    {row.map(renderMachineButton)}
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
