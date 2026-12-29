"use client";
import Link from "next/link";
import { LagBar } from "@/components/lag-bar";
import { PersonLink, TickerLink } from "@/components/links";
import { OddsBar } from "@/components/forecast";
import { Term } from "@/components/term";
import { CallTag, Panel, Pending, Signed, Stat, Tag } from "@/components/ui/primitives";
import { useData, type Brief, type Dashboard, type Strategy } from "@/lib/data";
import { dollars, fmtDate, plural, range } from "@/lib/utils";

function Buyers({ b }: { b: Brief }) {
  const shown = b.buyers.slice(0, 3);
  return <>{shown.map((x, i) => <span key={x.id}>{i > 0 && ", "}<PersonLink id={x.id}>{x.name}</PersonLink></span>)}{b.buyers.length > 3 && ` and ${b.buyers.length - 3} more`}</>;
}

function ShortAnswer() {
  const { data: s } = useData<Strategy>("strategy"), all = s?.rules[0];
  if (!s?.market || !all) return null;
  const top = Math.max(s.market.final, all.final), rows = [["Bought an S&P 500 fund", s.market.final, "bg-ink-2"], ["Copied every purchase", all.final, "bg-accent"]] as const;
  return (
    <Panel title={all.call === "Bullish" ? "Copying them has beaten the market so far" : "Copying them has not beaten the market"} note={`What ${dollars(s.start_value)} became between ${fmtDate(s.from)} and ${fmtDate(s.to)}, after trading costs.`}>
      <ul className="grid gap-3">{rows.map(([label, v, fill]) => <li key={label}><p className="flex justify-between gap-3"><span>{label}</span><span className="font-semibold tabular-nums">{dollars(v)}</span></p><div aria-hidden className={`mt-1 h-3 rounded-r-[4px] ${fill}`} style={{ width: `${(v / top) * 100}%` }} /></li>)}</ul>
      <p className="mt-4 text-sm"><Link className="link" href="/strategy">See all {s.rules.length} strategies tested</Link></p>
    </Panel>
  );
}

export default function Page() {
  const { data, error } = useData<Dashboard>("dashboard");
  if (!data) return <Pending error={error} what="overview" />;
  const top = data.leaders[0], best = data.conviction[0], buys = data.latest;
  return (
    <div className="grid gap-4">
      <div className="py-2"><h1 className="max-w-[32ch]">What Congress bought, and how long it took to tell you</h1>
        <p className="mt-2 max-w-[75ch]">Members of the US House must report their stock trades within 45 days. This site reads those reports and checks how the trades turned out.</p></div>
      <div className="grid gap-4 lg:grid-cols-2">
        <ShortAnswer />
        <Panel title="How to read the tags" note="The same three colours are used on every page.">
          <dl className="grid grid-cols-[auto_1fr] items-baseline gap-x-4 gap-y-3 text-sm">
            <dt><Tag tone="good">Positive</Tag></dt><dd>A purchase, or a sign that has gone with beating the market.</dd>
            <dt><Tag tone="bad">Negative</Tag></dt><dd>A sale, or a sign that has gone with doing worse than the market.</dd>
            <dt><Tag tone="mid">Neutral</Tag></dt><dd>No clear sign either way. Most stocks land here, and that is a real answer.</dd>
          </dl>
          <p className="mt-4 text-sm text-ink-2">Words with a <Term k="market">dotted line</Term> or a question mark explain themselves when you point at or tap them.</p>
        </Panel>
      </div>
      <Panel>
        <dl className="grid gap-x-8 gap-y-5 sm:grid-cols-2 lg:grid-cols-4">
          <Stat label="Stocks several lawmakers bought" value={data.clusters.length} note={data.clusters[0] ? <>Most popular: <TickerLink t={data.clusters[0].ticker} />, {plural(data.clusters[0].buyers.length, "buyer")}</> : "None in the last 60 days"} />
          <Stat label="Best track record" value={top ? <PersonLink id={top.id}>{top.name}</PersonLink> : "None yet"} note={top && <><Signed v={top.shrunk_alpha} /> against the market, {plural(top.scored_trades, "trade")}</>} />
          <Stat label="Market mood" value={data.macro_score == null ? "n/a" : <span className="flex flex-wrap items-center gap-2">{data.macro_score.toFixed(0)} of 100 <Tag tone={data.macro_score >= 60 ? "good" : data.macro_score <= 40 ? "bad" : "mid"}>{data.macro_score >= 60 ? "Positive" : data.macro_score <= 40 ? "Negative" : "Neutral"}</Tag></span>} note={<Link className="link" href="/market">See why</Link>} />
          <Stat label="Highest score" value={best ? <TickerLink t={best.ticker} /> : "None yet"} note={best && `${best.score.toFixed(0)} of 100, filed ${fmtDate(best.last_filed)}`} />
        </dl>
      </Panel>
      <Panel title="Newest purchases" note="The striped bar is how long the trade stayed hidden. The vertical line marks the 45-day legal limit."
        action={<Link className="link text-sm" href="/filings">All filings</Link>}>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead><tr className="border-b border-line text-left text-ink-2"><th className="py-2 pr-2 font-medium">Stock</th><th className="px-2 font-medium">Buyer</th><th className="px-2 font-medium">Amount</th><th className="px-2 font-medium">Bought</th><th className="px-2 font-medium">Hidden for</th><th className="pl-2 font-medium">Made public</th></tr></thead>
            <tbody>{buys.map((t, i) => (
              <tr key={i} className="border-b border-line last:border-0">
                <td className="py-2 pr-2"><span className="flex items-center gap-2"><Tag tone="good">Bought</Tag><TickerLink t={t.ticker!} /></span></td><td className="px-2"><PersonLink id={t.filer}>{t.name}</PersonLink></td><td className="whitespace-nowrap px-2">{range(t.min, t.max)}</td>
                <td className="whitespace-nowrap px-2">{fmtDate(t.date)}</td><td className="px-2"><LagBar days={t.lag} /></td><td className="whitespace-nowrap pl-2">{fmtDate(t.filed)}</td>
              </tr>))}</tbody>
          </table>
        </div>
      </Panel>
      <div className="grid items-start gap-4 lg:grid-cols-[3fr_2fr]">
        <Panel title="Highest scores in recent filings" note={<><Term k="score">Conviction Score</Term> out of 100, with a <Term k="signal">signal</Term> for the next 90 days. <Link className="link" href="/method">How it works</Link></>}>
          <ul>{data.conviction.map((b) => {
            const h = b.horizons.find((x) => x.days === 90);
            return (
              <li key={b.ticker} className="grid grid-cols-[1fr_auto] gap-x-6 gap-y-1 border-b border-line py-3 last:border-0 sm:grid-cols-[1fr_14rem_auto]">
                <div className="min-w-0"><p className="truncate"><TickerLink t={b.ticker} /> <span className="text-ink-2">{b.name}</span></p><p className="text-sm text-ink-2">Bought by <Buyers b={b} /></p></div>
                <div className="col-span-2 row-start-2 text-sm sm:col-span-1 sm:row-start-auto">{h && <><CallTag call={h.call} /><OddsBar h={h} /></>}</div>
                <div className="text-right text-xl font-semibold tabular-nums" title="Conviction Score, 0 to 100">{b.score.toFixed(0)}</div>
              </li>);
          })}</ul>
          {!data.conviction.length && <p className="py-6 text-ink-2">No purchases were filed in the last 60 days.</p>}
        </Panel>
        <div className="grid gap-4">
          <Panel title="Bought by several lawmakers" note="Two or more bought within 30 days of each other.">
            <ul>{data.clusters.slice(0, 10).map((b) => (
              <li key={b.ticker} className="border-b border-line py-2.5 last:border-0">
                <p className="flex justify-between gap-3"><span className="min-w-0 truncate"><TickerLink t={b.ticker} /> <span className="text-ink-2">{b.name}</span></span><span className="whitespace-nowrap">{plural(b.buyers.length, "buyer")}{b.sellers > 0 && <span className="text-ink-2">, {plural(b.sellers, "seller")}</span>}</span></p>
                <p className="text-sm text-ink-2"><Buyers b={b} /></p>
              </li>))}</ul>
            {!data.clusters.length && <p className="py-6 text-ink-2">None in the last 60 days.</p>}
          </Panel>
          <Panel title="Best track records" note={<><Term k="record">Average result against the market</Term> if you had bought after each report. At least 10 finished trades.</>}>
            <ol>{data.leaders.map((p) => (
              <li key={p.id} className="flex justify-between gap-3 border-b border-line py-2 last:border-0"><PersonLink id={p.id}>{p.name}</PersonLink><span className="whitespace-nowrap tabular-nums"><Signed v={p.shrunk_alpha} /> <span className="text-sm text-ink-2">{plural(p.scored_trades, "trade")}</span></span></li>))}</ol>
          </Panel>
        </div>
      </div>
    </div>
  );
}
