import type { Horizon } from "@/lib/data";
import { num } from "@/lib/utils";
import { CallTag } from "./ui/primitives";

const p = (v: number) => `${(v * 100).toFixed(0)}%`;

/** One horizon: the share of similar past filings that beat the S&P 500, with its 95% interval against the rate for a typical stock (the vertical line). */
export function OddsBar({ h }: { h: Omit<Horizon, "days"> }) {
  if (h.p_beat == null || h.p_low == null || h.p_high == null || h.p_usual == null) return <span className="text-ink-2">Too few past cases ({h.n})</span>;
  const x = (v: number) => `${Math.max(0, Math.min(100, ((v - 0.3) / 0.4) * 100))}%`;
  return (
    <span className="block" title={`95% interval ${p(h.p_low)} to ${p(h.p_high)}, from ${num(h.n)} past cases`}>
      <span aria-hidden className="relative block h-4">
        <span className="absolute inset-x-0 top-1/2 h-px bg-line" />
        <span className="absolute inset-y-0 w-px bg-ink-2" style={{ left: x(h.p_usual) }} />
        <span className="absolute top-1 h-2 rounded-[2px] bg-band" style={{ left: x(h.p_low), width: `calc(${x(h.p_high)} - ${x(h.p_low)})` }} />
        <span className="absolute top-0.5 h-3 w-1 -translate-x-1/2 rounded-[1px] bg-ink" style={{ left: x(h.p_beat) }} />
      </span>
      <span className="text-sm text-ink-2">{(h.p_beat * 100).toFixed(0)} in 100 beat the market. Typical stock: {(h.p_usual * 100).toFixed(0)}</span>
    </span>
  );
}

export function ForecastRows({ horizons }: { horizons: Horizon[] }) {
  if (!horizons.length) return <p className="text-ink-2">There is not enough history yet to forecast.</p>;
  return (
    <ul className="grid gap-4">
      {horizons.map((h) => (
        <li key={h.days} className="grid grid-cols-[5.5rem_1fr] items-start gap-x-4">
          <span><span className="mb-1 block font-medium">{h.days} days</span><CallTag call={h.call} /></span>
          <span><OddsBar h={h} />
            {h.excess_p10 != null && <span className="block text-sm text-ink-2">Most results: {h.excess_p10.toFixed(0)}% to +{h.excess_p90!.toFixed(0)}% against the market</span>}
          </span>
        </li>
      ))}
    </ul>
  );
}
