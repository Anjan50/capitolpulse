"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import dynamic from "next/dynamic";
import { useCallback, useRef, useState, type ReactNode } from "react";
import { Search } from "./search";
import { Button } from "./ui/primitives";
import { useData, type Meta } from "@/lib/data";
import { cn, fmtDate, num } from "@/lib/utils";

const NAV = [["/", "Overview"], ["/strategy", "Strategy"], ["/politicians", "Politicians"], ["/companies", "Stocks"], ["/filings", "Filings"], ["/market", "Market mood"], ["/method", "How it works"]] as const;
const PARENT: Record<string, string> = { "/politician": "/politicians", "/company": "/companies", "/filing": "/filings" };

const Assistant = dynamic(() => import("./assistant").then((m) => m.Assistant), { ssr: false });

export function Shell({ children }: { children: ReactNode }) {
  const raw = usePathname().replace(/\/$/, "") || "/", here = PARENT[raw] ?? raw;
  const { data: meta } = useData<Meta>("meta");
  const [chat, setChat] = useState(false), button = useRef<HTMLButtonElement>(null);
  const close = useCallback(() => { setChat(false); button.current?.focus(); }, []);
  return (
    <div className={cn(chat && "xl:pr-[25rem]")}>{chat && <Assistant onClose={close} />}
    <div className="mx-auto flex min-h-screen max-w-[1360px] flex-col px-4 sm:px-6">
      <a href="#main" className="sr-only focus:not-sr-only">Skip to content</a>
      <header className="flex flex-wrap items-center gap-x-6 gap-y-3 py-4">
        <Link href="/" className="text-lg font-bold tracking-tight">CapitolPulse</Link>
        <nav aria-label="Main" className="-mx-2 flex flex-wrap">
          {NAV.map(([href, label]) => (
            <Link key={href} href={href} aria-current={here === href ? "page" : undefined}
              className={cn("rounded-md px-2 py-1.5 text-ink-2 hover:text-ink", here === href && "font-semibold text-ink underline decoration-2 underline-offset-8")}>{label}</Link>
          ))}
        </nav>
        <div className="flex flex-1 items-center justify-end gap-2"><Search /><Button ref={button} variant="solid" className="shrink-0" aria-expanded={chat} onClick={() => (chat ? close() : setChat(true))}>Ask AI</Button></div>
      </header>
      {meta?.demo && <p role="status" className="mb-4 rounded-md bg-hidden px-4 py-2.5 font-medium text-[#13233a]">This is demo data. The lawmakers, companies and prices are invented.</p>}
      <main id="main" className="flex-1 pb-12">{children}</main>
      <footer className="border-t border-line py-6 text-sm text-ink-2">
        {meta && <p>Data as of {fmtDate(meta.as_of)}: {num(meta.filings)} {meta.chambers.join(" and ")} filings since {fmtDate(meta.first_filing)}. {num(meta.scanned)} are paper scans that have not been read yet.</p>}
        <p className="mt-1 max-w-[95ch]">For personal research, not investment advice. Federal law (5 U.S.C. 13107) bars using these reports for commercial purposes, other than news reporting to the public.</p>
      </footer>
    </div>
    </div>
  );
}
