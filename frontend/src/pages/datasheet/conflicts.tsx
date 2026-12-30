import { number, words } from "../../datasheet/format";
import type { Fields, Value } from "../../datasheet/read";
import type { Evidence } from "./evidence";
import { Tree } from "./tree";

const isFields = (x: unknown): x is Fields => typeof x === "object" && x !== null && !Array.isArray(x);
const simple = (x: unknown) => x === null || typeof x !== "object";

/** One point where the sources do not agree, with what each one says. Other shapes are drawn as they are written. */
export function Conflicts({ data, evidence }: { data: unknown; evidence: Evidence }) {
  const list = Array.isArray(data) ? data : [];
  if (!list.length)
    return data && !Array.isArray(data) ? (
      <Tree top data={data} evidence={evidence} />
    ) : (
      <p className="card text-soft p-8">The sources agree, or there was only one.</p>
    );
  return (
    <>
      <p className="text-soft mb-5 max-w-[68ch]">
        The pages of the provider say different things. The Datasheet keeps all of them, and the preferred one
        is in the plans.
      </p>
      <ul className="grid gap-3.5">
        {list.map((c, n) => {
          const key = `${n}`;
          const good =
            isFields(c) &&
            simple(c.field) &&
            Array.isArray(c.values) &&
            c.values.every((v) => isFields(v) && simple(v.value));
          if (!good)
            return (
              <li key={key} className="card px-5 py-4">
                <Tree data={c} evidence={evidence} />
              </li>
            );
          const { field, values, chosen, ...rest } = c;
          return (
            <li key={key} className="card px-5.5 py-5">
              <h3 className="font-semibold">{words(String(field ?? "Without a name"))}</h3>
              <ul className="mt-3 grid gap-2">
                {(values as Fields[]).map(({ value, facts, ...other }, i) => (
                  <li key={`${key}-${i}`} className="border-line border-s-2 ps-3.5">
                    <evidence.Value
                      label={words(String(field ?? ""))}
                      codes={Array.isArray(facts) ? facts.map(String) : undefined}
                    >
                      {number((value ?? null) as Value)}
                    </evidence.Value>
                    {Object.keys(other).length > 0 && (
                      <div className="soft">
                        <Tree data={other} evidence={evidence} />
                      </div>
                    )}
                  </li>
                ))}
              </ul>
              {chosen !== undefined && (
                <div className="mt-3">
                  <span className="soft">Preferred: </span>
                  <Tree data={chosen} evidence={evidence} />
                </div>
              )}
              {Object.keys(rest).length > 0 && <Tree data={rest} evidence={evidence} />}
            </li>
          );
        })}
      </ul>
    </>
  );
}
