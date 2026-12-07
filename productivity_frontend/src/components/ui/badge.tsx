import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium",
  {
    variants: {
      variant: {
        default: "border-[#dbeafe] bg-[#eff6ff] text-[#1e40af]",
        secondary: "border-[#e2e8f0] bg-[#f1f5f9] text-[#475569]",
        amber: "border-amber-300 bg-amber-50 text-amber-800",
        success: "border-emerald-300 bg-emerald-50 text-emerald-800",
        destructive: "border-red-300 bg-red-50 text-red-700",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
