import { cn } from "@/lib/utils";

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-md bg-[#e2e8f0]/80 dark:bg-slate-800/80", className)} />;
}
