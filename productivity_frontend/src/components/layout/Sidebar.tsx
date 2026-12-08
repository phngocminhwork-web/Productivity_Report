"use client";

import { useEffect, useState } from "react";
import {
  CalendarClock,
  LayoutDashboard,
  Menu,
  Package,
  PanelLeftClose,
  PauseCircle,
  TrendingUp,
  X,
} from "lucide-react";
import { formatSyncTime, VIEW_ITEMS, type ViewKey } from "@/lib/formatters";
import { useLang } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const VIEW_ICONS: Record<ViewKey, React.ComponentType<{ className?: string }>> = {
  overview: LayoutDashboard,
  trend: TrendingUp,
  model: Package,
  daily: CalendarClock,
  stop: PauseCircle,
};

interface ApiStatusChipProps {
  apiOk: boolean | null;
  syncedAt?: string | null;
  factoryOffline?: boolean;
  id?: string;
}

export function ApiStatusChip({
  apiOk,
  syncedAt,
  factoryOffline = false,
  id = "apiChip",
}: ApiStatusChipProps) {
  const { t } = useLang();
  const syncText = formatSyncTime(syncedAt);
  const isError = apiOk === false || factoryOffline;
  const apiLabel =
    apiOk === false
      ? t("Lỗi", "Error")
      : factoryOffline
        ? `Offline${syncText ? ` · ${syncText}` : ""}`
        : apiOk === true
          ? `Live${syncText ? ` · ${syncText}` : ""}`
          : t("Chờ…", "…");
  const apiTitle = [
    apiOk === false
      ? t("API lỗi", "API Error")
      : factoryOffline
        ? t("Server offline (dự phòng)", "Server offline (fallback)")
        : apiOk === true
          ? "API live"
          : t("API chờ…", "Connecting…"),
    syncedAt ? `${t("Cập nhật lần cuối", "Last updated")}: ${syncedAt}` : "",
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <span
      id={id}
      title={apiTitle}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
        isError
          ? "border-red-200 bg-red-50 text-red-700"
          : apiOk === true
            ? "border-emerald-200 bg-emerald-50 text-emerald-700"
            : "border-slate-200 bg-slate-100 text-slate-600",
      )}
    >
      <span
        className={cn(
          "h-1.5 w-1.5 rounded-full",
          isError
            ? "bg-red-500"
            : apiOk === true
              ? "bg-emerald-500"
              : "bg-slate-400",
        )}
        aria-hidden="true"
      />
      {apiLabel}
    </span>
  );
}

interface SidebarProps {
  activeView: ViewKey;
  onSelectView: (view: ViewKey) => void;
  apiOk: boolean | null;
  syncedAt?: string | null;
  factoryOffline?: boolean;
  desktopHidden?: boolean;
  onToggleDesktop?: () => void;
}

export function Sidebar({
  activeView,
  onSelectView,
  apiOk,
  syncedAt,
  factoryOffline = false,
  desktopHidden = false,
  onToggleDesktop,
}: SidebarProps) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [clockText, setClockText] = useState("--:--:--");
  const { lang, toggleLang, t } = useLang();

  useEffect(() => {
    const update = () =>
      setClockText(new Date().toLocaleTimeString("vi-VN", { hour12: false }));
    update();
    const timer = setInterval(update, 1000);
    return () => clearInterval(timer);
  }, []);

  const navContent = (
    <div className="flex h-full flex-col justify-between border-r border-[#e2e8f0] bg-white px-3 py-4 text-[#0f172a]">
      <div className="space-y-6">
        <div className="flex items-center justify-between px-2">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#2563eb] font-mono text-xs font-bold tracking-tight text-white shadow-xs">
              P/R
            </span>
            <div className="min-w-0">
              <p className="truncate text-sm font-bold tracking-tight text-[#0f172a]">
                Productivity
              </p>
              <p className="truncate text-[11px] text-[#64748b]">
                {t("Hiệu suất máy · LEAN", "Machine OEE · LEAN")}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-1">
            {onToggleDesktop ? (
              <button
                id="sidebarHideBtn"
                type="button"
                onClick={onToggleDesktop}
                className="hidden lg:inline-flex rounded-lg p-1.5 text-[#64748b] hover:bg-[#f1f5f9] hover:text-[#0f172a] cursor-pointer"
                aria-label={t("Ẩn thanh điều hướng", "Hide navigation")}
                title={t("Ẩn thanh điều hướng", "Hide navigation")}
              >
                <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
              </button>
            ) : null}
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              className="rounded-lg p-1.5 text-[#64748b] hover:bg-[#f1f5f9] hover:text-[#0f172a] lg:hidden cursor-pointer"
              aria-label="Đóng menu"
            >
              <X className="h-5 w-5" aria-hidden="true" />
            </button>
          </div>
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
                  "flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors cursor-pointer",
                  active
                    ? "bg-[#eff6ff] text-[#1d4ed8] font-semibold"
                    : "text-[#475569] hover:bg-[#f8fafc] hover:text-[#0f172a]",
                )}
                aria-current={active ? "page" : undefined}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{lang === "en" ? item.labelEn : item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      <div className="space-y-2.5 border-t border-[#f1f5f9] px-2 pt-3 text-xs">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[#64748b]">{t("Ngôn ngữ", "Language")}</span>
          <button
            id="langToggle"
            type="button"
            onClick={toggleLang}
            aria-label={t("Chuyển ngôn ngữ VI/EN", "Switch language VI/EN")}
            className="inline-flex items-center gap-1 rounded-full border border-[#e2e8f0] bg-[#f8fafc] px-2.5 py-0.5 text-[11px] font-semibold text-[#0f172a] hover:border-[#2563eb] cursor-pointer"
          >
            <span className={lang === "vi" ? "text-[#2563eb]" : "text-[#94a3b8]"}>VI</span>
            <span className="text-[#cbd5e1]">/</span>
            <span className={lang === "en" ? "text-[#2563eb]" : "text-[#94a3b8]"}>EN</span>
          </button>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-1.5">
          <span className="shrink-0 text-[#64748b]">{t("Trạng thái API", "API Status")}</span>
          <ApiStatusChip apiOk={apiOk} syncedAt={syncedAt} factoryOffline={factoryOffline} />
        </div>
        <div className="flex items-center justify-between text-[#64748b]">
          <span>{t("Giờ hệ thống", "System Time")}</span>
          <span id="clock" className="font-mono tabular-nums text-[#0f172a]">
            {clockText}
          </span>
        </div>
        <p className="text-[11px] text-[#94a3b8]">{t("Nguồn: Dữ liệu máy (Worklog / DB)", "Source: Machine Worklog / DB")}</p>
      </div>
    </div>
  );

  return (
    <>
      <header className="no-print sticky top-0 z-30 flex items-center justify-between border-b border-[#e2e8f0] bg-white px-4 py-2.5 text-[#0f172a] lg:hidden">
        <div className="flex items-center gap-2.5">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#2563eb] font-mono text-xs font-bold text-white">
            P/R
          </span>
          <span className="text-sm font-bold tracking-tight">Productivity // EM Data</span>
        </div>
        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          className="rounded-lg p-2 text-[#475569] hover:bg-[#f1f5f9] hover:text-[#0f172a] cursor-pointer"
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

      {!desktopHidden ? (
        <aside className="no-print hidden w-60 shrink-0 lg:block">
          <div className="sticky top-0 h-screen">{navContent}</div>
        </aside>
      ) : null}
    </>
  );
}
