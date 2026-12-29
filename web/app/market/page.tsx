"use client";
import { ScoreHistory } from "@/components/charts";
import { Gauge } from "@/components/gauge";
import { Panel, Pending, Tag } from "@/components/ui/primitives";
import { useData, type Macro } from "@/lib/data";

export default function Page() {
  const { data: m, error } = useData<Macro>("macro");
  if (!m) return <Pending error={error} what="market readings" />;
  const val = (v: number, unit: string) => `${v.toFixed(Math.abs(v) < 10 ? 2 : 1)}${unit === "%" ? "%" : ""}`;
  return (
    <div className="grid gap-4"><h1 className="pt-2">Market mood</h1><p className="max-w-[75ch] text-ink-2">Is the wider economy helping or hurting stocks right now? This averages the readings below into one number from 0 (bad) to 100 (good).</p>
      <div className="grid items-start gap-4 lg:grid-cols-[2fr_3fr]">
        <Panel title="Today" note="The plain average of the readings below."><Gauge score={m.score} />{m.ten_year != null && <p className="mt-4 text-sm text-ink-2">The 10-year Treasury yields {m.ten_year.toFixed(2)}%.</p>}</Panel>
        <Panel title="Week by week"><ScoreHistory points={m.history} /></Panel>
      </div>
      <Panel title="Readings" note="Each reading is placed on a line from a level that is usually bad for stocks (0) to one that is usually good (100). Those levels are judgement calls, not fitted to past returns.">
        <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr className="border-b border-line text-left text-ink-2"><th className="py-2 pr-2 font-medium">Reading</th><th className="px-2 text-right font-medium">Now</th><th className="px-2 text-right font-medium">Bad at</th><th className="px-2 text-right font-medium">Good at</th><th className="w-1/4 pl-4 font-medium">Score</th><th className="pl-4 font-medium">Signal</th></tr></thead>
          <tbody>{m.readings.map((r) => <tr key={r.key} className="border-b border-line last:border-0"><td className="py-2.5 pr-2">{r.label}<span className="block text-ink-2">{r.why}</span></td><td className="px-2 text-right">{r.value == null ? "n/a" : val(r.value, r.unit)}</td><td className="px-2 text-right text-ink-2">{val(r.bearish, r.unit)}</td><td className="px-2 text-right text-ink-2">{val(r.bullish, r.unit)}</td>
            <td className="pl-4">{r.score == null ? "Left out" : <span className="flex items-center gap-3"><span aria-hidden className="h-2 flex-1 rounded-[2px] bg-raised"><span className="block h-2 rounded-[2px] bg-accent" style={{ width: `${r.score}%` }} /></span><span className="w-7 text-right">{r.score.toFixed(0)}</span></span>}</td><td className="pl-4">{r.score != null && <Tag tone={r.score >= 60 ? "good" : r.score <= 40 ? "bad" : "mid"}>{r.score >= 60 ? "Positive" : r.score <= 40 ? "Negative" : "Neutral"}</Tag>}</td></tr>)}</tbody></table></div>
      </Panel>
      <Panel title="Not included"><ul className="grid gap-2 text-sm">{m.unavailable.map((u) => <li key={u.label}><span className="font-medium">{u.label}.</span> <span className="text-ink-2">{u.reason}</span></li>)}</ul></Panel>
    </div>
  );
}
