"use client";
import type { ColumnDef } from "@tanstack/react-table";
import type { Trade } from "@/lib/data";
import { fmtDate, money, num, pct } from "@/lib/utils";
import { FilingLink, PersonLink, TickerLink } from "./links";
import { DataTable } from "./ui/data-table";
import { Signed } from "./ui/primitives";

const right = { right: true };
export function TradesTable({ rows, by, open }: { rows: Trade[]; by: "ticker" | "name"; open?: boolean }) {
  const columns: ColumnDef<Trade, any>[] = [
    by === "ticker"
      ? { accessorKey: "ticker", header: "Stock", cell: ({ row: { original: t } }) => <><TickerLink t={t.ticker} /><span className="block max-w-48 truncate text-ink-2">{t.company}</span></> }
      : { accessorKey: "name", header: "Politician", cell: ({ row: { original: t } }) => <PersonLink id={t.filer_id}>{t.name}</PersonLink> },
    { accessorKey: "buy_date", header: "Bought", cell: ({ row: { original: t } }) => <span className="whitespace-nowrap"><FilingLink doc={t.buy_doc}>{fmtDate(t.buy_date)}</FilingLink><span className="block text-ink-2">public {fmtDate(t.buy_filed)}</span></span> },
    ...(open ? [] : [{ accessorKey: "sell_date", header: "Sold", cell: ({ row: { original: t } }) => <span className="whitespace-nowrap">{t.sell_doc ? <FilingLink doc={t.sell_doc}>{fmtDate(t.sell_date)}</FilingLink> : fmtDate(t.sell_date)}</span> } as ColumnDef<Trade, any>]),
    { accessorKey: "holding_days", header: "Days held", meta: right, cell: (c) => num(c.getValue()) },
    { accessorKey: "est_cost", header: "Estimated cost", meta: { right: true, help: "estCost" }, cell: (c) => money(c.getValue()) },
    { accessorKey: "return_pct", header: "Gain or loss", meta: right, sortUndefined: "last", cell: (c) => <Signed v={c.getValue()} /> },
    { accessorKey: "alpha_pct", header: "Against the market", meta: { right: true, help: "versus" }, cell: (c) => <Signed v={c.getValue()} /> },
    { accessorKey: "actionable_return_pct", header: "If you had copied it", meta: { right: true, help: "fromFiling" }, cell: (c) => <Signed v={c.getValue()} /> },
    { accessorKey: "actionable_alpha_pct", header: "Copied, against the market", meta: right, cell: (c) => <Signed v={c.getValue()} /> },
    { id: "growth", header: "Company growth", enableSorting: false, cell: ({ row: { original: { growth: g } } }) => g ? <span className="whitespace-nowrap text-ink-2" title={`Fiscal year ended ${fmtDate(g.year_end)}`}>Revenue {pct(g.revenue_yoy, 0)}<br />Income {pct(g.net_income_yoy, 0)}, cash margin {g.fcf_margin == null ? "n/a" : `${g.fcf_margin.toFixed(0)}%`}</span> : <span className="text-ink-2">n/a</span> },
  ];
  return <DataTable rows={rows} columns={columns} label={open ? "Open positions" : "Closed trades"} search={by === "ticker" ? "Find a stock" : "Find a politician"} sort={[{ id: open ? "buy_date" : "sell_date", desc: true }]} pageSize={15}
    empty={open ? "No open positions found in the filings." : "No purchase has been matched to a later sale."} />;
}
