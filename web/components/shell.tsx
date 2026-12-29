"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { useData, type Meta } from "@/lib/data";
import { cn, fmtDate, num } from "@/lib/utils";

const NAV = [["/", "Overview"], ["/politicians", "Politicians"], ["/companies", "Companies"], ["/filings", "Filings"], ["/market", "Market"], ["/method", "Method"]] as const;
const PARENT: Record<string, string> = { "/politician": "/politicians", "/company": "/companies", "/filing": "/filings" };

export function Shell({ children }: { children: ReactNode }) {
  const raw = usePathname().replace(/\/$/, "") || "/", here = PARENT[raw] ?? raw;
  const { data: meta } = useData<Meta>("meta");
  return (
    <div className="mx-auto flex min-h-screen max-w-[1360px] flex-col px-4 sm:px-6">
      <a href="#main" className="sr-only focus:not-sr-only">Skip to content</a>
      <header className="flex flex-wrap items-center gap-x-8 gap-y-2 py-4">
        <Link href="/" className="text-lg font-bold tracking-tight">CapitolPulse</Link>
        <nav aria-label="Main" className="-mx-2 flex flex-wrap">
          {NAV.map(([href, label]) => (
            <Link key={href} href={href} aria-current={here === href ? "page" : undefined}
              className={cn("rounded-md px-2 py-1.5 text-ink-2 hover:text-ink", here === href && "font-semibold text-ink underline decoration-2 underline-offset-8")}>{label}</Link>
          ))}
        </nav>
      </header>
      {meta?.demo && <p role="status" className="mb-4 rounded-md bg-hidden px-4 py-2.5 font-medium text-[#13233a]">This is demo data. The lawmakers, companies and prices are invented.</p>}
      <main id="main" className="flex-1 pb-12">{children}</main>
      <footer className="border-t border-line py-6 text-sm text-ink-2">
        {meta && <p>Data as of {fmtDate(meta.as_of)}: {num(meta.filings)} {meta.chambers.join(" and ")} filings since {fmtDate(meta.first_filing)}. {num(meta.scanned)} are paper scans that have not been read yet.</p>}
        <p className="mt-1 max-w-[95ch]">For personal research, not investment advice. Federal law (5 U.S.C. 13107) bars using these reports for commercial purposes, other than news reporting to the public.</p>
      </footer>
    </div>
  );
}
