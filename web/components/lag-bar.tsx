import { cn, plural } from "@/lib/utils";

/** Days between the trade and the public filing, drawn on a shared 0 to 90 day scale with the 45-day limit marked. */
export function LagBar({ days, className }: { days: number; className?: string }) {
  if (days < 0) return <span className="text-sm text-ink-2">Dates conflict on the form</span>;
  const late = days > 45;
  return (
    <span className={cn("inline-flex items-center gap-2 whitespace-nowrap", className)} title={`Public ${plural(days, "day")} after the trade${late ? ", past the 45-day limit" : ""}`}>
      <span aria-hidden className="relative h-2.5 w-24 rounded-[2px] bg-raised">
        <span className="hidden-time absolute inset-y-0 left-0 rounded-[2px]" style={{ width: `${Math.max(2, Math.min(100, (days / 90) * 100))}%` }} />
        <span className="absolute -inset-y-0.5 left-1/2 w-px bg-ink" />
      </span>
      <span>{plural(days, "day")}{late && <span className="font-medium text-sell-ink"> late</span>}</span>
    </span>
  );
}
