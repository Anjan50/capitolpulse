"use client";
import { CandlestickSeries, ColorType, createChart, createSeriesMarkers, LineSeries, LineStyle, type IChartApi, type SeriesMarker, type Time } from "lightweight-charts";
import { useEffect, useMemo, useRef, useState } from "react";
import type { Period, Prices, Tx } from "@/lib/data";
import { cn, dollars, fmtDate, plural } from "@/lib/utils";
import { Button } from "./ui/primitives";

const css = (name: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

/** Re-renders when the system switches between light and dark, so canvas charts can re-read their colours. */
function useScheme() {
  const [dark, setDark] = useState(false);
  useEffect(() => {
    const q = matchMedia("(prefers-color-scheme: dark)"), on = () => setDark(q.matches);
    on(); q.addEventListener("change", on);
    return () => q.removeEventListener("change", on);
  }, []);
  return dark;
}
const base = () => ({
  autoSize: true,
  layout: { background: { type: ColorType.Solid, color: css("--surface") }, textColor: css("--ink-2"), fontFamily: getComputedStyle(document.body).fontFamily, fontSize: 12 },
  grid: { vertLines: { visible: false }, horzLines: { color: css("--line") } },
  rightPriceScale: { borderVisible: false }, timeScale: { borderColor: css("--line") },
  handleScroll: { vertTouchDrag: false },
});

type Day = { buys: Tx[]; sells: Tx[] };
const SPANS = [["6 months", 126], ["1 year", 252], ["All", 0]] as const;

export function PriceChart({ prices, txs }: { prices: Prices; txs: Tx[] }) {
  const box = useRef<HTMLDivElement>(null), chart = useRef<IChartApi | null>(null), dark = useScheme();
  const [span, setSpan] = useState(252);
  const [hover, setHover] = useState<string | null>(null);

  // Trades on weekends and holidays sit on the next trading day.
  const byDay = useMemo(() => {
    const m = new Map<string, Day>();
    for (const t of txs) {
      const buy = t.type === "Purchase";
      if (!buy && !t.type.startsWith("Sale")) continue;
      const day = prices.day.find((d) => d >= t.date);
      if (!day || t.date < prices.day[0]!) continue;
      const e = m.get(day) ?? { buys: [], sells: [] };
      (buy ? e.buys : e.sells).push(t);
      m.set(day, e);
    }
    return m;
  }, [prices, txs]);

  useEffect(() => {
    if (!box.current) return;
    const c = createChart(box.current, base());
    chart.current = c;
    // Candles stay neutral so green and red mean only "a lawmaker bought" and "a lawmaker sold".
    const ink = css("--ink-2"), surface = css("--surface");
    const s = c.addSeries(CandlestickSeries, { upColor: surface, borderUpColor: ink, wickUpColor: ink, downColor: ink, borderDownColor: ink, wickDownColor: ink });
    s.setData(prices.day.map((d, i) => ({ time: d as Time, open: prices.open[i]!, high: prices.high[i]!, low: prices.low[i]!, close: prices.close[i]! })));
    const label = (w: string, n: number) => (n > 1 ? `${w} ${n}` : w);
    const marks: SeriesMarker<Time>[] = [];
    for (const [d, e] of [...byDay].sort(([a], [b]) => a.localeCompare(b))) {
      if (e.buys.length) marks.push({ time: d as Time, position: "belowBar", shape: "arrowUp", color: css("--buy"), text: label("Buy", e.buys.length) });
      if (e.sells.length) marks.push({ time: d as Time, position: "aboveBar", shape: "arrowDown", color: css("--sell"), text: label("Sell", e.sells.length) });
    }
    createSeriesMarkers(s, marks);
    c.subscribeCrosshairMove((p) => setHover((p.time as string | undefined) ?? null));
    return () => { chart.current = null; c.remove(); };
  }, [prices, byDay, dark]);

  useEffect(() => {
    const n = prices.day.length;
    if (span) chart.current?.timeScale().setVisibleLogicalRange({ from: n - span, to: n + 3 });
    else chart.current?.timeScale().fitContent();
  }, [span, prices, byDay, dark]);

  const i = hover ? prices.day.indexOf(hover) : prices.day.length - 1, day = hover ? byDay.get(hover) : undefined;
  const who = (l: Tx[]) => { const names = [...new Set(l.map((t) => t.name))]; return names.slice(0, 3).join(", ") + (names.length > 3 ? ` and ${names.length - 3} more` : ""); };
  return (
    <div>
      <div className="mb-2 flex flex-wrap items-start justify-between gap-3">
        <div className="min-h-12 text-sm" aria-live="off">
          <p>{fmtDate(prices.day[i])}: closed at ${prices.close[i]?.toLocaleString("en-US")}</p>
          <p className="text-ink-2">{day ? <>{day.buys.length > 0 && <>▲ Bought by {who(day.buys)}. </>}{day.sells.length > 0 && <>▼ Sold by {who(day.sells)}.</>}</> : "Point at a marker to see who traded."}</p>
        </div>
        <div className="flex gap-1" role="group" aria-label="Time range">
          {SPANS.map(([label, n]) => <Button key={label} size="sm" variant="ghost" aria-pressed={span === n} className={cn(span === n && "bg-raised font-semibold")} onClick={() => setSpan(n)}>{label}</Button>)}
        </div>
      </div>
      <div ref={box} className="h-[420px]" role="img" aria-label="Daily price candles with lawmaker buy and sell markers. The same trades are listed in the table below." />
    </div>
  );
}

export function ScoreHistory({ points }: { points: [string, number][] }) {
  const box = useRef<HTMLDivElement>(null), dark = useScheme();
  const [at, setAt] = useState<[string, number] | null>(null);
  useEffect(() => {
    if (!box.current) return;
    const c = createChart(box.current, base());
    const s = c.addSeries(LineSeries, { color: css("--accent"), lineWidth: 2, priceLineVisible: false, lastValueVisible: true, priceFormat: { type: "price", precision: 0, minMove: 1 },
      autoscaleInfoProvider: () => ({ priceRange: { minValue: 0, maxValue: 100 } }) });
    s.setData(points.map(([time, value]) => ({ time: time as Time, value })));
    c.subscribeCrosshairMove((p) => { const v = p.seriesData.get(s) as { value: number } | undefined; setAt(v && p.time ? [p.time as string, v.value] : null); });
    c.timeScale().fitContent();
    return () => c.remove();
  }, [points, dark]);
  const shown = at ?? points[points.length - 1];
  return <div><p className="mb-2 text-sm text-ink-2">{shown && `${fmtDate(shown[0])}: ${shown[1].toFixed(0)}`}</p><div ref={box} className="h-64" role="img" aria-label="Market score by week" /></div>;
}

/** Quarterly bars for one measure. Revenue and EPS get separate charts because their scales differ. */
export function QuarterBars({ rows, field, title, format }: { rows: Period[]; field: "revenue" | "eps" | "net_income"; title: string; format: (v: number) => string }) {
  const data = rows.filter((r) => r[field] != null).slice(-8);
  if (!data.length) return <div><h3 className="font-medium">{title}</h3><p className="mt-2 text-sm text-ink-2">Not reported by the free data source.</p></div>;
  const vals = data.map((d) => d[field]!), top = Math.max(...vals, 0), bottom = Math.min(...vals, 0), size = top - bottom || 1;
  return (
    <figure>
      <figcaption className="mb-3 font-medium">{title}</figcaption>
      <div className="flex gap-2">
        {data.map((d) => {
          const v = d[field]!, h = (Math.abs(v) / size) * 100, y = ((top - Math.max(v, 0)) / size) * 100;
          return (
            <div key={d.end} className="min-w-0 max-w-16 flex-1 text-center" title={`Quarter ended ${fmtDate(d.end)}: ${format(v)}`}>
              <div className="text-xs">{format(v)}</div>
              <div className="relative my-1 h-28"><div className={cn("absolute inset-x-1 bg-accent", v >= 0 ? "rounded-t-[4px]" : "rounded-b-[4px]")} style={{ top: `${y}%`, height: `${Math.max(h, 1)}%` }} /></div>
              <div className="text-xs text-ink-2">{new Date(`${d.end}T00:00:00Z`).toLocaleDateString("en-US", { month: "short", year: "2-digit", timeZone: "UTC" })}</div>
            </div>
          );
        })}
      </div>
      <p className="sr-only">{plural(data.length, "quarter")}</p>
    </figure>
  );
}

export function GrowthChart({ days, rule, market, name }: { days: string[]; rule: number[]; market: number[]; name: string }) {
  const box = useRef<HTMLDivElement>(null), dark = useScheme();
  const [at, setAt] = useState<number | null>(null);
  useEffect(() => {
    if (!box.current) return;
    const c = createChart(box.current, base()), money = { type: "custom" as const, minMove: 1, formatter: dollars };
    const fund = c.addSeries(LineSeries, { color: css("--ink-2"), lineWidth: 2, lineStyle: LineStyle.Dashed, priceLineVisible: false, lastValueVisible: false, priceFormat: money });
    const mine = c.addSeries(LineSeries, { color: css("--accent"), lineWidth: 2, priceLineVisible: false, lastValueVisible: false, priceFormat: money });
    fund.setData(days.map((d, i) => ({ time: d as Time, value: market[i]! })));
    mine.setData(days.map((d, i) => ({ time: d as Time, value: rule[i]! })));
    c.subscribeCrosshairMove((p) => { const i = p.time ? days.indexOf(p.time as string) : -1; setAt(i < 0 ? null : i); });
    c.timeScale().fitContent();
    return () => c.remove();
  }, [days, rule, market, dark]);
  const i = at ?? days.length - 1;
  return (
    <div>
      <p className="mb-2 flex flex-wrap gap-x-5 gap-y-1 text-sm"><span className="text-ink-2">{fmtDate(days[i])}</span>
        <span><span aria-hidden className="mr-1.5 inline-block w-5 border-t-2 border-accent align-middle" />{name}: <span className="tabular-nums">{dollars(rule[i]!)}</span></span>
        <span><span aria-hidden className="mr-1.5 inline-block w-5 border-t-2 border-dashed border-ink-2 align-middle" />S&P 500 fund: <span className="tabular-nums">{dollars(market[i]!)}</span></span></p>
      <div ref={box} className="h-72" role="img" aria-label={`Growth of $10,000. ${name} ended at ${dollars(rule[rule.length - 1]!)}, the S&P 500 fund at ${dollars(market[market.length - 1]!)}.`} />
    </div>
  );
}
