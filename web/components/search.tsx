"use client";
import { useRouter } from "next/navigation";
import { useId, useMemo, useState } from "react";
import { useData, type Company, type Politician } from "@/lib/data";
import { cn } from "@/lib/utils";

type Hit = { href: string; label: string; note: string };
/** Finds a politician or a stock from any page. The lists load the first time the box is used. */
export function Search() {
  const [q, setQ] = useState(""), [on, setOn] = useState(false), [open, setOpen] = useState(false), [at, setAt] = useState(0);
  const id = useId(), router = useRouter();
  const { data: people, error: e1 } = useData<Politician[]>(on ? "politicians" : null), { data: stocks, error: e2 } = useData<Company[]>(on ? "companies" : null);
  const hits = useMemo<Hit[]>(() => {
    const s = q.trim().toLowerCase();
    if (!s) return [];
    const p = (people ?? []).filter((x) => x.name.toLowerCase().includes(s)).slice(0, 5).map((x) => ({ href: `/politician/?id=${encodeURIComponent(x.id)}`, label: x.name, note: [x.party, x.seat].filter(Boolean).join(", ") }));
    const rank = (c: Company) => (c.ticker.toLowerCase() === s ? 0 : c.ticker.toLowerCase().startsWith(s) || c.name.toLowerCase().startsWith(s) ? 1 : 2);
    const c = (stocks ?? []).filter((x) => x.ticker.toLowerCase().startsWith(s) || x.name.toLowerCase().includes(s)).sort((a, b) => rank(a) - rank(b) || b.buyers - a.buyers).slice(0, 6).map((x) => ({ href: `/company/?t=${encodeURIComponent(x.ticker)}`, label: x.name, note: x.ticker }));
    return c[0] && stocks!.some((x) => x.ticker.toLowerCase() === s) ? [...c, ...p] : [...p, ...c];
  }, [q, people, stocks]);
  const go = (h?: Hit) => { if (h) { setOpen(false); setQ(""); router.push(h.href); } };
  const shown = open && q.trim() !== "";
  return (
    <div className="relative w-full sm:w-64" onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false); }}>
      <input type="search" role="combobox" aria-expanded={shown} aria-controls={id} aria-activedescendant={shown && hits[at] ? `${id}-${at}` : undefined} aria-label="Find a politician or stock" placeholder="Find a politician or stock" value={q} autoComplete="off"
        onFocus={() => { setOn(true); setOpen(true); }} onChange={(e) => { setQ(e.target.value); setAt(0); setOpen(true); }}
        onKeyDown={(e) => { if (e.key === "ArrowDown") { e.preventDefault(); setAt((i) => Math.min(hits.length - 1, i + 1)); } else if (e.key === "ArrowUp") { e.preventDefault(); setAt((i) => Math.max(0, i - 1)); } else if (e.key === "Enter") go(hits[at]); else if (e.key === "Escape") setOpen(false); }}
        className="h-9 w-full rounded-md border border-line bg-surface px-3 text-sm placeholder:text-ink-2" />
      {shown && <ul id={id} role="listbox" className="absolute inset-x-0 top-10 z-30 overflow-hidden rounded-md border border-line bg-surface py-1 text-sm">
        {hits.map((h, i) => <li key={h.href} id={`${id}-${i}`} role="option" aria-selected={i === at} onMouseEnter={() => setAt(i)} onMouseDown={(e) => { e.preventDefault(); go(h); }} className={cn("flex cursor-pointer justify-between gap-3 px-3 py-1.5", i === at && "bg-raised")}><span className="truncate">{h.label}</span><span className="shrink-0 text-ink-2">{h.note}</span></li>)}
        {!hits.length && <li className="px-3 py-1.5 text-ink-2">{e1 || e2 ? "Could not load the list." : people && stocks ? "No match." : "Loading"}</li>}
      </ul>}
    </div>
  );
}
