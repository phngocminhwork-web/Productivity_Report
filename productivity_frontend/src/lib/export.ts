import type { WorkingShiftRow } from "./schemas";

const CSV_HEADERS = [
  "may",
  "ngay",
  "ca",
  "thoi_gian_may_chay",
  "thoi_gian_may_dung",
  "san_luong_thuc_te",
] as const;

export function buildShiftCsvContent(rows: WorkingShiftRow[]): string {
  const lines = [
    CSV_HEADERS.join(","),
    ...rows.map((row) =>
      CSV_HEADERS.map((col) => row[col] ?? "").join(","),
    ),
  ];
  return `\uFEFF${lines.join("\n")}\n`;
}

export function downloadWorkingShiftCsv(
  rows: WorkingShiftRow[],
  machine: string,
  start?: string,
  end?: string,
): void {
  const filtered = rows.filter(
    (r) =>
      r.may === machine &&
      (!start || r.ngay >= start) &&
      (!end || r.ngay <= end),
  );
  if (filtered.length > 0) {
    const content = buildShiftCsvContent(filtered);
    const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `bao_cao_ca_${machine}.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    return;
  }
  // Fallback: trigger direct download from FastAPI endpoint
  const link = document.createElement("a");
  link.href = "/bao_cao_ca.csv";
  link.download = "bao_cao_ca.csv";
  document.body.appendChild(link);
  link.click();
  link.remove();
}
