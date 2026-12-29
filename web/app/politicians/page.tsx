"use client";
import type { ColumnDef } from "@tanstack/react-table";
import { PersonLink } from "@/components/links";
import { DataTable } from "@/components/ui/data-table";
import { Panel, Pending, Signed } from "@/components/ui/primitives";
import { useData, type Politician } from "@/lib/data";
import { fmtDate, num, share } from "@/lib/utils";

const right = { right: true };
const columns: ColumnDef<Politician, any>[] = [
  { accessorKey: "name", header: "Politician", cell: ({ row: { original: p } }) => <><PersonLink id={p.id}>{p.name}</PersonLink><span className="block text-ink-2">{[p.party, p.seat].filter(Boolean).join(", ")}</span></> },
  { accessorKey: "transactions", header: "Transactions", meta: right, cell: (c) => num(c.getValue()) },
  { accessorKey: "closed", header: "Closed trades", meta: right, cell: (c) => num(c.getValue()) },
  { accessorKey: "win_rate", header: "Made money", meta: right, cell: (c) => share(c.getValue()) },
  { accessorKey: "beat_rate", header: "Beat S&P 500", meta: right, cell: (c) => share(c.getValue()) },
  { accessorKey: "median_holding", header: "Typical days held", meta: right, cell: (c) => c.getValue() ?? "n/a" },
  { accessorKey: "mean_alpha", header: "Avg. vs S&P 500", meta: right, cell: (c) => <Signed v={c.getValue()} /> },
  { accessorKey: "shrunk_alpha", header: "Track record", meta: right, cell: (c) => <Signed v={c.getValue()} /> },
  { accessorKey: "median_lag", header: "Typical filing delay", meta: right, cell: (c) => (c.getValue() == null ? "n/a" : `${c.getValue()} days`) },
  { accessorKey: "late", header: "Filed late", meta: right, cell: (c) => num(c.getValue()) },
  { accessorKey: "last_filed", header: "Last filing", meta: right, cell: (c) => fmtDate(c.getValue()) },
];
export default function Page() {
  const { data, error } = useData<Politician[]>("politicians");
  if (!data) return <Pending error={error} what="politicians" />;
  return (
    <div className="grid gap-4"><h1 className="py-2">Politicians</h1>
      <Panel><p className="mb-4 max-w-[80ch] text-sm text-ink-2">Track record is the average result against the S&P 500 for someone who bought after each filing, pulled toward zero when there are few closed trades.</p>
        <DataTable rows={data} columns={columns} label="Politicians" search="Find by name, party or district" sort={[{ id: "transactions", desc: true }]} empty="No filings yet." /></Panel>
    </div>
  );
}
