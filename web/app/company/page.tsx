"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { PriceChart, QuarterBars } from "@/components/charts";
import { ForecastRows } from "@/components/forecast";
import { LagBar } from "@/components/lag-bar";
import { FilingLink, PersonLink } from "@/components/links";
import { TradesTable } from "@/components/trades-table";
import { DataTable } from "@/components/ui/data-table";
import { CallTag, Panel, Pending, TypeTag } from "@/components/ui/primitives";
import { PART_LABELS, useData, type CompanyPage, type Model, type Parts, type Prices } from "@/lib/data";
import { fmtDate, money, num, pct, plural, range } from "@/lib/utils";

function Body() {
  const t = useSearchParams().get("t");
  const { data: c, error } = useData<CompanyPage>(t ? `companies/${t}` : null);
  const { data: prices, error: priceError } = useData<Prices>(c?.priced ? `prices/${t}` : null);
  const { data: model } = useData<Model>("model");
  if (!c) return <Pending error={t ? error : "not-found"} what="company" />;
  const f = c.forecast;
  return (
    <div className="grid gap-4">
      <div className="py-2"><h1>{c.name} <span className="font-normal text-ink-2">{c.ticker}</span></h1><p className="mt-1 text-ink-2">{[c.sector, c.industry].filter(Boolean).join(", ") || "Sector not known"}</p></div>
      <Panel>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">{f ? <><CallTag call={c.call} /><p className="min-w-0 flex-1 basis-80">{plural(f.buyers.length, "lawmaker")} bought around the latest purchase{f.sellers.length > 0 && `, and ${num(f.sellers.length)} sold`}. {{ Bullish: "Similar past purchases beat the market more often than a typical stock.", Bearish: "Similar past purchases beat the market less often than a typical stock.", Neutral: "Similar past purchases did about as well as a typical stock, so this is not a reason to buy or sell." }[c.call ?? "Neutral"]}{f.flags.length > 0 && ` There ${f.flags.length === 1 ? "is 1 thing" : `are ${f.flags.length} things`} to check below.`}</p></> : <p>No lawmaker has bought this stock in the last 180 days, so it has no signal. Since the records begin, there have been {plural(c.buys, "purchase")} and {plural(c.sells, "sale")}.</p>}</div>
      </Panel>
      <Panel title="Price and lawmaker trades" note="Green arrows are purchases and red arrows are sales, placed on the trade date.">
        {prices ? <PriceChart prices={prices} txs={c.transactions} /> : <p className="py-10 text-center text-ink-2">{c.priced ? (priceError ? "Could not load prices. Reload the page to try again." : "Loading prices") : "No price history from the free data source. The company may have been acquired, delisted or renamed."}</p>}
      </Panel>
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Panel title="Forecast" note={<>How often similar past purchases beat the market after the report came out. <Link className="link" href="/method">How reliable is this?</Link></>}>
          {f ? <>
            <ForecastRows horizons={f.horizons} />
            {f.flags.length > 0 && <div className="mt-5"><h3 className="font-medium">Before you act on this</h3><ul className="mt-1 list-disc pl-5 text-sm">{f.flags.map((x) => <li key={x}>{x}</li>)}</ul></div>}
          </> : <p className="text-ink-2">No lawmaker has bought this stock in the last 180 days, so there is no forecast.</p>}
        </Panel>
        {f && <Panel title={`Conviction Score: ${f.score.toFixed(0)} of 100`} note="Five signals with fixed weights. The filled part is what each one contributed.">
          <ul className="grid gap-3">{(Object.keys(PART_LABELS) as (keyof Parts)[]).map((k) => {
            const w = model?.weights[k] ?? 0, detail = { cluster: `${f.buyers.length} bought, ${f.sellers.length} sold and did not buy`, track_record: `${pct(f.shrunk_alpha)} against the market`, committee: `${f.buyers.filter((b) => b.overlap).length} of ${f.buyers.length} buyers oversee this industry`, growth: f.growth == null ? "Not known, scored neutral" : `${pct(f.growth * 100, 0)} last fiscal year`, macro: `${(f.parts.macro * 100).toFixed(0)} of 100` }[k];
            return <li key={k}><p className="flex justify-between gap-4 text-sm"><span>{PART_LABELS[k]} <span className="text-ink-2">{detail}</span></span><span className="whitespace-nowrap tabular-nums">{(f.parts[k] * w * 100).toFixed(0)} of {(w * 100).toFixed(0)}</span></p>
              <div aria-hidden className="mt-1 h-2 rounded-[2px] bg-raised" style={{ width: `${(w / 0.3) * 100}%` }}><div className="h-2 rounded-[2px] bg-accent" style={{ width: `${f.parts[k] * 100}%` }} /></div></li>;
          })}</ul>
          <p className="mt-4 text-sm text-ink-2">Bought by {f.buyers.map((b, i) => <span key={b.id}>{i > 0 && ", "}<PersonLink id={b.id}>{b.name}</PersonLink></span>)}</p>
        </Panel>}
      </div>
      <Panel title="Company results by quarter" note="Analyst estimates are not free, so beats and misses are not shown.">
        <div className="grid gap-8 md:grid-cols-2"><QuarterBars rows={c.quarters} field="revenue" title="Revenue" format={money} />{c.quarters.filter((q) => q.eps != null).length > 1 ? <QuarterBars rows={c.quarters} field="eps" title="Earnings per share, diluted" format={(v) => `$${v.toFixed(2)}`} /> : <QuarterBars rows={c.quarters} field="net_income" title="Net income" format={money} />}</div>
      </Panel>
      <Panel title="Matched trades" note="Purchases paired with later sales. Those without a sale date are still open."><TradesTable rows={c.trades} by="name" /></Panel>
      <Panel title="Every reported transaction"><DataTable rows={c.transactions} label="Transactions" pageSize={15} search="Find a politician" empty="None." columns={[
        { accessorKey: "name", header: "Politician", cell: ({ row: { original: x } }) => <PersonLink id={x.filer}>{x.name}</PersonLink> }, { accessorKey: "type", header: "Type", cell: ({ row: { original: x } }) => <TypeTag type={x.type} /> },
        { accessorKey: "min", header: "Amount", cell: ({ row: { original: x } }) => <span className="whitespace-nowrap">{range(x.min, x.max)}</span> }, { accessorKey: "owner", header: "Owner" },
        { accessorKey: "date", header: "Traded", cell: (x) => <span className="whitespace-nowrap">{fmtDate(x.getValue() as string)}</span> }, { accessorKey: "lag", header: "Hidden for", meta: { help: "delay" }, cell: (x) => <LagBar days={x.getValue() as number} /> },
        { accessorKey: "filed", header: "Made public", cell: ({ row: { original: x } }) => <span className="whitespace-nowrap"><FilingLink doc={x.doc}>{fmtDate(x.filed)}</FilingLink></span> }]} /></Panel>
    </div>
  );
}
export default function Page() { return <Suspense fallback={<Pending error={null} what="company" />}><Body /></Suspense>; }
