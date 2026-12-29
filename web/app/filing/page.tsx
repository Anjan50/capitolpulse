"use client";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { AuditSplit } from "@/components/audit-split";
import { PersonLink } from "@/components/links";
import { Panel, Pending } from "@/components/ui/primitives";
import { useData, type FilingPage } from "@/lib/data";
import { fmtDate, plural } from "@/lib/utils";

const PARSER: Record<string, string> = { text: "Read from the PDF's own text", vision: "Read from a scan by Claude, so check it closely", senate: "Read from the Senate web page", demo: "Demo data" };
function Body() {
  const doc = useSearchParams().get("doc");
  const { data: f, error } = useData<FilingPage>(doc ? `filings/${doc}` : null);
  if (!f) return <Pending error={doc ? error : "not-found"} what="filing" />;
  return (
    <div className="grid gap-4">
      <div className="py-2"><h1>Filing {f.doc}</h1><p className="mt-1 text-ink-2"><PersonLink id={f.filer}>{f.name}</PersonLink>, filed {fmtDate(f.filed)}. {plural(f.rows, "transaction")}. {PARSER[f.parser]}.{f.unread > 0 && ` ${plural(f.unread, "row")} could not be read.`} {f.url && <a className="link" href={f.url} target="_blank" rel="noreferrer">Open the original in a new tab</a>}</p></div>
      <Panel><AuditSplit url={f.url || null} records={f.records} /></Panel>
    </div>
  );
}
export default function Page() { return <Suspense fallback={<Pending error={null} what="filing" />}><Body /></Suspense>; }
