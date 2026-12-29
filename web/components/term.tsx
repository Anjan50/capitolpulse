"use client";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { GLOSSARY, type Word } from "@/lib/glossary";
import { cn } from "@/lib/utils";

/** A word with its plain-language meaning, shown on hover, focus or tap. Without children it is a small "?" button. */
export function Term({ k, children }: { k: Word; children?: ReactNode }) {
  const ref = useRef<HTMLButtonElement>(null), id = useId();
  const [at, setAt] = useState<{ left: number; top: number; up: boolean } | null>(null);
  const open = () => {
    const r = ref.current!.getBoundingClientRect(), w = 288, up = r.bottom + 150 > innerHeight;
    setAt({ left: Math.max(8, Math.min(innerWidth - w - 8, r.left)), top: up ? r.top - 6 : r.bottom + 6, up });
  };
  useEffect(() => {
    if (!at) return;
    const close = () => setAt(null), key = (e: KeyboardEvent) => e.key === "Escape" && close();
    addEventListener("scroll", close, true); addEventListener("keydown", key);
    return () => { removeEventListener("scroll", close, true); removeEventListener("keydown", key); };
  }, [at]);
  return (
    <>
      <button ref={ref} type="button" aria-describedby={at ? id : undefined} aria-label={children ? undefined : `What does "${GLOSSARY[k][0]}" mean?`}
        onMouseEnter={open} onMouseLeave={() => setAt(null)} onFocus={open} onBlur={() => setAt(null)} onClick={open}
        className={cn("cursor-help", children ? "text-left underline decoration-dotted decoration-ink-2 underline-offset-4" : "ml-1 inline-grid size-4 place-items-center rounded-full bg-raised text-[0.7rem] font-semibold text-ink-2 hover:text-ink")}>{children ?? "?"}</button>
      {at && createPortal(<span id={id} role="tooltip" style={{ left: at.left, top: at.top }} className={cn("pointer-events-none fixed z-50 w-72 rounded-md bg-ink px-3 py-2 text-left text-sm font-normal text-surface", at.up && "-translate-y-full")}><strong>{GLOSSARY[k][0]}.</strong> {GLOSSARY[k][1]}</span>, document.body)}
    </>
  );
}
