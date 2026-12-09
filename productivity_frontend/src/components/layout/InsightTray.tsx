"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { fmt, fmtPct, formatDate, isMarkingMachine, showsPairs, WINDOW_META } from "@/lib/formatters";
import { useLang } from "@/lib/i18n";
import type { ReportPayload, WindowKey } from "@/lib/schemas";

interface InsightTrayProps {
  data?: ReportPayload | null;
}

export function InsightTray({ data }: InsightTrayProps) {
  const { t } = useLang();
  const marking = isMarkingMachine(data);
  const hasPairs = showsPairs(data);
  const kpis = data?.kpis;
  const period = data?.period;
  const windowKey = (period?.window as WindowKey | undefined) ?? "full";
  const windowInfo = WINDOW_META[windowKey] ?? WINDOW_META.full;
  const util = Math.min(Math.max(Number(kpis?.cut_util_pct) || 0, 0), 100);
  const stopCount = data
    ? Object.values(data.gaps_by_day || {}).reduce((sum, gaps) => sum + gaps.length, 0)
    : 0;
  const topModel = data?.models?.[0];

  const radius = 44;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (util / 100) * circumference;

  return (
    <aside aria-label="Tóm tắt năng suất" className="w-full xl:w-72 shrink-0">
      <Card>
        <CardHeader>
          <CardTitle>{t("Tóm tắt kỳ này", "Period Summary")}</CardTitle>
          <span className="text-xs font-mono text-[#475569]">
            {formatDate(period?.first_day)} → {formatDate(period?.last_day)}
          </span>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col items-center py-2">
            <div className="relative flex h-28 w-28 items-center justify-center">
              <svg className="h-28 w-28 -rotate-90" viewBox="0 0 100 100" aria-hidden="true">
                <circle
                  cx="50"
                  cy="50"
                  r={radius}
                  fill="none"
                  strokeWidth="9"
                  className="stroke-[#e9eef6] dark:stroke-[#1e293b]"
                />
                <circle
                  cx="50"
                  cy="50"
                  r={radius}
                  fill="none"
                  strokeWidth="9"
                  strokeLinecap="round"
                  strokeDasharray={circumference}
                  strokeDashoffset={dashOffset}
                  className="stroke-[#1e40af] dark:stroke-[#3b82f6]"
                />
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
                <b id="ringValue" className="font-mono text-lg font-bold tabular-nums text-[#0f172a]">
                  {data ? fmtPct(kpis?.cut_util_pct) : "—"}
                </b>
                <span className="text-[10px] text-[#475569]">
                  {marking ? t("hiệu suất phun", "marking util.") : t("hiệu suất chạy máy", "machine util.")}
                </span>
              </div>
            </div>
            <p className="mt-1 text-center text-xs text-[#475569]">
              {data
                ? `${marking ? t("Phun", "Run") : t("Chạy máy", "Net run")} ${fmt(kpis?.cut_hours, 1)}h / ${fmt(kpis?.window_hours, 1)}h`
                : t("Đang chờ dữ liệu…", "Waiting for data…")}
            </p>
            {windowKey !== "full" ? (
              <p className="text-[11px] text-[#64748b]">{windowInfo.range}</p>
            ) : null}
          </div>

          <dl className="divide-y divide-[#e2e8f0] border-y border-[#e2e8f0] text-xs">
            <div className="flex items-center justify-between py-2">
              <dt className="text-[#475569]">{marking ? t("Sản phẩm", "Marked Units") : t("Chi tiết", "Total Pieces")}</dt>
              <dd id="sidePieces" className="font-mono font-semibold tabular-nums">
                {data ? fmt(kpis?.pieces) : "—"}
              </dd>
            </div>
            {hasPairs ? (
              <div className="flex items-center justify-between py-2">
                <dt className="text-[#475569]">{t("Đôi (quy đổi)", "Pairs")}</dt>
                <dd id="sidePairs" className="font-mono font-semibold tabular-nums">
                  {data ? fmt(kpis?.pairs, 1) : "—"}
                </dd>
              </div>
            ) : null}
            <div className="flex items-center justify-between py-2">
              <dt className="text-[#475569]">{t("Lần dừng ≥ 3p · toàn kỳ", "Stops ≥ 3m · Total")}</dt>
              <dd id="sideStops" className="font-mono font-semibold tabular-nums">
                {data ? fmt(stopCount) : "—"}
              </dd>
            </div>
            <div className="flex items-center justify-between py-2">
              <dt className="text-[#475569]">{t("Thời gian dừng / chờ", "Idle & Downtime")}</dt>
              <dd id="sideIdle" className="font-mono font-semibold tabular-nums">
                {data ? `${fmt(kpis?.idle_hours, 1)}h` : "—"}
              </dd>
            </div>
          </dl>

          <div className="rounded-md bg-[#f8fafc] p-2.5 text-xs dark:bg-[#1e293b]">
            <p className="text-[#475569] dark:text-[#94a3b8]">
              {marking ? t("Sản phẩm chủ lực", "Top Product") : t("Mã hàng chủ lực", "Top Model")}
            </p>
            <p id="sideModel" className="mt-0.5 truncate font-semibold text-[#0f172a] dark:text-[#f1f5f9]">
              {topModel?.model || "—"}
            </p>
            <p id="sideModelPct" className="font-mono text-[11px] text-[#1e40af] dark:text-[#60a5fa] tabular-nums">
              {topModel
                ? `${fmtPct(topModel.share_pct)}, ${fmt(topModel.pieces)} ${marking ? t("sản phẩm", "units") : t("chi tiết", "pcs")}`
                : "—"}
            </p>
          </div>
        </CardContent>
      </Card>
    </aside>
  );
}
