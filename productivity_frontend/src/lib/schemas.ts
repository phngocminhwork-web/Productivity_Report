import { z } from "zod";

export const WindowKeySchema = z.enum(["full", "two_shifts", "admin"]);
export type WindowKey = z.infer<typeof WindowKeySchema>;

export const MachineItemSchema = z.object({
  id: z.string(),
  name: z.string(),
  source: z.string(),
  status: z.enum(["live", "empty"]),
  group: z.string(),
  process: z.enum(["cutting", "marking"]),
});
export type MachineItem = z.infer<typeof MachineItemSchema>;

export const MachinesResponseSchema = z.object({
  items: z.array(MachineItemSchema),
  connected: z.number(),
});
export type MachinesResponse = z.infer<typeof MachinesResponseSchema>;

export const DailyRowSchema = z.object({
  date: z.string(),
  weekday: z.string(),
  first: z.string(),
  last: z.string(),
  cycles: z.number(),
  pieces: z.number(),
  layers: z.array(z.number()).optional(),
  pairs: z.number(),
  cut_h: z.number(),
  window_h: z.number(),
  cut_util_pct: z.number().nullable(),
  pcs_per_cut_h: z.number().nullable().optional(),
  pairs_per_cut_h: z.number().nullable().optional(),
  idle_over_5min_h: z.number().optional(),
  biggest_gap_min: z.number().nullable().optional(),
});
export type DailyRow = z.infer<typeof DailyRowSchema>;

export const HourModelSchema = z.object({
  model: z.string(),
  cycles: z.number(),
  pieces: z.number(),
});

export const DailyHourRowSchema = z.object({
  hour: z.number(),
  cycles: z.number(),
  pieces: z.number(),
  layers: z.array(z.number()).optional(),
  pairs: z.number(),
  cut_h: z.number(),
  first: z.string(),
  last: z.string(),
  models: z.array(HourModelSchema),
});
export type DailyHourRow = z.infer<typeof DailyHourRowSchema>;

export const ModelRowSchema = z.object({
  model: z.string(),
  cycles: z.number(),
  pieces: z.number(),
  pairs: z.number(),
  share_pct: z.number(),
  cut_h: z.number(),
});
export type ModelRow = z.infer<typeof ModelRowSchema>;

export const ShiftSummaryRowSchema = z.object({
  shift: z.string(),
  active_days: z.number(),
  cycles: z.number(),
  pieces: z.number(),
  pairs: z.number(),
  cut_h: z.number(),
  pcs_per_day: z.number().nullable().optional(),
  pairs_per_day: z.number().nullable().optional(),
});
export type ShiftSummaryRow = z.infer<typeof ShiftSummaryRowSchema>;

export const DailyShiftRowSchema = z.object({
  shift: z.string(),
  first: z.string().optional(),
  last: z.string().optional(),
  cycles: z.number(),
  pieces: z.number(),
  layers: z.array(z.number()).optional(),
  pairs: z.number(),
  cut_h: z.number(),
  cut_util_pct: z.number().nullable().optional(),
  pairs_per_cut_h: z.number().nullable().optional(),
});
export type DailyShiftRow = z.infer<typeof DailyShiftRowSchema>;

export const WeeklyRowSchema = z.object({
  week: z.string(),
  active_days: z.number(),
  pieces: z.number(),
  pairs: z.number(),
  cut_h: z.number(),
  pairs_per_cut_h: z.number().nullable().optional(),
});
export type WeeklyRow = z.infer<typeof WeeklyRowSchema>;

export const GapRowSchema = z.object({
  date: z.string().optional(),
  start: z.string().optional(),
  end: z.string().optional(),
  start_at: z.string(),
  end_at: z.string(),
  seconds: z.number(),
  minutes: z.number(),
  prev_model: z.string(),
  next_model: z.string(),
  changeover: z.boolean(),
});
export type GapRow = z.infer<typeof GapRowSchema>;

export const ReportPayloadSchema = z.object({
  machine: z.object({
    id: z.string(),
    name: z.string().optional(),
    source: z.string().optional(),
    pair_threshold: z.number().optional(),
    process: z.string().optional(),
    cut_type: z.string().optional(),
  }),
  period: z.object({
    start: z.string().nullable(),
    end: z.string().nullable(),
    window: z.string().default("full"),
    first_day: z.string().nullable(),
    last_day: z.string().nullable(),
    calendar_days: z.number(),
    active_days: z.number(),
    missing_days: z.array(z.string()),
  }),
  kpis: z.object({
    cycles: z.number(),
    pieces: z.number(),
    pairs: z.number(),
    cut_hours: z.number(),
    window_hours: z.number(),
    idle_hours: z.number(),
    cut_util_pct: z.number().nullable(),
    pieces_per_cut_hour: z.number().nullable(),
    pairs_per_cut_hour: z.number().nullable().optional(),
    pairs_per_12h: z.number().nullable().optional(),
    pieces_per_active_day: z.number().nullable(),
    pairs_per_active_day: z.number().nullable().optional(),
  }).passthrough(),
  daily: z.array(DailyRowSchema),
  daily_hours: z.record(z.string(), z.array(DailyHourRowSchema)),
  models: z.array(ModelRowSchema),
  shifts: z.array(ShiftSummaryRowSchema).default([]),
  shifts_3: z.array(ShiftSummaryRowSchema).default([]),
  daily_shifts: z.record(z.string(), z.array(DailyShiftRowSchema)).default({}),
  daily_shifts_3: z.record(z.string(), z.array(DailyShiftRowSchema)).default({}),
  weekly: z.array(WeeklyRowSchema).default([]),
  gaps_by_day: z.record(z.string(), z.array(GapRowSchema)).default({}),
  top_gaps: z.array(GapRowSchema).default([]),
  synced_at: z.string().nullable().optional(),
  factory_offline: z.boolean().optional(),
  server: z.string().optional(),
}).passthrough();

export type ReportPayload = z.infer<typeof ReportPayloadSchema>;

export interface WorkingShiftRow {
  may: string;
  ngay: string;
  ca: string;
  thoi_gian_may_chay: string;
  thoi_gian_may_dung: string;
  san_luong_thuc_te: string;
}
