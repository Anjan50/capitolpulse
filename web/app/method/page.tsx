"use client";
import { OddsBar } from "@/components/forecast";
import { CallTag, Panel, Pending } from "@/components/ui/primitives";
import { useData, type Meta, type Model } from "@/lib/data";
import { num, plural } from "@/lib/utils";

export default function Page() {
  const { data: m, error } = useData<Model>("model"), { data: meta } = useData<Meta>("meta");
  if (!m || !meta) return <Pending error={error} what="method" />;
  const ics = Object.entries(m.horizons).filter(([, h]) => h.rank_ic), proven = ics.filter(([, h]) => h.rank_ic!.low > 0), worse = ics.filter(([, h]) => h.rank_ic!.high < 0);
  return (
    <div className="grid gap-4"><h1 className="py-2">Does following Congress work?</h1>
      <Panel title={!ics.length ? "There is not enough history to say" : proven.length ? `Higher scores did better at ${proven.map(([d]) => d).join(" and ")} days` : worse.length ? `Higher scores did worse at ${worse.map(([d]) => d).join(" and ")} days` : "The score has not been shown to predict returns"}
        note={`${num(m.events)} past filings were scored with only what was public that day, then compared with what the stock did against the S&P 500.`}>
        <div className="grid gap-8 lg:grid-cols-3">{Object.entries(m.horizons).map(([days, h]) => (
          <div key={days}><h3 className="font-medium">After {days} days</h3>
            <ul className="mt-2 grid gap-3">{h.bands.map((b, i) => <li key={b.band}><p className="flex justify-between text-sm"><span>{b.band} score <span className="text-ink-2">{m.cuts && (i === 0 ? `up to ${m.cuts[0].toFixed(0)}` : i === 1 ? `${m.cuts[0].toFixed(0)} to ${m.cuts[1].toFixed(0)}` : `above ${m.cuts[1].toFixed(0)}`)}</span></span><CallTag call={b.call} /></p><OddsBar h={b} /><p className="text-sm text-ink-2">{plural(b.n, "case")}{b.excess_median != null && `, median result ${b.excess_median > 0 ? "+" : ""}${b.excess_median.toFixed(1)}%`}</p></li>)}</ul>
            {h.rank_ic && <p className="mt-3 text-sm text-ink-2">Correlation between score and result: {h.rank_ic.mean.toFixed(3)}, likely {h.rank_ic.low.toFixed(3)} to {h.rank_ic.high.toFixed(3)}. Zero means no link.</p>}
          </div>))}</div>
        <p className="mt-5 max-w-[80ch] text-sm text-ink-2">The vertical line is how often a typical stock beat the index over the same dates. It sits below 50% because a few big winners carry the index. The dark mark is the result, the grey bar its 95% interval. A call is Bullish or Bearish only when the whole bar is on one side of the line.</p>
      </Panel>
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Panel title="How trades are measured"><ul className="grid list-disc gap-2 pl-5">
          <li>Filings give dollar ranges, not share counts. Shares are estimated from the middle of the range and that day's price.</li>
          <li>A sale marked partial closes the oldest shares first. A full sale closes the whole position.</li>
          <li>"From filing" returns start at the first close after the report became public. They still end on the real sale date, which followers only learn later.</li>
          <li>Returns include dividends. The S&P 500 comparison uses the SPY fund over the same dates.</li>
          <li>Options, bonds and private funds are listed but not scored.</li></ul></Panel>
        <Panel title="What to be careful about"><ul className="grid list-disc gap-2 pl-5">
          <li>{num(meta.tickers - meta.tickers_priced)} of {num(meta.tickers)} stocks have no free price history, mostly because they were acquired or delisted. They cover {((1 - meta.stock_rows_priced / meta.stock_rows) * 100).toFixed(1)}% of trades and are missing from every result, which can flatter them.</li>
          <li>{num(meta.scanned)} paper filings have not been read.</li>
          <li>{num(meta.sales_without_purchase)} sales had no purchase on file, usually because it came before {meta.first_filing.slice(0, 4)}.</li>
          <li>Committee seats are today's. Past seats are not in the free data, so older scores can use a seat someone did not hold yet.</li>
          <li>Many trades are made by outside managers, or belong to a spouse or child.</li>
          <li>{meta.chambers.includes("Senate") ? "House and Senate filings are included." : "Only House filings are included."}</li></ul></Panel>
      </div>
    </div>
  );
}
