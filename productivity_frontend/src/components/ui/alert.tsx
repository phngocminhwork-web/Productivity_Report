import { AlertCircle } from "lucide-react";
import { cn } from "@/lib/utils";

export function Alert({
  title,
  message,
  className,
  action,
}: {
  title?: string;
  message: string;
  className?: string;
  action?: React.ReactNode;
}) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-wrap items-center justify-between gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800",
        className,
      )}
    >
      <div className="flex items-center gap-2.5">
        <AlertCircle className="h-4 w-4 shrink-0 text-red-600" aria-hidden="true" />
        <div>
          {title ? <p className="font-semibold">{title}</p> : null}
          <p>{message}</p>
        </div>
      </div>
      {action}
    </div>
  );
}
