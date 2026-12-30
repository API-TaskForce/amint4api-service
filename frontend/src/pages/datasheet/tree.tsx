import { number, words } from "../../datasheet/format";
import type { Value } from "../../datasheet/read";
import type { Evidence } from "./evidence";

const CODE = /^F\d{3,}$/;
const isCodes = (x: unknown): x is string[] =>
  Array.isArray(x) && x.length > 0 && x.every((c) => CODE.test(String(c)));

/** Anything, as it is written. For the parts of a Datasheet that have no drawing of their own. */
export function Tree({ data, evidence, top = false }: { data: unknown; evidence: Evidence; top?: boolean }) {
  if (data === null || typeof data !== "object")
    return <span className="[overflow-wrap:anywhere]">{number((data ?? null) as Value)}</span>;
  const list = Array.isArray(data);
  const entries = Object.entries(data);
  if (!entries.length) return <span className="text-soft">Empty</span>;
  return (
    <ul className={top ? "grid gap-3.5" : "border-line my-1 border-s ps-4"}>
      {entries.map(([key, value]) => (
        <li key={key} className={top ? "card px-5 py-4" : "py-0.5"}>
          {!list && !isCodes(value) && <b className="font-semibold">{words(key)}: </b>}
          {isCodes(value) ? (
            <evidence.Value label={list ? "Evidence" : words(key)} codes={value}>
              See the evidence
            </evidence.Value>
          ) : (
            <Tree data={value} evidence={evidence} />
          )}
        </li>
      ))}
    </ul>
  );
}
