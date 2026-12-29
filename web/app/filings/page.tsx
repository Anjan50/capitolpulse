"use client";
import type { ColumnDef } from "@tanstack/react-table";
import { FilingLink, PersonLink } from "@/components/links";
import { DataTable } from "@/components/ui/data-table";
import { Panel, Pending } from "@/components/ui/primitives";
import { Upload } from "@/components/upload";
import { useData, type Filing } from "@/lib/data";
import { fmtDate } from "@/lib/utils";

const STATUS = { parsed: "Read", scanned: "Paper scan, not read", failed: "Could not be read" };
const columns: ColumnDef<Filing, any>[] = [
  { accessorKey: "filed", header: "Filed", cell: (c) => <span className="whitespace-nowrap">{fmtDate(c.getValue())}</span> },
  { accessorKey: "name", header: "Politician", cell: ({ row: { original: f } }) => <PersonLink id={f.filer}>{f.name}</PersonLink> },
  { accessorKey: "chamber", header: "Chamber" },
  { accessorFn: (f) => STATUS[f.status], id: "status", header: "Status", cell: ({ row: { original: f } }) => <>{STATUS[f.status]}{f.unread > 0 && <span className="text-sell-ink">, {f.unread} rows unreadable</span>}</> },
  { accessorKey: "rows", header: "Transactions", meta: { right: true } },
  { accessorKey: "doc", header: "Filing", cell: ({ row: { original: f } }) => f.status === "parsed" ? <FilingLink doc={f.doc}>Check {f.doc}</FilingLink> : <a className="link" href={f.url} target="_blank" rel="noreferrer">Open original {f.doc}</a> },
];
export default function Page() {
  const { data, error } = useData<Filing[]>("filings");
  if (!data) return <Pending error={error} what="filings" />;
  return <div className="grid gap-4"><h1 className="py-2">Filings</h1><Upload /><Panel><DataTable rows={data} columns={columns} label="Filings" search="Find by name, number or status" sort={[{ id: "filed", desc: true }]} empty="No filings yet." /></Panel></div>;
}
