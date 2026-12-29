"use client";
import { useState } from "react";
import { Button } from "./ui/primitives";

type Record_ = Record<string, string | number | string[] | null>;
/** The original PDF beside the extracted fields, so a person can check one against the other. */
export function AuditSplit({ url, records }: { url: string | null; records: Record_[] }) {
  const [json, setJson] = useState(false), [limit, setLimit] = useState(20);
  const show = (v: Record_[string]) => (v == null || v === "" || (Array.isArray(v) && !v.length) ? <span className="text-ink-2">null</span> : Array.isArray(v) ? v.join("; ") : String(v));
  return (
    <div className="grid gap-4 lg:h-[80vh] lg:grid-cols-2">
      {url ? <iframe src={url} title="Original filing" className="h-[60vh] w-full rounded-md border border-line bg-raised lg:h-full" /> : <p className="grid place-items-center rounded-md border border-line bg-raised p-8 text-ink-2">There is no original PDF for this filing.</p>}
      <div className="flex min-h-0 min-w-0 flex-col">
        <div className="mb-2 flex gap-1" role="group" aria-label="View"><Button size="sm" variant="ghost" aria-pressed={!json} className={json ? "" : "bg-raised font-semibold"} onClick={() => setJson(false)}>Fields</Button><Button size="sm" variant="ghost" aria-pressed={json} className={json ? "bg-raised font-semibold" : ""} onClick={() => setJson(true)}>JSON</Button></div>
        <div className="min-h-0 overflow-auto rounded-md border border-line">
          {json ? <pre className="p-3 text-xs">{JSON.stringify(records, null, 2)}</pre> : <>
            {records.slice(0, limit).map((r, i) => (
              <dl key={i} className="grid grid-cols-[minmax(9rem,auto)_1fr] gap-x-4 border-b border-line p-3 text-sm last:border-0">
                {Object.entries(r).filter(([k]) => k !== "source_pdf_url").map(([k, v]) => <div key={k} className="contents"><dt className="text-ink-2">{k}</dt><dd className="min-w-0 break-words">{show(v)}</dd></div>)}
              </dl>))}
            {records.length > limit && <div className="p-3 text-center"><Button onClick={() => setLimit(limit + 50)}>Show more of {records.length} rows</Button></div>}
          </>}
        </div>
      </div>
    </div>
  );
}
