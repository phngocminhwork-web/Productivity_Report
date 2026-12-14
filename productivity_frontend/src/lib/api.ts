import {
  MachinesResponseSchema,
  ReportPayloadSchema,
  type MachinesResponse,
  type ReportPayload,
  type WindowKey,
  type WorkingShiftRow,
} from "./schemas";

async function fetchJson(url: string): Promise<unknown> {
  const response = await fetch(url);
  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    try {
      const error = (await response.json()) as { detail?: string };
      message = error.detail || message;
    } catch {
      message = response.statusText || message;
    }
    throw new Error(message);
  }
  return response.json();
}

export async function fetchMachines(): Promise<MachinesResponse> {
  const data = await fetchJson("/api/machines");
  return MachinesResponseSchema.parse(data);
}

export interface ReportQueryParams {
  machine: string;
  start?: string;
  end?: string;
  window?: WindowKey;
  source?: "vamp" | "component";
}

export async function fetchReport(params: ReportQueryParams): Promise<ReportPayload> {
  const qs = new URLSearchParams();
  qs.set("machine", params.machine);
  if (params.start) qs.set("start", params.start);
  if (params.end) qs.set("end", params.end);
  if (params.window && params.window !== "full") qs.set("window", params.window);
  if (params.source) qs.set("source", params.source);
  const data = await fetchJson(`/api/report?${qs.toString()}`);
  return ReportPayloadSchema.parse(data);
}

export function parseWorkingShiftCsv(text: string): WorkingShiftRow[] {
  const lines = text.replace(/^\uFEFF/, "").trim().split(/\r?\n/);
  if (lines.length < 2) return [];
  const headers = lines[0].split(",");
  return lines.slice(1).map((line) => {
    const values = line.split(",");
    const row = Object.fromEntries(headers.map((h, i) => [h.trim(), (values[i] ?? "").trim()]));
    return {
      may: row.may || "",
      ngay: row.ngay || "",
      ca: row.ca || "",
      thoi_gian_may_chay: row.thoi_gian_may_chay || "0",
      thoi_gian_may_dung: row.thoi_gian_may_dung || "0",
      san_luong_thuc_te: row.san_luong_thuc_te || "0",
    };
  });
}

export async function fetchWorkingShiftsCsv(): Promise<WorkingShiftRow[]> {
  try {
    const response = await fetch("/bao_cao_ca.csv");
    if (!response.ok) return [];
    return parseWorkingShiftCsv(await response.text());
  } catch {
    return [];
  }
}
