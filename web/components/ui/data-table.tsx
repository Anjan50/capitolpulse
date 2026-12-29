"use client";
import { flexRender, getCoreRowModel, getFilteredRowModel, getPaginationRowModel, getSortedRowModel, useReactTable, type ColumnDef, type SortingState } from "@tanstack/react-table";
import { useState } from "react";
import { cn, num } from "@/lib/utils";
import type { Word } from "@/lib/glossary";
import { Term } from "../term";
import { Button, Input } from "./primitives";

declare module "@tanstack/react-table" {
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  interface ColumnMeta<TData, TValue> { right?: boolean; help?: Word }
}

export function DataTable<T>({ rows, columns, search, sort = [], pageSize = 25, empty, label }: {
  rows: T[]; columns: ColumnDef<T, any>[]; search?: string; sort?: SortingState; pageSize?: number; empty: string; label: string;
}) {
  const [sorting, setSorting] = useState<SortingState>(sort);
  const [globalFilter, setFilter] = useState("");
  const table = useReactTable({
    data: rows, columns, state: { sorting, globalFilter }, onSortingChange: setSorting, onGlobalFilterChange: setFilter, globalFilterFn: "includesString",
    getCoreRowModel: getCoreRowModel(), getSortedRowModel: getSortedRowModel(), getFilteredRowModel: getFilteredRowModel(), getPaginationRowModel: getPaginationRowModel(),
    initialState: { pagination: { pageSize } }, sortDescFirst: true, autoResetPageIndex: true,
  });
  const found = table.getFilteredRowModel().rows.length;
  const page = table.getState().pagination.pageIndex;
  return (
    <div>
      {search && <Input type="search" aria-label={search} placeholder={search} value={globalFilter} onChange={(e) => setFilter(e.target.value)} className="mb-3 w-full sm:w-80" />}
      <div className="overflow-x-auto">
        <table className="w-full text-sm" aria-label={label}>
          <thead>
            {table.getHeaderGroups().map((g) => (
              <tr key={g.id} className="border-b border-line">
                {g.headers.map((h) => {
                  const dir = h.column.getIsSorted(), right = h.column.columnDef.meta?.right;
                  const text = flexRender(h.column.columnDef.header, h.getContext());
                  return (
                    <th key={h.id} aria-sort={dir ? (dir === "asc" ? "ascending" : "descending") : undefined} className={cn("px-2 py-2 align-bottom font-medium text-ink-2 first:pl-0 last:pr-0", right ? "text-right" : "text-left")}>
                      {h.column.getCanSort() ? (
                        <button type="button" onClick={h.column.getToggleSortingHandler()} className={cn("cursor-pointer hover:text-ink", right ? "text-right" : "text-left", dir && "text-ink")}>
                          {text}{dir && <span aria-hidden className="ml-1 text-[0.7em]">{dir === "asc" ? "▲" : "▼"}</span>}
                        </button>
                      ) : text}
                      {h.column.columnDef.meta?.help && <Term k={h.column.columnDef.meta.help} />}
                    </th>
                  );
                })}
              </tr>
            ))}
          </thead>
          <tbody>
            {table.getRowModel().rows.map((r) => (
              <tr key={r.id} className="border-b border-line last:border-0 hover:bg-raised">
                {r.getVisibleCells().map((c) => (
                  <td key={c.id} className={cn("px-2 py-2 align-top first:pl-0 last:pr-0", c.column.columnDef.meta?.right && "whitespace-nowrap text-right")}>{flexRender(c.column.columnDef.cell, c.getContext())}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!found && <p className="py-8 text-center text-ink-2">{globalFilter ? `Nothing matches "${globalFilter}".` : empty}</p>}
      {found > pageSize && (
        <div className="mt-3 flex items-center justify-between gap-3 text-sm text-ink-2">
          <span>{num(page * pageSize + 1)} to {num(Math.min(found, (page + 1) * pageSize))} of {num(found)}</span>
          <span className="flex gap-2">
            <Button size="sm" onClick={() => table.previousPage()} disabled={!table.getCanPreviousPage()}>Previous</Button>
            <Button size="sm" onClick={() => table.nextPage()} disabled={!table.getCanNextPage()}>Next</Button>
          </span>
        </div>
      )}
    </div>
  );
}
