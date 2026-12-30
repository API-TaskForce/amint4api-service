/**
 * Reads the text of a Datasheet (ACM2YAML 0.3) into something that can be drawn. It draws nothing: the style can
 * change without touching this file (FR-002).
 *
 * It does not calculate or complete anything. What is not in the text is `null`, and what is not known is kept in
 * `rest`, so that it can be shown as it is written (FR-003 and FR-005).
 */
import { parse } from "yaml";

export type Value = number | string | null;
export type Fields = Record<string, unknown>;
export type Period = { value: Value; unit: string };
export type Overage = { price: Value; value: Value; rest: Fields };

export type Limit = {
  id: string;
  kind: "quota" | "rate";
  value: Value;
  unit: string | null;
  period: Period | null;
  window: string | null;
  overage: Overage | null;
  /** Place in the Datasheet, to look for its facts. */
  at: string;
  rest: Fields;
};

export type Use = {
  path: string;
  quotas: string[];
  rates: string[];
  workload: { unit: string | null; min: Value; max: Value; description: string | null; rest: Fields } | null;
  aliases: { name: string; quotas: string[]; rates: string[]; rest: Fields }[];
  at: string;
  rest: Fields;
};

export type Plan = {
  name: string;
  price: Value;
  period: Period | null;
  quotas: string[];
  rates: string[];
  endpoints: Use[];
  at: string;
  rest: Fields;
};

export type Datasheet = {
  name: string | null;
  currency: string | null;
  units: string[];
  limits: Map<string, Limit>;
  plans: Plan[];
  conflicts: unknown;
  extensions: unknown;
  /** Header fields and unknown blocks. */
  rest: Fields;
};

const isFields = (x: unknown): x is Fields => typeof x === "object" && x !== null && !Array.isArray(x);
const fields = (x: unknown): Fields => (isFields(x) ? x : {});
const text = (x: unknown): string | null => (x === null || x === undefined ? null : String(x));
const value = (x: unknown): Value => (typeof x === "number" ? x : text(x));
const names = (x: unknown): string[] =>
  (Array.isArray(x) ? x : x === null || x === undefined ? [] : [x]).map(String);

/** JSON Pointer, as the API gives the places of the facts. */
export const pointer = (...path: string[]) =>
  path.map((p) => `/${p.replaceAll("~", "~0").replaceAll("/", "~1")}`).join("");

function without(x: Fields, ...known: string[]): Fields {
  return Object.fromEntries(Object.entries(x).filter(([key]) => !known.includes(key)));
}

function period(x: unknown): Period | null {
  return isFields(x) ? { value: value(x.value), unit: text(x.unit) ?? "" } : null;
}

function limits(block: string, kind: Limit["kind"], x: unknown): [string, Limit][] {
  return Object.entries(fields(x)).map(([id, content]) => {
    const l = fields(content);
    const overage = isFields(l.overage_cost)
      ? {
          price: value(l.overage_cost.price),
          value: value(l.overage_cost.value),
          rest: without(l.overage_cost, "price", "value"),
        }
      : null;
    const known = ["value", "unit", "window_type"];
    if (isFields(l.period)) known.push("period");
    if (overage) known.push("overage_cost");
    return [
      id,
      {
        id,
        kind,
        value: value(l.value),
        unit: text(l.unit),
        period: period(l.period),
        window: text(l.window_type),
        overage,
        at: pointer(block, id),
        rest: isFields(content) ? without(l, ...known) : { value: content },
      },
    ];
  });
}

function use(plan: string, path: string, content: unknown): Use {
  const e = fields(content);
  const w = isFields(e.workload) ? e.workload : null;
  const others = Object.entries(without(e, "quota", "rate", ...(w ? ["workload"] : [])));
  return {
    path,
    quotas: names(e.quota),
    rates: names(e.rate),
    workload: w && {
      unit: text(w.unit),
      min: value(w.min),
      max: value(w.max),
      description: text(w.description),
      rest: without(w, "unit", "min", "max", "description"),
    },
    aliases: others
      .filter((o): o is [string, Fields] => isFields(o[1]))
      .map(([name, a]) => ({
        name,
        quotas: names(a.quota),
        rates: names(a.rate),
        rest: without(a, "quota", "rate"),
      })),
    at: pointer("plans", plan, "endpoints", path),
    rest: Object.fromEntries(others.filter(([, x]) => !isFields(x))),
  };
}

/** Raises an error if the text is not YAML. A generated Datasheet could not be. */
export function read(source: string): Datasheet {
  const document: unknown = parse(source, { maxAliasCount: -1, uniqueKeys: false, logLevel: "error" });
  if (!isFields(document)) throw new Error("The text is not a Datasheet.");
  const plans = Object.entries(fields(document.plans)).map(([name, content]): Plan => {
    const p = fields(content);
    const known = ["price", "quota", "rate", "endpoints"];
    if (isFields(p.period)) known.push("period");
    return {
      name,
      price: value(p.price),
      period: period(p.period),
      quotas: names(p.quota),
      rates: names(p.rate),
      endpoints: Object.entries(fields(p.endpoints)).map(([path, e]) => use(name, path, e)),
      at: pointer("plans", name, "price"),
      rest: isFields(content) ? without(p, ...known) : { value: content },
    };
  });
  return {
    name: text(document.associated_saas),
    currency: text(document.currency),
    units: names(document.consumption_units),
    limits: new Map([
      ...limits("capacity", "quota", document.capacity),
      ...limits("max_power", "rate", document.max_power),
    ]),
    plans,
    conflicts: document.conflicts ?? null,
    extensions: document.extensions ?? null,
    rest: without(document, "capacity", "max_power", "plans", "conflicts", "extensions", "consumption_units"),
  };
}

/** The limits that only some endpoints of the plan have. */
export function ownLimits(plan: Plan): { quotas: string[]; rates: string[] } {
  const quotas = new Set<string>();
  const rates = new Set<string>();
  for (const e of plan.endpoints)
    for (const x of [e, ...e.aliases]) {
      for (const q of x.quotas) if (!plan.quotas.includes(q)) quotas.add(q);
      for (const r of x.rates) if (!plan.rates.includes(r)) rates.add(r);
    }
  return { quotas: [...quotas], rates: [...rates] };
}

/** The limits that nothing uses. They are strange, so they must be seen. */
export function unusedLimits(d: Datasheet): Limit[] {
  const used = new Set(
    d.plans.flatMap((p) => {
      const own = ownLimits(p);
      return [...p.quotas, ...p.rates, ...own.quotas, ...own.rates];
    }),
  );
  return [...d.limits.values()].filter((l) => !used.has(l.id));
}

export type Row = { plans: Plan[] };
const SERIES = 5;

/** Plans whose names only change in a number, such as Cloud 1M to Cloud 54M, go together if there are many. */
export function series(plans: Plan[]): Row[] {
  const family = (p: Plan) => (/\d/.test(p.name) ? p.name.replace(/\d[\d.,_]*\s*[kKmM]?\b/, "#") : null);
  const size = new Map<string, Plan[]>();
  for (const p of plans) {
    const f = family(p);
    if (f) size.set(f, [...(size.get(f) ?? []), p]);
  }
  const rows: Row[] = [];
  const done = new Set<string>();
  for (const p of plans) {
    const f = family(p);
    const all = f ? size.get(f)! : [];
    if (!f || all.length < SERIES) rows.push({ plans: [p] });
    else if (!done.has(f)) {
      done.add(f);
      rows.push({ plans: all });
    }
  }
  return rows;
}
