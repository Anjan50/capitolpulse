"use client";
import Link from "next/link";
import { LagBar } from "@/components/lag-bar";
import { PersonLink, TickerLink } from "@/components/links";
import { OddsBar } from "@/components/forecast";
import { CallTag, Panel, Pending, Signed, Stat } from "@/components/ui/primitives";
import { useData, type Brief, type Dashboard } from "@/lib/data";
import { fmtDate, plural, range } from "@/lib/utils";

function Buyers({ b }: { b: Brief }) {
  const shown = b.buyers.slice(0, 3);
  return <>{shown.map((x, i) => <span key={x.id}>{i > 0 && ", "}<PersonLink id={x.id}>{x.name}</PersonLink></span>)}{b.buyers.length > 3 && ` and ${b.buyers.length - 3} more`}</>;
}

export default function Page() {
  const { data, error } = useData<Dashboard>("dashboard");
  if (!data) return <Pending error={error} what="overview" />;
  const top = data.leaders[0], best = data.conviction[0], buys = data.latest;
  return (
    <div className="grid gap-4">
      <h1 className="max-w-[32ch] py-2">What Congress bought, and how long it took to tell you</h1>
      <Panel>
        <dl className="grid gap-x-8 gap-y-5 sm:grid-cols-2 lg:grid-cols-4">
          <Stat label="Active buy clusters" value={data.clusters.length} note={data.clusters[0] ? <>Largest: <TickerLink t={data.clusters[0].ticker} />, {plural(data.clusters[0].buyers.length, "buyer")}</> : "No stock has two recent buyers"} />
          <Stat label="Best track record" value={top ? <PersonLink id={top.id}>{top.name}</PersonLink> : "None yet"} note={top && <><Signed v={top.shrunk_alpha} /> against the S&P 500, over {plural(top.scored_trades, "trade")}</>} />
          <Stat label="Market score" value={data.macro_score == null ? "n/a" : `${data.macro_score.toFixed(0)} of 100`} note={<Link className="link" href="/market">See the readings</Link>} />
          <Stat label="Highest conviction" value={best ? <TickerLink t={best.ticker} /> : "None"} note={best && `Scores ${best.score.toFixed(0)}, filed ${fmtDate(best.last_filed)}`} />
        </dl>
      </Panel>
      <Panel title="Newest purchases" note="The striped bar is the time between the trade and the public filing. The vertical line marks the 45-day legal limit."
        action={<Link className="link text-sm" href="/filings">All filings</Link>}>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead><tr className="border-b border-line text-left text-ink-2"><th className="py-2 pr-2 font-medium">Stock</th><th className="px-2 font-medium">Buyer</th><th className="px-2 font-medium">Amount</th><th className="px-2 font-medium">Bought</th><th className="px-2 font-medium">Kept from view</th><th className="pl-2 font-medium">Made public</th></tr></thead>
            <tbody>{buys.map((t, i) => (
              <tr key={i} className="border-b border-line last:border-0">
                <td className="py-2 pr-2"><TickerLink t={t.ticker!} /></td><td className="px-2"><PersonLink id={t.filer}>{t.name}</PersonLink></td><td className="whitespace-nowrap px-2">{range(t.min, t.max)}</td>
                <td className="whitespace-nowrap px-2">{fmtDate(t.date)}</td><td className="px-2"><LagBar days={t.lag} /></td><td className="whitespace-nowrap pl-2">{fmtDate(t.filed)}</td>
              </tr>))}</tbody>
          </table>
        </div>
      </Panel>
      <div className="grid items-start gap-4 lg:grid-cols-[3fr_2fr]">
        <Panel title="Highest conviction among recent filings" note={<>The 90-day call comes from how similar past filings turned out. <Link className="link" href="/method">How it works</Link></>}>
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
          <Panel title="Buy clusters" note="Two or more lawmakers bought within 30 days of each other.">
            <ul>{data.clusters.slice(0, 10).map((b) => (
              <li key={b.ticker} className="border-b border-line py-2.5 last:border-0">
                <p className="flex justify-between gap-3"><span className="min-w-0 truncate"><TickerLink t={b.ticker} /> <span className="text-ink-2">{b.name}</span></span><span className="whitespace-nowrap">{plural(b.buyers.length, "buyer")}{b.sellers > 0 && <span className="text-ink-2">, {plural(b.sellers, "seller")}</span>}</span></p>
                <p className="text-sm text-ink-2"><Buyers b={b} /></p>
              </li>))}</ul>
            {!data.clusters.length && <p className="py-6 text-ink-2">No clusters in the last 60 days.</p>}
          </Panel>
          <Panel title="Best track records" note="Average gain over the S&P 500 if you bought after the filing, pulled toward zero when there are few trades. At least 10 closed trades.">
            <ol>{data.leaders.map((p) => (
              <li key={p.id} className="flex justify-between gap-3 border-b border-line py-2 last:border-0"><PersonLink id={p.id}>{p.name}</PersonLink><span className="whitespace-nowrap tabular-nums"><Signed v={p.shrunk_alpha} /> <span className="text-sm text-ink-2">{plural(p.scored_trades, "trade")}</span></span></li>))}</ol>
          </Panel>
        </div>
      </div>
    </div>
  );
}
