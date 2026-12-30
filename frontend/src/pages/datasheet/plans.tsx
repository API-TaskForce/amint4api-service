import { useId, useRef, useState } from "react";
import { Icon } from "../../components/icons";
import {
  consumption,
  count,
  every,
  limit,
  money,
  overage,
  resets,
  withoutCodes,
  words,
} from "../../datasheet/format";
import {
  type Datasheet,
  type Limit,
  ownLimits,
  type Plan,
  series,
  type Use,
  unusedLimits,
} from "../../datasheet/read";
import type { Evidence } from "./evidence";
import { Tree } from "./tree";

type Common = { d: Datasheet; evidence: Evidence };

function OneLimit({ l, label, d, evidence }: Common & { l: Limit; label: string }) {
  const more = overage(l, d.currency);
  const reset = resets(l);
  return (
    <div>
      <evidence.Value at={l.at} label={label}>
        {limit(l)}
      </evidence.Value>
      {more && <span className="soft block">{more}</span>}
      {reset && <span className="soft block">{reset}</span>}
      {Object.keys(l.rest).length > 0 && <Tree data={l.rest} evidence={evidence} />}
    </div>
  );
}

function Limits({ ids, label, d, evidence }: Common & { ids: string[]; label: string }) {
  return ids.map((id) => {
    const l = d.limits.get(id);
    return l ? (
      <OneLimit key={id} l={l} label={label} d={d} evidence={evidence} />
    ) : (
      <div key={id}>{words(id)}</div>
    );
  });
}

function LimitBox({
  title,
  all,
  own,
  ...common
}: Common & { title: string; all: string[]; own: string[]; label: string }) {
  return (
    <div className="grid content-start justify-items-start gap-1">
      <span className="soft">{title}</span>
      <Limits ids={all} {...common} />
      {!all.length && !own.length && <span className="text-soft">Not stated</span>}
      {own.length > 0 && (
        <>
          <span className={`soft ${all.length ? "mt-1.5" : ""}`}>
            For some endpoints{own.length > 2 ? `, 2 of ${own.length}` : ""}
          </span>
          <Limits ids={own.slice(0, 2)} {...common} />
        </>
      )}
    </div>
  );
}

function PlanCard(
  props: Common & { plans: Plan[]; chosen: Plan; onChoose: (p: Plan, go?: boolean) => void },
) {
  const { plans, chosen, onChoose, d, evidence } = props;
  const [at, setAt] = useState(0);
  const slider = useId();
  const p = plans[at]!;
  const is = p === chosen;
  const own = ownLimits(p);
  return (
    // biome-ignore lint/a11y/useKeyWithClickEvents: the button of the card does the same
    <article
      onClick={() => onChoose(p)}
      className={`card flex min-w-0 cursor-pointer flex-col gap-4 p-5.5 transition ${is ? "border-mint ring-mint from-pale to-card shadow-lift bg-linear-to-b to-45% ring-1" : "hover:border-mint hover:shadow-lift"}`}
    >
      {plans.length > 1 && (
        <div>
          <label htmlFor={slider} className="soft">
            {plans.length} sizes, {words(plans[0]!.name)} to {words(plans.at(-1)!.name)}
          </label>
          <input
            id={slider}
            type="range"
            min={0}
            max={plans.length - 1}
            value={at}
            aria-valuetext={words(p.name)}
            onChange={(e) => {
              const n = e.target.valueAsNumber;
              setAt(n);
              onChoose(plans[n]!);
            }}
            className="accent-go block h-8 w-full"
          />
        </div>
      )}
      <h3 className="text-lg leading-tight font-semibold [overflow-wrap:anywhere]">{words(p.name)}</h3>
      <div>
        <evidence.Value at={p.at} label={`Price of ${words(p.name)}`}>
          <span className="font-serif text-[2.7rem] leading-none">
            {p.price === 0 ? "Free" : money(p.price, d.currency)}
          </span>
        </evidence.Value>
        {p.price !== 0 && p.price !== null && (
          <span className="soft ms-2">
            {p.period ? `per ${every(p.period)}` : typeof p.price === "number" && "period not stated"}
          </span>
        )}
      </div>
      <LimitBox
        title="Quota"
        all={p.quotas}
        own={own.quotas}
        label={`Quota of ${words(p.name)}`}
        d={d}
        evidence={evidence}
      />
      <LimitBox
        title="Rate"
        all={p.rates}
        own={own.rates}
        label={`Rate of ${words(p.name)}`}
        d={d}
        evidence={evidence}
      />
      {Object.keys(p.rest).length > 0 && <Tree data={p.rest} evidence={evidence} />}
      <button
        type="button"
        aria-pressed={is}
        onClick={(e) => {
          e.stopPropagation();
          onChoose(p, true);
        }}
        className="border-line text-mint mt-auto flex min-h-11 items-center justify-between border-t pt-3 text-sm font-semibold"
      >
        {p.endpoints.length ? count(p.endpoints.length, "endpoint") : "No endpoints stated"}
        <Icon name="arrow" size={17} />
      </button>
    </article>
  );
}

function Row({ e, p, isNew, d, evidence }: Common & { e: Use; p: Plan; isNew: boolean }) {
  const only = (ids: string[], of: string[]) => ids.filter((id) => !of.includes(id));
  const own = [...only(e.quotas, p.quotas), ...only(e.rates, p.rates)];
  const cell = "block py-1 md:table-cell md:border-t md:border-line md:px-5 md:py-3.5 md:align-top";
  return (
    <tr className="hover:bg-pale/45 border-line block border-t px-4.5 py-3 md:table-row md:border-0">
      <td className={cell}>
        <code className="font-mono text-sm [overflow-wrap:anywhere]">{e.path}</code>
        {isNew && (
          <span className="chip bg-pale text-mint ms-2 px-2.5 py-0.5 text-xs font-semibold">
            New in this plan
          </span>
        )}
      </td>
      <td className={cell}>
        <evidence.Value at={e.at} label={e.path}>
          {consumption(e.workload)}
        </evidence.Value>
        {e.workload?.description && (
          <span className="soft block">{withoutCodes(e.workload.description)}</span>
        )}
        {e.workload && Object.keys(e.workload.rest).length > 0 && (
          <Tree data={e.workload.rest} evidence={evidence} />
        )}
      </td>
      <td className={cell}>
        {own.length ? (
          <Limits ids={own} label={e.path} d={d} evidence={evidence} />
        ) : (
          <span className="soft">The ones of the plan</span>
        )}
        {e.aliases.map((a) => (
          <div key={a.name} className="mt-1">
            <span className="soft">{words(a.name.replace(/^alias_/, ""))}</span>
            <Limits
              ids={[...a.quotas, ...a.rates]}
              label={`${e.path}, ${words(a.name)}`}
              d={d}
              evidence={evidence}
            />
            {Object.keys(a.rest).length > 0 && <Tree data={a.rest} evidence={evidence} />}
          </div>
        ))}
        {Object.keys(e.rest).length > 0 && <Tree data={e.rest} evidence={evidence} />}
      </td>
    </tr>
  );
}

export function Plans({ d, evidence }: Common) {
  const [chosen, setChosen] = useState(d.plans[0]);
  const below = useRef<HTMLElement>(null);
  const unused = unusedLimits(d);
  if (!chosen) return <p className="card text-soft p-8">The Datasheet has no plans.</p>;
  const before = d.plans[d.plans.indexOf(chosen) - 1];
  const known = before && new Set(before.endpoints.map((e) => e.path));
  const choose = (p: Plan, go?: boolean) => {
    setChosen(p);
    if (go) {
      const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
      requestAnimationFrame(() =>
        below.current?.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" }),
      );
    }
  };
  return (
    <>
      <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,222px),1fr))] gap-4">
        {series(d.plans).map((r) => (
          <PlanCard
            key={r.plans[0]!.name}
            plans={r.plans}
            chosen={chosen}
            onChoose={choose}
            d={d}
            evidence={evidence}
          />
        ))}
      </div>
      <section ref={below} className="scroll-mt-22 pt-11">
        <h2>Endpoints of {words(chosen.name)}</h2>
        {chosen.endpoints.length ? (
          <>
            <p className="soft mt-1 mb-4">
              What each call uses, and the limits that are not the ones of the plan.
            </p>
            <div className="card overflow-hidden">
              <table className="block w-full text-[0.95rem] md:table">
                <thead className="hidden md:table-header-group">
                  <tr className="soft text-start">
                    {["Endpoint", "Each call uses", "Limits of its own"].map((h) => (
                      <th key={h} scope="col" className="px-5 py-3.5 text-start font-semibold">
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="block md:table-row-group">
                  {chosen.endpoints.map((e) => (
                    <Row
                      key={e.path}
                      e={e}
                      p={chosen}
                      isNew={!!known && !known.has(e.path)}
                      d={d}
                      evidence={evidence}
                    />
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          <p className="card text-soft mt-4 p-8">The Datasheet does not say which endpoints this plan has.</p>
        )}
      </section>
      {unused.length > 0 && (
        <section className="pt-11">
          <h2>Limits that no plan uses</h2>
          <div className="card mt-4 grid gap-3 p-5.5">
            {unused.map((l) => (
              <OneLimit key={l.id} l={l} label={words(l.id)} d={d} evidence={evidence} />
            ))}
          </div>
        </section>
      )}
    </>
  );
}
