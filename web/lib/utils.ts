import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export const cn = (...inputs: ClassValue[]) => twMerge(clsx(inputs));

const dateFmt = new Intl.DateTimeFormat("en-US", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
export const fmtDate = (d: string | null | undefined) => (d ? dateFmt.format(new Date(`${d}T00:00:00Z`)) : "");
export const pct = (v: number | null | undefined, digits = 1) => (v == null ? "n/a" : `${v > 0 ? "+" : ""}${v.toFixed(digits)}%`);
export const share = (v: number | null | undefined) => (v == null ? "n/a" : `${v.toFixed(0)}%`);

const compact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1, style: "currency", currency: "USD" });
export const money = (v: number | null | undefined) => (v == null ? "n/a" : compact.format(v));
const whole = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
export const dollars = (v: number) => whole.format(v);
export const num = (v: number) => v.toLocaleString("en-US");
export const range = (lo: number, hi: number | null) => (hi == null ? `Over ${money(lo)}` : lo === hi ? money(lo) : `${money(lo)} to ${money(hi)}`);
export const plural = (n: number, one: string, many = `${one}s`) => `${num(n)} ${n === 1 ? one : many}`;
