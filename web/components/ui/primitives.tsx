import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/utils";

const button = cva("inline-flex items-center justify-center gap-2 rounded-md text-sm font-medium transition-colors disabled:opacity-50 disabled:pointer-events-none cursor-pointer", {
  variants: {
    variant: { solid: "bg-accent text-surface hover:opacity-90", outline: "border border-line bg-surface hover:bg-raised", ghost: "hover:bg-raised" },
    size: { md: "h-9 px-3.5", sm: "h-8 px-2.5" },
  },
  defaultVariants: { variant: "outline", size: "md" },
});
export const Button = ({ className, variant, size, ...p }: ComponentProps<"button"> & VariantProps<typeof button>) => (
  <button type="button" className={cn(button({ variant, size }), className)} {...p} />
);
export const Input = ({ className, ...p }: ComponentProps<"input">) => (
  <input className={cn("h-9 rounded-md border border-line bg-surface px-3 text-sm placeholder:text-ink-2", className)} {...p} />
);
export const Panel = ({ title, note, action, children, className }: { title?: ReactNode; note?: ReactNode; action?: ReactNode; children: ReactNode; className?: string }) => (
  <section className={cn("min-w-0 rounded-lg bg-surface p-4 sm:p-5", className)}>
    {title && (
      <div className="mb-3 flex flex-wrap items-start justify-between gap-x-6 gap-y-2">
        <div className="max-w-[70ch]"><h2>{title}</h2>{note && <p className="mt-0.5 text-sm text-ink-2">{note}</p>}</div>
        {action}
      </div>
    )}
    {children}
  </section>
);
export const Stat = ({ label, value, note }: { label: string; value: ReactNode; note?: ReactNode }) => (
  <div className="min-w-0"><dt className="text-sm text-ink-2">{label}</dt><dd className="mt-0.5 text-xl font-semibold leading-tight">{value}</dd>{note && <dd className="mt-0.5 text-sm text-ink-2">{note}</dd>}</div>
);
const TONES = { good: ["▲", "bg-buy-bg text-buy-ink"], bad: ["▼", "bg-sell-bg text-sell-ink"], mid: ["●", "bg-mid-bg text-mid-ink"] } as const;
export type Tone = keyof typeof TONES;
/** Green, red or blue label. The mark and the word carry the meaning too, so it never rests on colour alone. */
export const Tag = ({ tone, children }: { tone: Tone; children: ReactNode }) => (
  <span className={cn("inline-flex items-center gap-1 whitespace-nowrap rounded-[5px] px-1.5 py-0.5 text-xs font-semibold leading-4", TONES[tone][1])}><span aria-hidden className="text-[0.65em]">{TONES[tone][0]}</span>{children}</span>
);
const CALLS = { Bullish: ["good", "Positive"], Bearish: ["bad", "Negative"], Neutral: ["mid", "Neutral"] } as const;
export const CallTag = ({ call, words }: { call: keyof typeof CALLS | null; words?: [string, string, string] }) =>
  call ? <Tag tone={CALLS[call][0]}>{words ? words[["Bullish", "Bearish", "Neutral"].indexOf(call)] : CALLS[call][1]}</Tag> : <span className="text-ink-2">None</span>;
const TYPES: Record<string, [Tone, string]> = { Purchase: ["good", "Bought"], Sale: ["bad", "Sold"], "Sale Partial": ["bad", "Sold part"] };
export const TypeTag = ({ type }: { type: string }) => { const [tone, word] = TYPES[type] ?? ["mid", type]; return <Tag tone={tone}>{word}</Tag>; };
export const Signed = ({ v, digits }: { v: number | null; digits?: number }) => (
  <span className={v == null ? "text-ink-2" : v > 0 ? "text-buy-ink" : v < 0 ? "text-sell-ink" : ""}>{v == null ? "n/a" : `${v > 0 ? "+" : ""}${v.toFixed(digits ?? 1)}%`}</span>
);
export function Pending({ error, what }: { error: string | null; what: string }) {
  if (!error) return <p role="status" className="py-16 text-center text-ink-2">Loading {what}</p>;
  return (
    <div role="alert" className="mx-auto max-w-[60ch] py-16 text-center">
      <p className="font-medium">{error === "not-found" ? `There is no data for this ${what}.` : `Could not load ${what}.`}</p>
      <p className="mt-1 text-ink-2">{error === "not-found" ? "Check the address, or pick one from its list page. If you just installed the app, run the refresh or demo command first." : `${error} Reload the page to try again.`}</p>
    </div>
  );
}
