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
const CALLS = { Bullish: ["▲", "text-buy-ink"], Bearish: ["▼", "text-sell-ink"], Neutral: ["■", "text-ink-2"] } as const;
export const CallTag = ({ call }: { call: keyof typeof CALLS | null }) =>
  call ? <span className={cn("whitespace-nowrap font-medium", CALLS[call][1])}><span aria-hidden className="mr-1 text-[0.7em]">{CALLS[call][0]}</span>{call}</span> : <span className="text-ink-2">None</span>;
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
