"use client";
import type { ColumnDef } from "@tanstack/react-table";
import { TickerLink } from "@/components/links";
import { DataTable } from "@/components/ui/data-table";
import { CallTag, Panel, Pending } from "@/components/ui/primitives";
import { useData, type Company } from "@/lib/data";
import { fmtDate, num } from "@/lib/utils";

const right = { right: true };
const columns: ColumnDef<Company, any>[] = [
  { accessorKey: "ticker", header: "Stock", cell: ({ row: { original: c } }) => <TickerLink t={c.ticker} /> },
  { accessorKey: "name", header: "Company", cell: ({ row: { original: c } }) => <>{c.name}{!c.priced && <span className="block text-ink-2">No price data</span>}</> },
  { accessorFn: (c) => c.sector ?? "", id: "sector", header: "Sector" },
  { accessorKey: "buyers", header: "Buyers", meta: right }, { accessorKey: "buys", header: "Buys", meta: right, cell: (c) => num(c.getValue()) },
  { accessorKey: "sells", header: "Sales", meta: right, cell: (c) => num(c.getValue()) },
  { accessorKey: "last_filed", header: "Last filing", meta: right, cell: (c) => fmtDate(c.getValue()) },
  { accessorFn: (c) => c.score ?? undefined, id: "score", header: "Score", sortUndefined: "last", meta: { right: true, help: "score" }, cell: (c) => (c.getValue() == null ? <span className="text-ink-2">None</span> : c.getValue().toFixed(0)) },
  { accessorKey: "call", header: "Signal", meta: { help: "signal" }, cell: (c) => <CallTag call={c.getValue()} /> },
];
export default function Page() {
  const { data, error } = useData<Company[]>("companies");
  if (!data) return <Pending error={error} what="companies" />;
  return <div className="grid gap-4"><h1 className="py-2">Stocks</h1><Panel><p className="mb-4 max-w-[80ch] text-sm text-ink-2">Every stock a lawmaker has reported trading. Those bought in the last 180 days get a score and a signal for the next 90 days.</p>
    <DataTable rows={data} columns={columns} label="Companies" search="Find by ticker, name or sector" sort={[{ id: "score", desc: true }]} empty="No stock trades yet." /></Panel></div>;
}
