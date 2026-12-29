"use client";
import { useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";
const BASE = process.env.NEXT_PUBLIC_BASE_PATH ?? "";
export const uploadUrl = API ? `${API}/api/upload` : null;

// Same documents either way: from the API when one is configured, else static files.
const urlFor = (path: string) => {
  const safe = path.split("/").map(encodeURIComponent).join("/");
  return API ? `${API}/api/${safe}` : `${BASE}/data/${safe}.json`;
};

const cache = new Map<string, Promise<unknown>>();
export function load<T>(path: string): Promise<T> {
  let hit = cache.get(path);
  if (!hit) {
    hit = fetch(urlFor(path)).then((r) => {
      if (r.status === 404) throw new Error("not-found");
      if (!r.ok) throw new Error(`The data source answered with an error (${r.status}).`);
      return r.json();
    });
    hit.catch(() => cache.delete(path));
    cache.set(path, hit);
  }
  return hit as Promise<T>;
}

export type Loaded<T> = { data: T | null; error: string | null };
export function useData<T>(path: string | null): Loaded<T> {
  const [state, setState] = useState<Loaded<T> & { path: string | null }>({ data: null, error: null, path: null });
  useEffect(() => {
    if (!path) return;
    let live = true;
    load<T>(path).then(
      (data) => live && setState({ data, error: null, path }),
      (e: Error) => live && setState({ data: null, error: e.message, path }),
    );
    return () => { live = false; };
  }, [path]);
  return state.path === path ? state : { data: null, error: null };
}

export type Call = "Bullish" | "Neutral" | "Bearish";
export type Horizon = {
  days: number; call: Call; n: number; blocks?: number; p_beat: number | null; p_usual?: number; p_low?: number; p_high?: number;
  excess_p10?: number; excess_median?: number; excess_p90?: number; band: string;
};
export type Meta = {
  generated: string; as_of: string; demo: boolean; filings: number; scanned: number; failed: number; transactions: number; chambers: string[];
  first_filing: string; tickers: number; tickers_priced: number; stock_rows: number; stock_rows_priced: number; closed: number; open: number; sales_without_purchase: number;
};
export type Tx = {
  doc: string; filer: string; name: string; party: string | null; ticker: string | null; asset: string; asset_type: string | null; type: string;
  date: string; filed: string; lag: number; min: number; max: number | null; owner: string;
};
export type Brief = {
  ticker: string; name: string; score: number; buyers: { id: string; name: string }[]; sellers: number; last_buy: string; last_filed: string;
  horizons: Horizon[]; flags: number;
};
export type Politician = {
  id: string; name: string; party: string | null; chamber: string; seat: string | null; transactions: number; purchases: number; closed: number; open: number;
  win_rate: number | null; beat_rate: number | null; median_holding: number | null; mean_alpha: number | null; mean_actionable_alpha: number | null;
  shrunk_alpha: number | null; scored_trades: number; median_lag: number | null; late: number; last_filed: string | null;
};
export type Trade = {
  filer_id: string; name: string; ticker: string; company: string; owner: string; buy_date: string; buy_filed: string; sell_date: string | null; sell_filed: string | null;
  est_cost: number; holding_days: number; return_pct: number | null; alpha_pct: number | null; actionable_return_pct: number | null; actionable_alpha_pct: number | null;
  buy_doc: string; sell_doc: string | null;
  growth: { year_end: string; revenue_yoy: number | null; net_income_yoy: number | null; fcf_margin: number | null } | null;
};
export type PoliticianPage = Politician & {
  committees: { code: string; name: string }[]; sales_without_purchase: number; closed_trades: Trade[]; open_trades: Trade[]; recent: Tx[];
};
export type Company = {
  ticker: string; name: string; sector: string | null; industry: string | null; buys: number; sells: number; buyers: number; last_filed: string;
  score: number | null; call: Call | null; priced: boolean;
};
export type Period = { end: string; revenue: number | null; net_income: number | null; fcf: number | null; eps: number | null };
export type Parts = { cluster: number; track_record: number; committee: number; growth: number; macro: number };
export type CompanyPage = Company & {
  forecast: {
    score: number; parts: Parts; buyers: { id: string; name: string; overlap: boolean }[]; sellers: { id: string; name: string }[]; growth: number | null;
    shrunk_alpha: number; last_buy: string; last_filed: string; horizons: Horizon[]; flags: string[];
  } | null;
  quarters: Period[]; years: Period[]; transactions: Tx[]; trades: Trade[];
};
export type Prices = { day: string[]; open: number[]; high: number[]; low: number[]; close: number[] };
export type RuleResult = { final: number; annual: number; worst_fall: number; call: Call; gap_low: number | null; gap_high: number | null; curve: number[]; avg_stocks: number; turnover: number };
export type Rule = RuleResult & { key: string; name: string; how: string; signals: number; holds: number; weight: number; today: { ticker: string; name: string; filed: string }[] };
type Range = { mean: number; low: number; high: number };
export type Strategy = {
  rules: Rule[]; foresight?: RuleResult; market: { final: number; annual: number; worst_fall: number; curve: number[] } | null; from?: string; to?: string; days?: string[];
  delay: { n: number; before: Range; after: Range } | null; sectors: { sector: string; buyers: number; sellers: number; call: Call; top: string[] }[];
  cost_pct: number; cap_pct: number; hold_days: number; start_value: number;
};
export type Dashboard = { macro_score: number | null; clusters: Brief[]; leaders: Politician[]; conviction: Brief[]; latest: Tx[] };
export type Macro = {
  score: number | null; history: [string, number][]; ten_year: number | null;
  readings: { key: string; label: string; unit: string; why: string; bearish: number; bullish: number; value: number | null; score: number | null }[];
  unavailable: { label: string; reason: string }[];
};
export type Model = {
  events: number; cuts: [number, number] | null; weights: Parts;
  horizons: Record<string, { n: number; bands: Omit<Horizon, "days">[]; rank_ic: { mean: number; low: number; high: number; blocks: number } | null }>;
};
export type Filing = { doc: string; filer: string; name: string; chamber: string; filed: string; status: "parsed" | "scanned" | "failed"; rows: number; unread: number; url: string };
export type FilingPage = Filing & { parser: string; records: Record<string, string | number | string[] | null>[] };
export const PART_LABELS: Record<keyof Parts, string> = {
  cluster: "How many lawmakers bought", track_record: "How their past trades did", committee: "Whether they oversee the industry", growth: "Company sales growth", macro: "Market mood",
};
