"use client";

import { useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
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
  const [collapsed, setCollapsed] = useState(false);

  if (!machines.length) return null;

  const visibleMachines = showEmpty
    ? machines
    : machines.filter((m) => m.status === "live" || m.id === activeMachine);

  const groups = new Map<string, MachineItem[]>();
  for (const item of visibleMachines) {
    const list = groups.get(item.group) ?? [];
    list.push(item);
    groups.set(item.group, list);
  }

  const liveCount = machines.filter((m) => m.status === "live").length;

  return (
    <section
      id="machineDeck"
      aria-label="Chọn máy"
      className="no-print rounded-xl border border-[#e2e8f0]/90 bg-white px-4 py-3 shadow-[0_1px_3px_rgba(15,23,42,0.05),0_6px_18px_-8px_rgba(37,99,235,0.08)]"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs">
          <span className="font-semibold text-[#1e3a8a]">{t("Danh sách máy", "Workstations")}</span>
          <span className="rounded bg-[#eff6ff] px-1.5 py-0.5 font-mono text-[11px] font-medium text-[#1e40af] tabular-nums">
            {liveCount}/{machines.length} {t("đang kết nối", "online")}
          </span>
        </div>
        <div className="flex items-center gap-3 text-xs">
          <label className="inline-flex items-center gap-1.5 text-[#475569] cursor-pointer">
            <input
              type="checkbox"
              checked={showEmpty}
              onChange={(e) => setShowEmpty(e.target.checked)}
              className="h-3.5 w-3.5 rounded border-[#cbd5e1] text-[#1e40af] focus:ring-[#1e40af]"
            />
            <span>{t("Hiện máy chưa có dữ liệu", "Show idle machines")}</span>
          </label>
          <button
            type="button"
            onClick={() => setCollapsed((v) => !v)}
            className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[#475569] hover:bg-[#f1f5f9] hover:text-[#0f172a] cursor-pointer"
            aria-expanded={!collapsed}
          >
            {collapsed ? (
              <>
                {t("Mở rộng", "Expand")} <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
              </>
            ) : (
              <>
                {t("Thu gọn", "Collapse")} <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
              </>
            )}
          </button>
        </div>
      </div>

      {!collapsed ? (
        <div className="mt-2.5 flex flex-col gap-2 border-t border-[#e2e8f0] pt-2.5">
          {[...groups.entries()].map(([group, items]) => (
            <div key={group} className="flex flex-col gap-1.5 sm:flex-row sm:items-center">
              <span className="w-28 shrink-0 text-[11px] font-semibold uppercase tracking-wider text-[#475569]">
                {group}
              </span>
              <div className="flex flex-wrap gap-1.5">
                {items.map((item) => {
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
                          ? "border-[#1e40af] bg-[#1e40af] text-white shadow-xs"
                          : empty
                            ? "border-[#e2e8f0] bg-[#f8fafc] text-[#64748b] hover:border-[#cbd5e1]"
                            : "border-[#dbeafe] bg-[#f8fafc] text-[#0f172a] hover:border-[#3b82f6] hover:bg-[#eff6ff]",
                      )}
                    >
                      <span
                        className={cn(
                          "h-1.5 w-1.5 rounded-full",
                          active
                            ? "bg-white"
                            : empty
                              ? "bg-[#cbd5e1]"
                              : "bg-[#16a34a]",
                        )}
                        aria-hidden="true"
                      />
                      <span>{item.name}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      ) : null}
    </section>
  );
}
