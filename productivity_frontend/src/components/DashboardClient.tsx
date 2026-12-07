"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { FilterDeck } from "@/components/layout/FilterDeck";
import { InsightTray } from "@/components/layout/InsightTray";
import { MachineDeck } from "@/components/layout/MachineDeck";
import { Sidebar } from "@/components/layout/Sidebar";
import { DailyHourlyView } from "@/components/views/DailyHourlyView";
import { DowntimeView } from "@/components/views/DowntimeView";
import { ModelView } from "@/components/views/ModelView";
import { OverviewView } from "@/components/views/OverviewView";
import { TrendView } from "@/components/views/TrendView";
import { fetchMachines, fetchReport, fetchWorkingShiftsCsv } from "@/lib/api";
import { downloadWorkingShiftCsv } from "@/lib/export";
import {
  fmt,
  isMarkingMachine,
  WINDOW_META,
  type ViewKey,
} from "@/lib/formatters";
import type { WindowKey } from "@/lib/schemas";

export function DashboardClient() {
  const [activeView, setActiveView] = useState<ViewKey>("overview");
  const [machine, setMachine] = useState("EM_06");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [windowKey, setWindowKey] = useState<WindowKey>("full");
  const [hourDay, setHourDay] = useState("");
  const [gapScope, setGapScope] = useState<"day" | "range">("range");

  const machinesQuery = useQuery({
    queryKey: ["machines"],
    queryFn: fetchMachines,
  });

  const reportQuery = useQuery({
    queryKey: ["report", machine, start, end, windowKey],
    queryFn: () =>
      fetchReport({
        machine,
        start: start || undefined,
        end: end || undefined,
        window: windowKey,
      }),
  });

  const shiftsCsvQuery = useQuery({
    queryKey: ["working-shifts-csv"],
    queryFn: fetchWorkingShiftsCsv,
  });

  const handleSelectMachine = (nextMachine: string) => {
    setMachine(nextMachine);
    setHourDay("");
    setGapScope("range");
  };

  const handleWindowChange = (nextWindow: WindowKey) => {
    setWindowKey(nextWindow);
    setGapScope("range");
  };

  const handleSelectDay = (day: string) => {
    setHourDay(day);
    setGapScope("day");
  };

  const data = reportQuery.data;
  const marking = isMarkingMachine(data);
  const period = data?.period;
  const windowInfo = WINDOW_META[windowKey] ?? WINDOW_META.full;
  const apiOk = reportQuery.isError
    ? false
    : reportQuery.isSuccess || machinesQuery.isSuccess
      ? true
      : null;

  return (
    <div className="flex min-h-screen flex-col lg:flex-row">
      <Sidebar
        activeView={activeView}
        onSelectView={setActiveView}
        apiOk={apiOk}
      />

      <main className="flex-1 min-w-0 p-4 lg:p-6">
        <div className="mx-auto max-w-[1440px] space-y-4">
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
            onApply={() => {
              setGapScope("range");
              void reportQuery.refetch();
            }}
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

          <MachineDeck
            machines={machinesQuery.data?.items ?? []}
            activeMachine={machine}
            onSelectMachine={handleSelectMachine}
          />

          <div className="flex flex-col gap-4 xl:flex-row xl:items-start">
            <div className="min-w-0 flex-1 space-y-4">
              <section className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#e2e8f0] bg-white px-4 py-3 shadow-xs">
                <div>
                  <h2 id="reportHeading" className="text-base font-bold text-[#0f172a]">
                    {data
                      ? `${data.machine.name || data.machine.id} / ${
                          marking ? "Báo cáo phun mực" : "Báo cáo năng suất cắt"
                        }`
                      : "Đang chuẩn bị dữ liệu…"}
                  </h2>
                  <p id="reportMeta" className="text-xs text-[#475569]">
                    {data
                      ? `${data.machine.source || ""}, ${period?.first_day || "—"} → ${
                          period?.last_day || "—"
                        }${
                          windowKey !== "full"
                            ? ` · ${windowInfo.label} (${windowInfo.range})`
                            : ""
                        }`
                      : "Đang chờ dữ liệu…"}
                  </p>
                </div>
                <Badge id="periodBadge">
                  {data
                    ? windowKey !== "full"
                      ? `${fmt(period?.active_days)} ngày · ${windowInfo.label}`
                      : `${fmt(period?.active_days)} ngày sản xuất`
                    : "Đang chờ…"}
                </Badge>
              </section>

              <div id="reportRoot" aria-live="polite">
                {reportQuery.isError ? (
                  <Alert
                    title="Không tải được báo cáo"
                    message={
                      reportQuery.error instanceof Error
                        ? reportQuery.error.message
                        : "Lỗi kết nối máy chủ API"
                    }
                    action={
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => void reportQuery.refetch()}
                      >
                        Thử lại
                      </Button>
                    }
                  />
                ) : reportQuery.isLoading || !data ? (
                  <div className="space-y-4">
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                      {Array.from({ length: 6 }).map((_, idx) => (
                        <Skeleton key={idx} className="h-24 w-full" />
                      ))}
                    </div>
                    <Skeleton className="h-72 w-full" />
                  </div>
                ) : (
                  <>
                    {activeView === "overview" ? <OverviewView data={data} /> : null}
                    {activeView === "trend" ? <TrendView data={data} /> : null}
                    {activeView === "model" ? <ModelView data={data} /> : null}
                    {activeView === "daily" ? (
                      <DailyHourlyView
                        data={data}
                        workingShifts={shiftsCsvQuery.data ?? []}
                        hourDay={hourDay}
                        onSelectDay={handleSelectDay}
                      />
                    ) : null}
                    {activeView === "stop" ? (
                      <DowntimeView
                        data={data}
                        hourDay={hourDay}
                        gapScope={gapScope}
                        onSelectDay={handleSelectDay}
                        onSelectRange={() => setGapScope("range")}
                      />
                    ) : null}
                  </>
                )}
              </div>
            </div>

            <InsightTray data={data} />
          </div>
        </div>
      </main>
    </div>
  );
}
