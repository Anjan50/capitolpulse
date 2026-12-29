import { Tag } from "./ui/primitives";

/** Market Bullishness Score on a 0 to 100 scale. */
export function Gauge({ score }: { score: number | null }) {
  if (score == null) return <p className="text-ink-2">Not enough readings to score the market.</p>;
  const word = score >= 60 ? "Positive" : score <= 40 ? "Negative" : "Neutral", tone = score >= 60 ? "good" : score <= 40 ? "bad" : "mid";
  return (
    <div role="img" aria-label={`Market score ${score.toFixed(0)} out of 100, ${word.toLowerCase()}`}>
      <div className="flex items-center gap-3"><span className="text-4xl font-bold tracking-tight">{score.toFixed(0)}</span><Tag tone={tone}>{word}</Tag></div>
      <div className="relative mt-3 h-3 rounded-[3px] bg-raised">
        <div className="absolute inset-y-0 left-0 rounded-[3px] bg-accent" style={{ width: `${score}%` }} />
        {[40, 60].map((v) => <div key={v} className="absolute -inset-y-1 w-px bg-ink-2" style={{ left: `${v}%` }} />)}
      </div>
      <div className="relative mt-1.5 h-5 text-sm text-ink-2">
        <span className="absolute left-0">Negative</span><span className="absolute left-1/2 -translate-x-1/2">Neutral</span><span className="absolute right-0">Positive</span>
      </div>
    </div>
  );
}
