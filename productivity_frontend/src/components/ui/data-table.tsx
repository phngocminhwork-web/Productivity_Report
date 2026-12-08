"use client";

import * as React from "react";
import {
  flexRender,
  getCoreRowModel,
  useReactTable,
  type ColumnDef,
} from "@tanstack/react-table";
import { cn } from "@/lib/utils";

interface DataTableProps<TData> {
  columns: ColumnDef<TData, unknown>[];
  data: TData[];
  emptyMessage?: string;
  ariaLabel: string;
  getRowClassName?: (row: TData) => string;
  onRowClick?: (row: TData) => void;
  renderSubRows?: (row: TData) => React.ReactNode;
}

export function DataTable<TData>({
  columns,
  data,
  emptyMessage = "Chưa có dữ liệu.",
  ariaLabel,
  getRowClassName,
  onRowClick,
  renderSubRows,
}: DataTableProps<TData>) {
  // eslint-disable-next-line react-hooks/incompatible-library
  const table = useReactTable({
    data,
    columns,
    getCoreRowModel: getCoreRowModel(),
  });

  return (
    <div
      className="max-h-[540px] w-full overflow-auto rounded-md border border-[#dbeafe] dark:border-[#1f2937]"
      role="region"
      aria-label={`${ariaLabel}, có thể cuộn`}
      tabIndex={0}
    >
      <table className="w-full border-collapse text-left text-xs sm:text-[13px]">
        <thead className="sticky top-0 z-10 bg-[#f1f5f9] text-[#1e3a8a] shadow-[inset_0_-1px_0_#dbeafe] dark:bg-[#1e293b] dark:text-[#60a5fa] dark:shadow-[inset_0_-1px_0_#334155]">
          {table.getHeaderGroups().map((headerGroup) => (
            <tr key={headerGroup.id} className="border-b border-[#e2e8f0] dark:border-[#1f2937]">
              {headerGroup.headers.map((header) => (
                <th
                  key={header.id}
                  scope="col"
                  className={cn(
                    "whitespace-nowrap px-3 py-2 font-semibold",
                    (header.column.columnDef.meta as { align?: string } | undefined)?.align === "right" &&
                      "text-right",
                  )}
                >
                  {header.isPlaceholder
                    ? null
                    : flexRender(header.column.columnDef.header, header.getContext())}
                </th>
              ))}
            </tr>
          ))}
        </thead>
        <tbody className="divide-y divide-[#e2e8f0] bg-white dark:divide-[#1f2937] dark:bg-[#111827]">
          {table.getRowModel().rows.length === 0 ? (
            <tr>
              <td colSpan={columns.length} className="px-3 py-6 text-center text-[#475569] dark:text-[#94a3b8]">
                {emptyMessage}
              </td>
            </tr>
          ) : (
            table.getRowModel().rows.map((row) => (
              <React.Fragment key={row.id}>
                <tr
                  onClick={onRowClick ? () => onRowClick(row.original) : undefined}
                  className={cn(
                    "transition-colors hover:bg-[#f8fafc] dark:hover:bg-[#1e293b]/60",
                    onRowClick && "cursor-pointer",
                    getRowClassName?.(row.original),
                  )}
                >
                  {row.getVisibleCells().map((cell) => (
                    <td
                      key={cell.id}
                      className={cn(
                        "whitespace-nowrap px-3 py-2",
                        (cell.column.columnDef.meta as { align?: string } | undefined)?.align === "right" &&
                          "text-right font-mono tabular-nums",
                      )}
                    >
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </td>
                  ))}
                </tr>
                {renderSubRows?.(row.original)}
              </React.Fragment>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
