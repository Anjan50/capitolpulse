"use client";
import { useEffect, useState, type DragEvent } from "react";
import { uploadUrl } from "@/lib/data";
import { cn, plural } from "@/lib/utils";
import { AuditSplit } from "./audit-split";
import { Button, Panel } from "./ui/primitives";

type Result = { parser: string; saved: boolean; doc_id: string | null; filer_name: string | null; unread_rows: number; transactions: Record<string, string | number | null>[] };

export function Upload() {
  const [file, setFile] = useState<File | null>(null), [url, setUrl] = useState<string | null>(null);
  const [result, setResult] = useState<Result | null>(null), [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false), [over, setOver] = useState(false);
  useEffect(() => { if (!file) return; const u = URL.createObjectURL(file); setUrl(u); return () => URL.revokeObjectURL(u); }, [file]);
  if (!uploadUrl) return null;

  async function send(f: File, save: boolean) {
    setBusy(true); setError(null);
    const body = new FormData(); body.set("file", f); body.set("save", String(save));
    try {
      const r = await fetch(uploadUrl!, { method: "POST", body }), j = await r.json();
      if (r.ok) setResult(j); else setError(typeof j.detail === "string" ? j.detail : "The server rejected the file.");
    } catch { setError("Could not reach the server. Check that the backend is running."); }
    setBusy(false);
  }
  const pick = (f?: File) => { if (f) { setFile(f); setResult(null); void send(f, false); } };
  const drop = (e: DragEvent) => { e.preventDefault(); setOver(false); pick(e.dataTransfer.files[0]); };
  return (
    <Panel title="Read a filing yourself" note="Drop a House Periodic Transaction Report PDF to see what gets extracted.">
      <label onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={drop}
        className={cn("block cursor-pointer rounded-md border-2 border-dashed border-line px-4 py-8 text-center focus-within:outline-2 focus-within:outline-accent", over && "border-accent bg-raised")}>
        <input type="file" accept="application/pdf" className="sr-only" onChange={(e) => pick(e.target.files?.[0])} />
        {busy ? "Reading the filing" : file ? `${file.name}. Drop another to replace it.` : "Drop a PDF here, or choose a file"}
      </label>
      {error && <p role="alert" className="mt-3 text-sell-ink">{error}</p>}
      {result && url && <div className="mt-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3"><p>{plural(result.transactions.length, "transaction")} read for {result.filer_name ?? "an unnamed filer"}{result.unread_rows > 0 && `, ${plural(result.unread_rows, "row")} could not be read`}.</p>
          {result.saved ? <p>Saved. It joins the analysis at the next compute.</p> : <Button variant="solid" disabled={busy} onClick={() => file && send(file, true)}>Save filing</Button>}</div>
        <AuditSplit url={url} records={result.transactions} />
      </div>}
    </Panel>
  );
}
