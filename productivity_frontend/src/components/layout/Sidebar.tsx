"use client";

import { useEffect, useState } from "react";
import {
  CalendarClock,
  LayoutDashboard,
  Menu,
  Package,
  PauseCircle,
  TrendingUp,
  X,
} from "lucide-react";
import { VIEW_ITEMS, type ViewKey } from "@/lib/formatters";
import { cn } from "@/lib/utils";

const VIEW_ICONS: Record<ViewKey, React.ComponentType<{ className?: string }>> = {
  overview: LayoutDashboard,
  trend: TrendingUp,
  model: Package,
  daily: CalendarClock,
  stop: PauseCircle,
};

interface SidebarProps {
  activeView: ViewKey;
  onSelectView: (view: ViewKey) => void;
  apiOk: boolean | null;
}

export function Sidebar({ activeView, onSelectView, apiOk }: SidebarProps) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [clockText, setClockText] = useState("--:--:--");

  useEffect(() => {
    const update = () =>
      setClockText(new Date().toLocaleTimeString("vi-VN", { hour12: false }));
    update();
    const timer = setInterval(update, 1000);
    return () => clearInterval(timer);
  }, []);

  const navContent = (
    <div className="flex h-full flex-col justify-between bg-[#0f172a] px-3 py-4 text-[#f8fafc]">
      <div className="space-y-6">
        <div className="flex items-center justify-between px-2">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-md bg-[#1e40af] font-mono text-xs font-bold tracking-tight text-white">
              P/R
            </span>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-white">
                Productivity
              </p>
              <p className="truncate text-[11px] text-[#94a3b8]">
                EM Data Console
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="rounded-md p-1.5 text-[#94a3b8] hover:bg-[#1e293b] hover:text-white lg:hidden cursor-pointer"
            aria-label="Đóng menu"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <nav aria-label="Điều hướng báo cáo" className="space-y-1">
          {VIEW_ITEMS.map((item) => {
            const Icon = VIEW_ICONS[item.key];
            const active = activeView === item.key;
            return (
              <button
                key={item.key}
                type="button"
                data-view={item.key}
                onClick={() => {
                  onSelectView(item.key);
                  setMobileOpen(false);
                }}
                className={cn(
                  "flex w-full items-center gap-2.5 rounded-md border-l-2 px-3 py-2 text-sm font-medium transition-colors cursor-pointer",
                  active
                    ? "border-[#3b82f6] bg-[#1e293b] text-white shadow-xs"
                    : "border-transparent text-[#cbd5e1] hover:bg-[#1e293b]/70 hover:text-white",
                )}
                aria-current={active ? "page" : undefined}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      <div className="space-y-2 border-t border-[#1e293b] px-2 pt-3 text-xs">
        <div className="flex items-center justify-between">
          <span className="text-[#94a3b8]">Trạng thái API</span>
          <span
            id="apiChip"
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 font-medium",
              apiOk === false
                ? "bg-red-950/70 text-red-300"
                : apiOk === true
                  ? "bg-emerald-950/70 text-emerald-300"
                  : "bg-slate-800 text-slate-300",
            )}
          >
            <span
              className={cn(
                "h-1.5 w-1.5 rounded-full",
                apiOk === false
                  ? "bg-red-400"
                  : apiOk === true
                    ? "bg-emerald-400"
                    : "bg-slate-400",
              )}
              aria-hidden="true"
            />
            {apiOk === false ? "API lỗi" : apiOk === true ? "API live" : "API chờ…"}
          </span>
        </div>
        <div className="flex items-center justify-between text-[#94a3b8]">
          <span>Giờ hệ thống</span>
          <span id="clock" className="font-mono tabular-nums text-[#e2e8f0]">
            {clockText}
          </span>
        </div>
        <p className="text-[11px] text-[#64748b]">Nguồn: Worklog .dat · JSON API</p>
      </div>
    </div>
  );

  return (
    <>
      <header className="no-print sticky top-0 z-30 flex items-center justify-between border-b border-[#1e293b] bg-[#0f172a] px-4 py-2.5 text-white lg:hidden">
        <div className="flex items-center gap-2.5">
          <span className="flex h-7 w-7 items-center justify-center rounded bg-[#1e40af] font-mono text-xs font-bold">
            P/R
          </span>
          <span className="text-sm font-semibold">Productivity // EM Data</span>
        </div>
        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          className="rounded-md p-2 text-[#cbd5e1] hover:bg-[#1e293b] hover:text-white cursor-pointer"
          aria-label="Mở menu điều hướng"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>
      </header>

      {mobileOpen ? (
        <div className="no-print fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/50"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-50 w-64 max-w-[80vw] shrink-0">
            {navContent}
          </aside>
        </div>
      ) : null}

      <aside className="no-print hidden w-60 shrink-0 lg:block">
        <div className="sticky top-0 h-screen">{navContent}</div>
      </aside>
    </>
  );
}
