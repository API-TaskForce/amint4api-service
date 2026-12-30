import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { parse } from "yaml";
import { consumption, limit, money, overage, withoutCodes } from "./format";
import { type Datasheet, ownLimits, read, series, unusedLimits } from "./read";

const SMALL = `
associated_saas: Pigeon Mail
type: api_first
currency: EUR
consumption_units: [emails]
capacity:
  quota_free: {value: 100, unit: emails, period: {value: 1, unit: MONTH}, window_type: rolling}
  quota_paid: {value: 5000, unit: emails, period: {value: 1, unit: DAY}, overage_cost: {price: 1.5, value: 1000}, note: x}
  quota_lost: {value: 1, unit: emails, period: {value: 10, unit: SECOND}}
max_power:
  rate_send: {value: custom, unit: emails, period: {value: 1, unit: SECOND}}
plans:
  free: {price: 0, quota: quota_free}
  no: {price: custom, seats: 3, quota: [quota_paid], endpoints: {/send~v1: {rate: rate_send, workload: {unit: emails, min: 1, max: null}, alias_x: {quota: quota_free}}}}
scoring: {a: 1}
`;

describe("read", () => {
  const d = read(SMALL);
  const [free, no] = d.plans;

  it("reads plans, limits and endpoints", () => {
    expect(d.plans.map((p) => [p.name, p.price])).toEqual([
      ["free", 0],
      ["no", "custom"], // a name, and not a false
    ]);
    expect(limit(d.limits.get("quota_free")!)).toBe("100 emails / month");
    expect(limit(d.limits.get("quota_lost")!)).toBe("1 emails / 10 seconds");
    expect(limit(d.limits.get("rate_send")!)).toBe("Custom emails / second");
    expect(overage(d.limits.get("quota_paid")!, d.currency)).toBe("Then €1.50 per 1,000 more");
    expect(consumption(no!.endpoints[0]!.workload)).toBe("From 1 emails");
    expect(ownLimits(no!)).toEqual({ quotas: ["quota_free"], rates: ["rate_send"] });
  });

  it("gives the place of each value as the API does", () => {
    expect(free!.at).toBe("/plans/free/price");
    expect(no!.endpoints[0]!.at).toBe("/plans/no/endpoints/~1send~0v1");
    expect(d.limits.get("rate_send")!.at).toBe("/max_power/rate_send");
  });

  it("keeps what it does not know, and says what is missing", () => {
    expect(d.rest).toMatchObject({ scoring: { a: 1 }, type: "api_first" });
    expect(no!.rest).toEqual({ seats: 3 });
    expect(d.limits.get("quota_paid")!.rest).toEqual({ note: "x" });
    expect(unusedLimits(d).map((l) => l.id)).toEqual(["quota_lost"]);
    expect(consumption(null)).toBe("Not stated");
    expect(money(null, "USD")).toBe("Not stated");
  });

  it("does not break with any shape", () => {
    for (const x of [
      "plans: 1",
      "plans: [a]",
      "plans: {a: 1, b: null}",
      "capacity: {a: 1}\nplans: {a: {endpoints: {x: 3}}}",
    ])
      expect(() => read(x)).not.toThrow();
    for (const x of ["", "- a", "a: [", "text"]) expect(() => read(x)).toThrow();
  });
});

describe("series", () => {
  const plans = (names: string[]) => read(`plans: {${names.map((n) => `"${n}": {price: 1}`)}}`).plans;

  it("joins five or more plans that only change in a number", () => {
    const rows = series(
      plans(["Free", "Cloud 1M", "Cloud 2M", "Big", "Cloud 3M", "Cloud 4M", "Cloud 5M", "SG-1", "SG-2"]),
    );
    expect(rows.map((r) => r.plans.map((p) => p.name).join())).toEqual([
      "Free",
      "Cloud 1M,Cloud 2M,Cloud 3M,Cloud 4M,Cloud 5M",
      "Big",
      "SG-1",
      "SG-2",
    ]);
  });
});

it("takes the codes of the facts out of a description", () => {
  expect(withoutCodes("one call (F001, F017)")).toBe("one call");
  expect(withoutCodes("up to 20 (F053). Domains up to 100 (F050-F052).")).toBe(
    "up to 20. Domains up to 100.",
  );
});

/** Every value of the text, whatever its place. */
function leaves(x: unknown): string[] {
  if (x instanceof Map) return leaves([...x.values()]);
  if (Array.isArray(x)) return x.flatMap(leaves);
  if (typeof x === "object" && x !== null) return Object.values(x).flatMap(leaves);
  return x === null || x === undefined ? [] : [String(x)];
}

function keys(x: unknown): string[] {
  if (Array.isArray(x)) return x.flatMap(keys);
  return typeof x === "object" && x !== null ? Object.entries(x).flatMap(([k, v]) => [k, ...keys(v)]) : [];
}

// The Datasheets of the experiment, which are not in this repository (SC-001).
const folder = process.env.A4A_DATASHEETS;
describe.skipIf(!folder || !existsSync(folder))("real Datasheets", () => {
  for (const file of folder ? readdirSync(folder) : [])
    it(`does not lose any value of ${file}`, () => {
      const source = readFileSync(join(folder!, file), "utf8");
      const d: Datasheet = read(source);
      const whole = parse(source, { maxAliasCount: -1 });
      const found = [...leaves(d)].sort();
      for (const v of new Set(leaves(whole))) {
        const n = (list: string[]) => list.filter((x) => x === v).length;
        expect(n(found), v).toBeGreaterThanOrEqual(n(leaves(whole)));
      }
      const shown = new Set([...leaves(d), ...keys(d.conflicts), ...keys(d.extensions), ...keys(d.rest)]);
      for (const p of Object.keys(whole.plans)) expect(shown).toContain(p);
      expect(series(d.plans).flatMap((r) => r.plans)).toHaveLength(d.plans.length);
    });
});
