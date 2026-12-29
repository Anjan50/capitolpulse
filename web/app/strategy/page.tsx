"use client";
import Link from "next/link";
import { useState } from "react";
import { GrowthChart } from "@/components/charts";
import { TickerLink } from "@/components/links";
import { Term } from "@/components/term";
import { CallTag, Panel, Pending, Signed } from "@/components/ui/primitives";
import { useData, type Strategy } from "@/lib/data";
import { cn, dollars, fmtDate, num, plural } from "@/lib/utils";

const VERDICT: [string, string, string] = ["Beat the market", "Trailed the market", "No clear edge"];

export default function Page() {
  const { data: s, error } = useData<Strategy>("strategy");
  const [key, setKey] = useState("all");
  if (!s) return <Pending error={error} what="strategy results" />;
  if (!s.market || !s.rules.length) return <div className="grid gap-4"><h1 className="py-2">Does copying Congress pay?</h1><Panel><p className="text-ink-2">There is not enough history yet to test any strategy.</p></Panel></div>;
  const m = s.market, all = s.rules[0]!, rule = s.rules.find((r) => r.key === key) ?? all, won = s.rules.filter((r) => r.call === "Bullish"), top = [...s.rules].sort((a, b) => b.final - a.final)[0]!;
  const tilt = (c: string) => s.sectors.filter((x) => x.call === c).map((x) => x.sector);
  return (
    <div className="grid gap-4">
      <div className="py-2">
        <h1>Does copying Congress pay?</h1>
        <p className="mt-2 max-w-[75ch] text-lg">{won.length ? <>{won.length === 1 ? "One rule" : `${won.length} rules`} out of {s.rules.length} beat a plain S&P 500 fund by more than luck would explain: {won.map((r) => r.name.toLowerCase()).join(", ")}.</> : <>Not reliably. None of the {s.rules.length} rules tested here beat a plain S&P 500 fund by more than luck would explain.</>}</p>
      </div>
      <Panel title={`What ${dollars(s.start_value)} became`} note={`From ${fmtDate(s.from)} to ${fmtDate(s.to)}, after trading costs. Pick a rule to see it on the chart.`}>
        <div className="grid gap-x-8 gap-y-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
          <div>
            <div className="flex items-baseline justify-between gap-3 border-b border-line px-3 pb-3"><span><span className="font-medium">Just buy the S&P 500 fund</span><span className="block text-sm text-ink-2">The yardstick. Worst fall {m.worst_fall.toFixed(0)}%</span></span><span className="text-xl font-semibold tabular-nums">{dollars(m.final)}</span></div>
            <ul className="mt-2 grid gap-1" role="group" aria-label="Rules">{s.rules.map((r) => (
              <li key={r.key}><button type="button" aria-pressed={r.key === rule.key} onClick={() => setKey(r.key)} className={cn("w-full cursor-pointer rounded-md px-3 py-2 text-left hover:bg-raised", r.key === rule.key && "bg-raised shadow-[inset_3px_0_0_var(--accent)]")}>
                <span className="flex items-baseline justify-between gap-3"><span className="font-medium">{r.name}</span><span className="text-lg font-semibold tabular-nums">{dollars(r.final)}</span></span>
                <span className="mt-0.5 flex items-center justify-between gap-3 text-sm text-ink-2"><span>Worst fall {r.worst_fall.toFixed(0)}%</span><CallTag call={r.call} words={VERDICT} /></span>
              </button></li>))}</ul>
          </div>
          <div className="min-w-0"><GrowthChart days={s.days!} rule={rule.curve} market={m.curve} name={rule.name} />
            <p className="mt-3 text-sm">{rule.how} It held about {plural(rule.avg_stocks, "stock")} at a time and grew {rule.annual.toFixed(1)}% a year, against {m.annual.toFixed(1)}% for the fund.</p>
            {rule.gap_low != null && <p className="mt-1 text-sm text-ink-2"><Term k="likely">Likely range</Term> of its yearly gap to the market: <span className="whitespace-nowrap">{rule.gap_low.toFixed(0)} to {rule.gap_high! > 0 ? "+" : ""}{rule.gap_high!.toFixed(0)} points</span>.{rule.key === top.key && rule.final > m.final && rule.call === "Neutral" && " It ended ahead, but the range includes zero, so that could be luck."}</p>}
          </div>
        </div>
      </Panel>

      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Panel title="How a strategy desk would use this" note="A general way to work with these filings. It is not advice about your own money.">
          <ol className="grid list-decimal gap-3 pl-5">
            {won.length ? <li><strong className="font-semibold">Treat a winning rule as a small bet.</strong> One good stretch can end. Keep checking it against the fund.</li>
              : <li><strong className="font-semibold">Keep the index fund as the core.</strong> Nothing here has earned the right to replace it.</li>}
            <li><strong className="font-semibold">Use filings as a reading list.</strong> A purchase by several lawmakers is a reason to research a company, not a reason to buy it.</li>
            <li><strong className="font-semibold">Set limits before you start.</strong> These tests never put more than {s.cap_pct}% in one stock. A single stock can fall much further than the market.</li>
            <li><strong className="font-semibold">Look for reasons to say no.</strong> Check who sold, how late the report was and how far the price has already moved. Each stock page lists these under "Before you act on this".</li>
            <li><strong className="font-semibold">Decide what would change your mind.</strong> A rule earns the green tag only when its whole likely range is above zero. Until then, wait.</li>
          </ol>
        </Panel>
        {s.delay && <Panel title="Does the filing delay matter?" note={`Average result against the market over ${num(s.delay.n)} purchases.`}>
            <dl className="grid grid-cols-2 gap-6">{([["Before the public knew", s.delay.before], [`In the ${s.hold_days} days after`, s.delay.after]] as const).map(([label, d]) => <div key={label}><dt className="text-sm text-ink-2">{label}</dt><dd className="mt-0.5 text-xl font-semibold"><Signed v={d.mean} /></dd><dd className="text-sm text-ink-2">Likely range {d.low.toFixed(1)}% to {d.high >= 0.05 ? "+" : ""}{d.high.toFixed(1)}%</dd></div>)}</dl>
            <p className="mt-3 text-sm">{s.delay.before.low > 0 ? "Lawmakers' picks gained on the market before anyone else could see them. That gain is out of reach for followers." : "Lawmakers' picks were not clearly ahead of the market even before the reports came out, so faster reports would not have helped much."}{s.foresight && ` Buying on the day of each trade, which nobody outside could do, would have turned ${dollars(s.start_value)} into ${dollars(s.foresight.final)}.`}</p>
          </Panel>}
      </div>
      <Panel title="Where lawmakers are moving" note={`People who bought or sold in each industry in the last ${s.hold_days} days. ${tilt("Bearish").length > tilt("Bullish").length ? "More industries lean toward selling." : tilt("Bullish").length > tilt("Bearish").length ? "More industries lean toward buying." : "There is no overall lean."}`}>
        {s.sectors.length ? <ul className="grid gap-x-8 md:grid-cols-2 xl:grid-cols-3">{s.sectors.map((x) => (
          <li key={x.sector} className="grid grid-cols-[1fr_auto] gap-x-3 border-b border-line py-2"><span className="font-medium">{x.sector}</span><CallTag call={x.call} words={["More buying", "More selling", "No clear lean"]} />
            <span className="col-span-2 text-sm text-ink-2">{num(x.buyers)} bought, {num(x.sellers)} sold{x.top.length > 0 && <>. Most bought: {x.top.map((t, i) => <span key={t}>{i > 0 && ", "}<TickerLink t={t} /></span>)}</>}</span></li>))}</ul> : <p className="text-ink-2">No trades were made in this period.</p>}
      </Panel>

      <Panel title={`What "${rule.name}" holds now`} note={rule.holds ? `${plural(rule.holds, "stock")} at ${rule.weight}% each${rule.holds * rule.weight < 99 ? ", with the rest in the S&P 500 fund" : ""}.${rule.holds > rule.today.length ? ` The ${rule.today.length} most recent are shown.` : ""} This shows how the test works and is not a list to buy.` : undefined}>
        {rule.today.length ? <ul className="grid gap-x-8 sm:grid-cols-2 lg:grid-cols-4">{rule.today.map((h) => <li key={h.ticker} className="min-w-0 border-b border-line py-2"><p className="truncate"><TickerLink t={h.ticker} /> <span className="text-ink-2">{h.name}</span></p><p className="text-sm text-ink-2">Filed {fmtDate(h.filed)}</p></li>)}</ul> : <p className="text-ink-2">Nothing right now. No recent filing meets this rule.</p>}
      </Panel>
      <Panel title="How the test works"><ul className="grid max-w-[85ch] list-disc gap-1.5 pl-5 text-sm">
        <li>Each rule sees only filings that were already public. It updates once a week and holds a stock for {s.hold_days} days after its filing.</li>
        <li>Each trade costs {s.cost_pct.toFixed(1)}% of its value. Taxes are not counted, and frequent trading usually means more tax.</li>
        <li>Testing five rules gives luck five chances, so a verdict needs a stricter 99% range.</li>
        <li>Stocks that were bought out or went bankrupt are often missing from free price data, which can flatter the rules.</li>
        <li>Past results do not tell you what happens next. The <Link className="link" href="/method">How it works</Link> page covers the score in the same way.</li></ul></Panel>
    </div>
  );
}
