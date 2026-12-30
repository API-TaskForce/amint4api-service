/** How the values of a Datasheet are written. Nothing is rounded, and what is not stated is never zero. */
import type { Limit, Period, Use, Value } from "./read";

const LOCALE = "en-US";
const UNITS: Record<string, string> = {
  SECOND: "second",
  MIN: "minute",
  MINUTE: "minute",
  HOUR: "hour",
  DAY: "day",
  WEEK: "week",
  MONTH: "month",
  YEAR: "year",
};
const WINDOWS: Record<string, string> = {
  rolling: "Rolling window",
  fixed_utc_midnight: "Starts again at 00:00 UTC",
  fixed_billing_cycle: "Starts again with the billing cycle",
};

export const words = (x: string) => x.replaceAll("_", " ");
const capital = (x: string) => x.charAt(0).toUpperCase() + x.slice(1);

export function number(x: Value): string {
  if (x === null) return "Not stated";
  return typeof x === "number" ? x.toLocaleString(LOCALE, { maximumFractionDigits: 20 }) : capital(x);
}

export function money(x: Value, currency: string | null): string {
  if (typeof x !== "number") return number(x);
  const digits = { minimumFractionDigits: Number.isInteger(x) ? 0 : 2, maximumFractionDigits: 20 };
  try {
    return x.toLocaleString(LOCALE, { style: "currency", currency: currency ?? "", ...digits });
  } catch {
    return `${number(x)} ${currency ?? ""}`.trim(); // a currency that is not a known code
  }
}

export function every(p: Period): string {
  const unit = UNITS[p.unit.toUpperCase()] ?? words(p.unit);
  return p.value === 1 ? unit : `${p.value === null ? "?" : number(p.value)} ${unit}s`;
}

export function limit(l: Limit): string {
  return `${number(l.value)} ${words(l.unit ?? "")}${l.period ? ` / ${every(l.period)}` : ""}`;
}

export const resets = (l: Limit) => (l.window ? (WINDOWS[l.window] ?? words(l.window)) : null);

export function overage(l: Limit, currency: string | null): string | null {
  if (!l.overage) return null;
  const { price, value } = l.overage;
  if (price === null) return "More can be bought, at a price that is not stated";
  return `Then ${money(price, currency)} per ${value === null || value === 1 ? "each one" : number(value)} more`;
}

export function consumption(w: Use["workload"]): string {
  if (!w || (w.min === null && w.max === null))
    return w?.unit ? `Not stated, in ${words(w.unit)}` : "Not stated";
  const unit = words(w.unit ?? "");
  if (w.min === w.max) return `${number(w.min)} ${unit}`;
  if (w.max === null) return `From ${number(w.min)} ${unit}`;
  if (w.min === null) return `Up to ${number(w.max)} ${unit}`;
  return `${number(w.min)} to ${number(w.max)} ${unit}`;
}

/** Descriptions cite facts, such as (F001, F017). They are links already. */
export const withoutCodes = (x: string) =>
  x
    .replace(/\s*[([]?\bF\d{3,}(?:\s*[,-]\s*F\d{3,})*\b[)\]]?/g, "")
    .replace(/\s+([.,;:])/g, "$1")
    .trim();

export const date = (x: string) => new Date(x).toLocaleDateString("en-GB", { dateStyle: "medium" });
export const dollars = (x: number) => `$${x.toFixed(2)}`;
export const count = (n: number, one: string, many = `${one}s`) =>
  `${n.toLocaleString(LOCALE)} ${n === 1 ? one : many}`;
