"use client";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { LagBar } from "@/components/lag-bar";
import { FilingLink, TickerLink } from "@/components/links";
import { TradesTable } from "@/components/trades-table";
import { DataTable } from "@/components/ui/data-table";
import { Panel, Pending, Signed, Stat, TypeTag } from "@/components/ui/primitives";
import { useData, type PoliticianPage } from "@/lib/data";
import { fmtDate, num, plural, range, share } from "@/lib/utils";

function Body() {
  const id = useSearchParams().get("id");
  const { data: p, error } = useData<PoliticianPage>(id ? `politicians/${id}` : null);
  if (!p) return <Pending error={id ? error : "not-found"} what="politician" />;
  return (
    <div className="grid gap-4">
      <div className="py-2"><h1>{p.name}</h1><p className="mt-1 text-ink-2">{[p.party, p.seat, p.chamber].filter(Boolean).join(", ")}</p>
        {p.committees.length > 0 && <p className="mt-1 max-w-[90ch] text-sm text-ink-2">Now sits on: {p.committees.map((c) => c.name.replace(/^(House|Senate) (Permanent )?(Select )?Committee on (the )?/, "")).join(", ")}</p>}</div>
      <Panel>
        <dl className="grid grid-cols-2 gap-x-8 gap-y-5 sm:grid-cols-3 lg:grid-cols-6">
          <Stat label="Closed trades" value={num(p.closed)} note={plural(p.open, "open position")} />
          <Stat label="Made money" value={share(p.win_rate)} note="of closed trades" />
          <Stat label="Beat the market" value={share(p.beat_rate)} note="over the same dates" />
          <Stat label="Average against the market" value={<Signed v={p.mean_alpha} />} note={<><Signed v={p.mean_actionable_alpha} /> if you copied</>} />
          <Stat label="Typical days held" value={p.median_holding ?? "n/a"} note="median" />
          <Stat label="Typically hidden for" value={p.median_lag == null ? "n/a" : plural(p.median_lag, "day")} note={p.late ? `${plural(p.late, "row")} past 45 days` : "None past 45 days"} />
        </dl>
      </Panel>
      <Panel title="Closed trades" note={`Each purchase is matched to the next sale, oldest first. Share counts are estimated from the dollar ranges.${p.sales_without_purchase ? ` ${plural(p.sales_without_purchase, "sale")} had no earlier purchase on file, so ${p.sales_without_purchase === 1 ? "it is" : "they are"} left out.` : ""}`}><TradesTable rows={p.closed_trades} by="ticker" /></Panel>
      <Panel title="Open positions" note="Bought and not reported sold. Returns run to the latest close."><TradesTable rows={p.open_trades} by="ticker" open /></Panel>
      <Panel title="Latest transactions" note={p.transactions > p.recent.length ? `The newest ${p.recent.length} of ${num(p.transactions)}, including bonds and options.` : "Including bonds and options."}>
        <DataTable rows={p.recent} label="Latest transactions" pageSize={15} empty="No transactions could be read from this person's filings." columns={[
          { accessorKey: "asset", header: "Asset", cell: ({ row: { original: t } }) => <>{t.ticker && ["ST", "EF"].includes(t.asset_type ?? "") && <><TickerLink t={t.ticker} /> </>}<span className="text-ink-2">{t.asset}</span></> },
          { accessorKey: "type", header: "Type", cell: (c) => <TypeTag type={c.getValue() as string} /> }, { accessorKey: "min", header: "Amount", cell: ({ row: { original: t } }) => <span className="whitespace-nowrap">{range(t.min, t.max)}</span> },
          { accessorKey: "date", header: "Traded", cell: (c) => <span className="whitespace-nowrap">{fmtDate(c.getValue() as string)}</span> },
          { accessorKey: "lag", header: "Hidden for", meta: { help: "delay" }, cell: (c) => <LagBar days={c.getValue() as number} /> },
          { accessorKey: "filed", header: "Made public", cell: ({ row: { original: t } }) => <span className="whitespace-nowrap"><FilingLink doc={t.doc}>{fmtDate(t.filed)}</FilingLink></span> }]} />
      </Panel>
    </div>
  );
}
export default function Page() { return <Suspense fallback={<Pending error={null} what="politician" />}><Body /></Suspense>; }
