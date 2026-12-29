/** Talks to an AI provider straight from the browser, with a key the user supplies. There is no server in between. */
export type ProviderId = "openrouter" | "anthropic" | "gemini" | "openai" | "custom";
export type Provider = { name: string; hint: string; base: string; keys?: string };
export const PROVIDERS: Record<ProviderId, Provider> = {
  openrouter: { name: "OpenRouter", hint: "One key for models from many companies, including some free ones.", base: "https://openrouter.ai/api/v1", keys: "https://openrouter.ai/settings/keys" },
  anthropic: { name: "Claude", hint: "A Claude Console key. A claude.ai plan is billed separately.", base: "https://api.anthropic.com", keys: "https://platform.claude.com/settings/keys" },
  gemini: { name: "Gemini", hint: "A Google AI Studio key.", base: "https://generativelanguage.googleapis.com/v1beta", keys: "https://aistudio.google.com/apikey" },
  openai: { name: "OpenAI", hint: "An OpenAI platform key. A ChatGPT plan is billed separately.", base: "https://api.openai.com/v1", keys: "https://platform.openai.com/api-keys" },
  custom: { name: "Other", hint: "Any service with an OpenAI-style address, or a model running on this computer.", base: "" },
};
export type Config = { provider: ProviderId; key: string; model: string; base?: string };
export type Msg = { role: "user" | "assistant"; text: string };
export type ModelInfo = { id: string; name: string };

const STORE = "capitolpulse.ai.v1";
export type Saved = { active: ProviderId | null; configs: Partial<Record<ProviderId, Config>> };
export const EMPTY: Saved = { active: null, configs: {} };
export function readSaved(): Saved {
  try { const s = JSON.parse(localStorage.getItem(STORE) ?? "null"); return s && typeof s === "object" && s.configs ? s : EMPTY; } catch { return EMPTY; }
}
/** Returns false when the browser refuses to store it, for example in a locked-down private window. */
export function writeSaved(s: Saved): boolean {
  try { if (Object.keys(s.configs).length) localStorage.setItem(STORE, JSON.stringify(s)); else localStorage.removeItem(STORE); return true; } catch { return false; }
}

export class AiError extends Error {}
function explain(status: number, detail: string): AiError {
  const d = detail.replace(/\s+/g, " ").slice(0, 220), tail = d ? ` The provider said: ${d}` : "";
  if (status === 401 || status === 403 || /api key not valid|invalid.{0,12}api.?key/i.test(d)) return new AiError(`The key was not accepted. Check that you copied all of it and chose the right provider.${tail}`);
  if (status === 402 || /credit|billing|quota/i.test(d)) return new AiError(`This account has no credit or quota left for the model.${tail}`);
  if (status === 429) return new AiError(`Too many requests. Wait a minute and try again.${tail}`);
  if (status === 404) return new AiError(`That model or address was not found.${tail}`);
  return new AiError(`The provider answered with an error (${status}).${tail}`);
}
const unreachable = () => new AiError("Could not reach the provider. Check your connection, the address, and any ad or script blocker.");

async function call(url: string, init: RequestInit): Promise<Response> {
  let r: Response;
  try { r = await fetch(url, { ...init, referrerPolicy: "no-referrer", credentials: "omit" }); } catch (e) { if ((e as Error).name === "AbortError") throw e; throw unreachable(); }
  if (r.ok) return r;
  const body = await r.text();
  let detail = body;
  try { const j = JSON.parse(body), e = (Array.isArray(j) ? j[0] : j).error; detail = typeof e === "string" ? e : e?.message ?? ""; } catch { detail = ""; }
  throw explain(r.status, detail);
}
const baseOf = (c: Pick<Config, "provider" | "base">) => (c.provider === "custom" ? (c.base ?? "").trim().replace(/\/+$/, "") : PROVIDERS[c.provider].base);
export function baseProblem(base: string): string | null {
  try { const u = new URL(base); return u.protocol === "https:" || ["localhost", "127.0.0.1"].includes(u.hostname) ? null : "Use an https address, so your key is not sent in the open."; } catch { return "Enter the full address, such as https://example.com/v1."; }
}
const bearer = (key: string): Record<string, string> => (key ? { Authorization: `Bearer ${key}` } : {});

async function claude(key: string) {
  const { default: Anthropic } = await import("@anthropic-ai/sdk");
  // The key belongs to the person using this browser, so calling from the page is intended.
  return { Anthropic, client: new Anthropic({ apiKey: key, dangerouslyAllowBrowser: true }) };
}
async function claudeCall<T>(key: string, run: (c: Awaited<ReturnType<typeof claude>>["client"]) => Promise<T>): Promise<T> {
  const { Anthropic, client } = await claude(key);
  try { return await run(client); } catch (e) {
    if (e instanceof Anthropic.APIUserAbortError) throw new DOMException("Stopped", "AbortError");
    if (e instanceof Anthropic.APIConnectionError) throw unreachable();
    if (e instanceof Anthropic.APIError && e.status) throw explain(e.status, (e.error as { error?: { message?: string } } | undefined)?.error?.message ?? e.message);
    throw e;
  }
}

/** Checks the key with a free request and returns the models it can use. */
export async function listModels(c: Omit<Config, "model">): Promise<ModelInfo[]> {
  const base = baseOf(c), byName = (a: ModelInfo, b: ModelInfo) => a.name.localeCompare(b.name);
  if (c.provider === "anthropic") return claudeCall(c.key, async (client) => (await client.models.list({ limit: 100 })).data.map((m) => ({ id: m.id, name: m.display_name })));
  if (c.provider === "gemini") {
    const j = await (await call(`${base}/models?pageSize=1000`, { headers: { "x-goog-api-key": c.key } })).json();
    return (j.models as { name: string; displayName: string; supportedGenerationMethods?: string[] }[]).filter((m) => m.supportedGenerationMethods?.includes("generateContent")).map((m) => ({ id: m.name.replace(/^models\//, ""), name: m.displayName }));
  }
  if (c.provider === "openrouter") await call(`${base}/key`, { headers: bearer(c.key) }); // the model list is public, so check the key first
  const j = await (await call(`${base}/models`, { headers: bearer(c.key) })).json();
  const all = ((j.data ?? []) as { id: string; name?: string }[]).map((m) => ({ id: m.id, name: m.name ?? m.id }));
  if (c.provider === "openrouter") return all.filter((m) => !m.id.endsWith(":batch")).sort(byName);
  if (c.provider === "openai") return all.filter((m) => /^(gpt|o\d|chatgpt)/.test(m.id) && !/audio|realtime|image|tts|transcribe|search|instruct/.test(m.id)).sort((a, b) => byName(b, a));
  return all.sort(byName);
}
export function suggestModel(p: ProviderId, models: ModelInfo[]): string {
  const first = (...tests: RegExp[]) => { for (const t of tests) { const m = models.find((x) => t.test(x.id)); if (m) return m.id; } return models[0]?.id ?? ""; };
  if (p === "anthropic") return first(/^claude-opus-5-6$/, /^claude-opus/, /^claude/);
  if (p === "openrouter") return first(/^openrouter\/auto$/, /^anthropic\/claude-opus/);
  if (p === "gemini") return first(/^gemini-(?!.*(image|tts|live|audio|embedding|banana)).*latest$/, /^gemini-(?!.*(image|tts|live|audio|embedding|banana))/);
  return first(/./);
}

async function* events(r: Response): AsyncGenerator<any> {
  const reader = r.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buf = "";
  for (;;) {
    const { done, value } = await reader.read();
    buf += done ? "\n" : value;
    const lines = buf.split(/\r?\n/);
    buf = lines.pop()!;
    for (const l of lines) {
      const d = l.startsWith("data:") ? l.slice(5).trim() : "";
      if (d && d !== "[DONE]") yield JSON.parse(d);
    }
    if (done) return;
  }
}
const REFUSED = "The model declined to answer that. Try asking it another way, or pick another model.", CUT = "The answer was cut off because it reached the length limit.";

/** Streams an answer, calling onText with each new piece. */
export async function ask(c: Config, system: string, messages: Msg[], onText: (t: string) => void, signal?: AbortSignal): Promise<void> {
  let got = false;
  const out = (t: string) => { if (t) { got = true; onText(t); } };
  const base = baseOf(c), json = { "Content-Type": "application/json" };
  let end = "";
  if (c.provider === "anthropic") {
    end = await claudeCall(c.key, async (client) => {
      const s = client.messages.stream({ model: c.model, max_tokens: 16000, system: [{ type: "text", text: system, cache_control: { type: "ephemeral" } }], messages: messages.map((m) => ({ role: m.role, content: m.text })) }, { signal });
      s.on("text", out);
      return (await s.finalMessage()).stop_reason ?? "";
    });
  } else if (c.provider === "gemini") {
    const body = { systemInstruction: { parts: [{ text: system }] }, contents: messages.map((m) => ({ role: m.role === "user" ? "user" : "model", parts: [{ text: m.text }] })) };
    const r = await call(`${base}/models/${encodeURIComponent(c.model)}:streamGenerateContent?alt=sse`, { method: "POST", headers: { ...json, "x-goog-api-key": c.key }, body: JSON.stringify(body), signal });
    for await (const e of events(r)) {
      if (e.promptFeedback?.blockReason) end = "refusal";
      const part = e.candidates?.[0];
      for (const p of part?.content?.parts ?? []) if (!p.thought) out(p.text ?? "");
      if (part?.finishReason === "MAX_TOKENS") end = "max_tokens"; else if (part?.finishReason && part.finishReason !== "STOP") end = "refusal";
    }
  } else {
    const r = await call(`${base}/chat/completions`, { method: "POST", headers: { ...json, ...bearer(c.key) }, body: JSON.stringify({ model: c.model, stream: true, messages: [{ role: "system", content: system }, ...messages.map((m) => ({ role: m.role, content: m.text }))] }), signal });
    for await (const e of events(r)) {
      if (e.error) throw explain(Number(e.error.code) || 500, String(e.error.message ?? ""));
      out(e.choices?.[0]?.delta?.content ?? "");
      const f = e.choices?.[0]?.finish_reason;
      if (f === "length") end = "max_tokens"; else if (f === "content_filter") end = "refusal";
    }
  }
  if (end === "refusal") throw new AiError(REFUSED);
  if (end === "max_tokens") throw new AiError(CUT);
  if (!got) throw new AiError("The model sent back an empty answer. Try again or pick another model.");
}
