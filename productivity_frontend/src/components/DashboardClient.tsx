"use client";

import { useState } from "react";
import dynamic from "next/dynamic";
import { PanelLeftOpen } from "lucide-react";
import { keepPreviousData, useQueries, useQuery } from "@tanstack/react-query";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { FilterDeck } from "@/components/layout/FilterDeck";
import { MachineDeck } from "@/components/layout/MachineDeck";
import { ApiStatusChip, Sidebar } from "@/components/layout/Sidebar";
import { OverviewView } from "@/components/views/OverviewView";

const ViewSkeleton = () => <Skeleton className="h-64 w-full rounded-xl" />;

const DailyHourlyView = dynamic(
  () => import("@/components/views/DailyHourlyView").then((m) => m.DailyHourlyView),
  { ssr: false, loading: ViewSkeleton },
);
const DowntimeView = dynamic(
  () => import("@/components/views/DowntimeView").then((m) => m.DowntimeView),
  { ssr: false, loading: ViewSkeleton },
);
const ModelView = dynamic(
  () => import("@/components/views/ModelView").then((m) => m.ModelView),
  { ssr: false, loading: ViewSkeleton },
);
const ReportView = dynamic(
  () => import("@/components/views/ReportView").then((m) => m.ReportView),
  { ssr: false, loading: ViewSkeleton },
);
import { fetchMachines, fetchReport, fetchWorkingShiftsCsv } from "@/lib/api";
import { downloadWorkingShiftCsv } from "@/lib/export";
import {
  defaultWindowForMachine,
  fmt,
  formatDate,
  isMarkingMachine,
  WINDOW_META,
  type ViewKey,
} from "@/lib/formatters";
import { LangProvider, useLang } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import type { WindowKey } from "@/lib/schemas";

export function DashboardClient() {
  return (
    <LangProvider>
      <DashboardContent />
    </LangProvider>
  );
}

function localIsoDate(d: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function DashboardContent() {
  const { lang, t } = useLang();
  const [activeView, setActiveView] = useState<ViewKey>("overview");
  const [machine, setMachine] = useState("EM_06");
  const [cutSource, setCutSource] = useState<"vamp" | "component">("component");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [windowKey, setWindowKey] = useState<WindowKey>(() =>
    activeView === "overview" ? "admin" : defaultWindowForMachine("EM_06"),
  );
  const [stopDay, setStopDay] = useState("");
  const [gapScope, setGapScope] = useState<"day" | "range">("range");
  const [sidebarHidden, setSidebarHidden] = useState(false);

  const machinesQuery = useQuery({
    queryKey: ["machines"],
    queryFn: fetchMachines,
  });

  // Overview only summarizes the last 30 days; fetching full history for every
  // machine made first load take 10s+ (13 heavy reports through the factory proxy).
  const overviewNow = new Date();
  const overviewEnd = localIsoDate(overviewNow);
  const overviewStart = localIsoDate(
    new Date(overviewNow.getFullYear(), overviewNow.getMonth(), overviewNow.getDate() - 29),
  );
  const isOverview = activeView === "overview";
  const hasCutSource = machine === "EM_06" || machine === "EM_07";

  const reportQuery = useQuery({
    queryKey: ["report", machine, start, end, windowKey, cutSource],
    queryFn: () =>
      fetchReport({
        machine,
        start: start || undefined,
        end: end || undefined,
        window: windowKey,
        source: hasCutSource ? cutSource : undefined,
      }),
    enabled: !isOverview,
    placeholderData: keepPreviousData,
    refetchInterval: !isOverview ? 60_000 : false,
  });

  const shiftsCsvQuery = useQuery({
    queryKey: ["working-shifts-csv"],
    queryFn: fetchWorkingShiftsCsv,
    enabled: !isOverview,
  });

  const allMachines = machinesQuery.data?.items ?? [];
  const liveMachines = allMachines.filter((m) => m.status === "live");
  const liveReports = useQueries({
    queries: liveMachines.map((m) => {
      const machineWindow = defaultWindowForMachine(m.id);
      return {
        queryKey: ["report", m.id, overviewStart, overviewEnd, machineWindow, "component"],
        queryFn: () =>
          fetchReport({
            machine: m.id,
            start: overviewStart,
            end: overviewEnd,
            window: machineWindow,
            source: m.id === "EM_06" || m.id === "EM_07" ? "component" : undefined,
          }),
        enabled: activeView === "overview",
        refetchInterval: activeView === "overview" ? 60_000 : false,
      };
    }),
  });

  const liveReportMap = new Map(
    liveMachines.map((m, idx) => [m.id, liveReports[idx]]),
  );

  // EM_06/EM_07 cắt cả vamp (cycles) lẫn chi tiết (_Component.db): tải thêm
  // nguồn vamp cho thẻ Tổng quan để chuyển qua lại trong từng thẻ máy.
  const dualCutMachines = liveMachines.filter((m) => m.id === "EM_06" || m.id === "EM_07");
  const vampReports = useQueries({
    queries: dualCutMachines.map((m) => {
      const machineWindow = defaultWindowForMachine(m.id);
      return {
        queryKey: ["report", m.id, overviewStart, overviewEnd, machineWindow, "vamp"],
        queryFn: () =>
          fetchReport({
            machine: m.id,
            start: overviewStart,
            end: overviewEnd,
            window: machineWindow,
            source: "vamp",
          }),
        enabled: activeView === "overview",
        refetchInterval: activeView === "overview" ? 60_000 : false,
      };
    }),
  });
  const vampReportMap = new Map(
    dualCutMachines.map((m, idx) => [m.id, vampReports[idx]]),
  );

  // Trang Báo cáo hiển thị mọi máy đang kết nối, dùng chung kỳ lọc hiện tại.
  const reportAllMachines = useQueries({
    queries: liveMachines.map((m) => ({
      queryKey: ["report", m.id, start, end, windowKey, cutSource],
      queryFn: () =>
        fetchReport({
          machine: m.id,
          start: start || undefined,
          end: end || undefined,
          window: windowKey,
          source: m.id === "EM_06" || m.id === "EM_07" ? cutSource : undefined,
        }),
      enabled: activeView === "report",
      refetchInterval: activeView === "report" ? 60_000 : false,
    })),
  });
  const reportAllData = reportAllMachines.flatMap((q) => (q.data ? [q.data] : []));

  const allMachineReports = allMachines.map((m) => {
    const q = liveReportMap.get(m.id);
    const vampQ = vampReportMap.get(m.id);
    return {
      machine: m,
      data: q?.data ?? (m.id === machine ? reportQuery.data : undefined),
      vampData: vampQ?.data,
      isLoading: m.status === "live" && Boolean(q?.isLoading),
    };
  });

  const handleSelectMachine = (nextMachine: string) => {
    setMachine(nextMachine);
    setWindowKey(defaultWindowForMachine(nextMachine));
    setCutSource("component");
    setStopDay("");
    setGapScope("range");
  };

  const handleWindowChange = (nextWindow: WindowKey) => {
    setWindowKey(nextWindow);
    setGapScope("range");
  };

  const handleSelectStopDay = (day: string) => {
    setStopDay(day);
    setGapScope("day");
  };

  const handleManualReload = async () => {
    setGapScope("range");
    if (isOverview) {
      await machinesQuery.refetch();
      await Promise.all(liveReports.map((q) => q.refetch()));
      return;
    }
    await reportQuery.refetch();
    if (activeView === "report") {
      await Promise.all(reportAllMachines.map((q) => q.refetch()));
    }
  };

  // Trang Báo cáo không hiện FilterDeck/MachineDeck/tiêu đề báo cáo; kỳ lọc lấy từ các tab khác.
  const showDecks = activeView !== "overview" && activeView !== "report";
  const overviewSampleData =
    liveReportMap.get(machine)?.data ?? liveReports.find((q) => q.data)?.data;
  const data = isOverview ? overviewSampleData : reportQuery.data;
  const showSkeleton = isOverview ? machinesQuery.isLoading : reportQuery.isLoading || !data;
  const isError = isOverview
    ? machinesQuery.isError || (liveReports.length > 0 && liveReports.every((q) => q.isError))
    : reportQuery.isError;
  const errorObj = isOverview
    ? machinesQuery.error ?? liveReports.find((q) => q.error)?.error
    : reportQuery.error;
  const marking = isMarkingMachine(data);
  const period = data?.period;
  const windowInfo = WINDOW_META[windowKey] ?? WINDOW_META.full;
  const apiOk = isError
    ? false
    : (isOverview ? Boolean(overviewSampleData) : reportQuery.isSuccess) || machinesQuery.isSuccess
      ? true
      : null;

  return (
    <div className="flex min-h-screen flex-col lg:flex-row">
      <Sidebar
        activeView={activeView}
        onSelectView={setActiveView}
        apiOk={apiOk}
        syncedAt={data?.synced_at ?? null}
        factoryOffline={Boolean(data?.factory_offline)}
        serverHost={data?.server}
        desktopHidden={sidebarHidden}
        onToggleDesktop={() => setSidebarHidden((prev) => !prev)}
      />

      <main className="flex-1 min-w-0 p-4 lg:p-6">
        <div className="mx-auto max-w-[1680px] space-y-4">
          {sidebarHidden ? (
            <div className="no-print hidden lg:flex items-center justify-between gap-3">
              <button
                id="sidebarShowBtn"
                type="button"
                onClick={() => setSidebarHidden(false)}
                className="inline-flex items-center gap-2 rounded-lg border border-[#e2e8f0] bg-white px-3 py-1.5 text-xs font-medium text-[#334155] shadow-xs hover:border-[#2563eb] hover:text-[#0f172a] cursor-pointer"
              >
                <PanelLeftOpen className="h-4 w-4 text-[#64748b]" aria-hidden="true" />
                <span>{t("Hiện menu", "Show menu")}</span>
              </button>
              <ApiStatusChip
                apiOk={apiOk}
                syncedAt={data?.synced_at ?? null}
                factoryOffline={Boolean(data?.factory_offline)}
              />
            </div>
          ) : null}
          {showDecks ? (
            <FilterDeck
              machines={machinesQuery.data?.items ?? []}
              machine={machine}
              start={start}
              end={end}
              windowKey={windowKey}
              onMachineChange={handleSelectMachine}
              onStartChange={setStart}
              onEndChange={setEnd}
              onWindowChange={handleWindowChange}
              onApply={() => void handleManualReload()}
              onExportCsv={() =>
                downloadWorkingShiftCsv(
                  shiftsCsvQuery.data ?? [],
                  machine,
                  period?.start || period?.first_day || undefined,
                  period?.end || period?.last_day || undefined,
                )
              }
              isFetching={reportQuery.isFetching}
            />
          ) : null}

          {showDecks ? (
            <MachineDeck
              machines={machinesQuery.data?.items ?? []}
              activeMachine={machine}
              onSelectMachine={handleSelectMachine}
            />
          ) : null}

          <div className="min-w-0 space-y-4">
              {showDecks ? (
                <section className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#e2e8f0]/90 bg-white px-4 py-3 shadow-[0_1px_3px_rgba(15,23,42,0.05),0_6px_18px_-8px_rgba(37,99,235,0.08)]">
                  <div>
                    <h2 id="reportHeading" className="text-base font-bold text-[#0f172a]">
                      {data
                        ? `${data.machine.name || data.machine.id} / ${
                            marking
                              ? t("Báo cáo phun mực", "Marking Performance")
                              : t("Báo cáo năng suất cắt", "Cutting Performance")
                          }`
                        : t("Đang chuẩn bị dữ liệu…", "Preparing data…")}
                    </h2>
                    <p id="reportMeta" className="text-xs text-[#475569]">
                      {data
                        ? `${data.machine.source || ""}, ${formatDate(period?.first_day)} → ${formatDate(
                            period?.last_day,
                          )}${
                            windowKey !== "full"
                              ? ` · ${lang === "en" ? windowInfo.labelEn : windowInfo.label} (${windowInfo.range})`
                              : ""
                          }`
                        : t("Đang chờ dữ liệu…", "Waiting for data…")}
                    </p>
                    {hasCutSource ? (
                      <div
                        id="cutSourceToggle"
                        role="group"
                        aria-label={t("Loại dữ liệu cắt", "Cutting data source")}
                        className="no-print mt-2 inline-flex rounded-md border border-[#dbeafe] bg-[#f8fafc] p-0.5 dark:border-[#334155] dark:bg-[#1e293b]"
                      >
                        {(
                          [
                            ["vamp", t("Cắt vamp", "Vamp cutting")],
                            ["component", t("Cắt chi tiết", "Component cutting")],
                          ] as const
                        ).map(([key, label]) => (
                          <button
                            key={key}
                            type="button"
                            data-cut-source={key}
                            aria-pressed={cutSource === key}
                            onClick={() => setCutSource(key)}
                            className={cn(
                              "rounded px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer",
                              cutSource === key
                                ? "bg-[#1e40af] text-white shadow-xs dark:bg-[#3b82f6]"
                                : "text-[#334155] hover:text-[#0f172a] dark:text-[#94a3b8] dark:hover:text-white",
                            )}
                          >
                            {label}
                          </button>
                        ))}
                      </div>
                    ) : null}
                  </div>
                  <Badge id="periodBadge">
                    {data
                      ? windowKey !== "full"
                        ? `${fmt(period?.active_days)} ${t("ngày", "days")} · ${lang === "en" ? windowInfo.labelEn : windowInfo.label}`
                        : `${fmt(period?.active_days)} ${t("ngày sản xuất", "production days")}`
                      : t("Đang chờ…", "Loading…")}
                  </Badge>
                </section>
              ) : null}

              <div
                id="reportRoot"
                aria-live="polite"
                className={cn(
                  "transition-opacity",
                  !isOverview && reportQuery.isFetching && !showSkeleton && "opacity-60",
                )}
              >
                {isError ? (
                  <Alert
                    title={t("Không tải được báo cáo", "Failed to load report")}
                    message={
                      errorObj instanceof Error
                        ? errorObj.message
                        : t("Lỗi kết nối máy chủ API", "API server connection error")
                    }
                    action={
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => void handleManualReload()}
                      >
                        {t("Thử lại", "Retry")}
                      </Button>
                    }
                  />
                ) : showSkeleton ? (
                  <div className="space-y-4">
                    <p className="text-sm text-[#64748b]">
                      {t(
                        "Đang tải dữ liệu từ máy chủ nhà máy, vui lòng chờ vài giây…",
                        "Loading data from the factory server, please wait a few seconds…",
                      )}
                    </p>
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                      {Array.from({ length: 6 }).map((_, idx) => (
                        <Card key={idx}>
                          <CardContent className="flex items-start justify-between gap-3 p-4">
                            <div className="flex-1 space-y-2">
                              <Skeleton className="h-3 w-24" />
                              <Skeleton className="h-7 w-28" />
                              <Skeleton className="h-3 w-32" />
                            </div>
                            <Skeleton className="h-9 w-9 rounded-lg" />
                          </CardContent>
                        </Card>
                      ))}
                    </div>
                    <Card>
                      <CardHeader>
                        <Skeleton className="h-4 w-44" />
                        <Skeleton className="h-5 w-20 rounded-full" />
                      </CardHeader>
                      <CardContent className="space-y-3">
                        <Skeleton className="h-52 w-full rounded-lg" />
                        <div className="space-y-2">
                          <Skeleton className="h-8 w-full" />
                          <Skeleton className="h-8 w-full" />
                        </div>
                      </CardContent>
                    </Card>
                  </div>
                ) : (
                  <>
                    {activeView === "overview" ? (
                      <OverviewView
                        data={data}
                        activeMachine={machine}
                        allMachineReports={allMachineReports}
                        onSelectMachine={(id, range, source) => {
                          handleSelectMachine(id);
                          if (source) setCutSource(source);
                          if (range) {
                            setStart(range.start);
                            setEnd(range.end);
                          }
                          setActiveView("daily");
                        }}
                      />
                    ) : null}
                    {activeView === "model" && data ? <ModelView data={data} /> : null}
                    {activeView === "report" ? <ReportView data={data} allData={reportAllData} /> : null}
                    {activeView === "daily" && data ? (
                      <DailyHourlyView
                        data={data}
                        workingShifts={shiftsCsvQuery.data ?? []}
                      />
                    ) : null}
                    {activeView === "stop" && data ? (
                      <DowntimeView
                        data={data}
                        stopDay={stopDay}
                        gapScope={gapScope}
                        onSelectDay={handleSelectStopDay}
                        onSelectRange={() => setGapScope("range")}
                      />
                    ) : null}
                  </>
                )}
              </div>
          </div>
        </div>
      </main>
    </div>
  );
}
