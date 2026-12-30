import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { api, type DatasheetDetail, data, type Version } from "../../api/client";
import { useMe } from "../../api/session";
import { ORIGIN } from "../../components/cards";
import { Icon, Tile } from "../../components/icons";
import { Copy, ErrorNote, Loading, Notice, PrivateMark, Stats, Strip, Tabs } from "../../components/ui";
import { date, dollars, money } from "../../datasheet/format";
import { type Datasheet, read } from "../../datasheet/read";
import { NotFound } from "../not-found";
import { Conflicts } from "./conflicts";
import { useEvidence } from "./evidence";
import { OwnerActions } from "./owner";
import { Plans } from "./plans";
import { Tree } from "./tree";

type Tab = "plans" | "conflicts" | "terms" | "yaml";

function Notices({
  v,
  conflicts,
  tab,
  open,
}: {
  v: Version;
  conflicts: number;
  tab: Tab;
  open: (t: Tab) => void;
}) {
  return (
    <>
      {!v.valid && (
        <Notice tone="bad">
          <details>
            <summary className="font-medium">
              It breaks {v.errors.length} rules of ACM2YAML. Use it with care
            </summary>
            <ul className="mt-2 list-disc ps-5 text-sm [overflow-wrap:anywhere]">
              {v.errors.map((e) => (
                <li key={e}>{e}</li>
              ))}
            </ul>
          </details>
        </Notice>
      )}
      {v.incomplete && (
        <Notice>
          Some page or part of the documentation could not be read, so something can be missing.
        </Notice>
      )}
      {conflicts > 0 && tab !== "conflicts" && (
        <Notice>
          <span className="flex flex-wrap justify-between gap-x-4">
            <span className="font-medium">
              The sources disagree in {conflicts} {conflicts === 1 ? "point" : "points"}
            </span>
            <button type="button" className="font-semibold underline" onClick={() => open("conflicts")}>
              See them
            </button>
          </span>
        </Notice>
      )}
      {v.warnings.length > 0 && (
        <details className="soft mb-4">
          <summary>
            {v.warnings.length === 1 ? "1 warning" : `${v.warnings.length} warnings`} of the validation
          </summary>
          <ul className="mt-1 list-disc ps-5 [overflow-wrap:anywhere]">
            {v.warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </details>
      )}
    </>
  );
}

function Yaml({ text, href }: { text: string; href: string }) {
  return (
    <>
      <div className="mb-4 flex flex-wrap gap-3">
        <Copy text={text} />
        <a className="btn" href={href}>
          <Icon name="download" size={18} />
          Download
        </a>
      </div>
      <pre
        tabIndex={0}
        className="max-h-160 overflow-auto rounded-[20px] bg-[#0a1f19] p-5.5 font-mono text-[0.82rem] leading-relaxed text-[#d3f3e6]"
      >
        {text}
      </pre>
    </>
  );
}

const size = (x: unknown) =>
  Array.isArray(x) ? x.length : typeof x === "object" && x !== null ? Object.keys(x).length : 0;

function Body({ item, v, text }: { item: DatasheetDetail; v: Version; text: string }) {
  const [params, setParams] = useSearchParams();
  const tab = (params.get("tab") ?? "plans") as Tab;
  const open = (t: Tab) =>
    setParams(
      (p) => {
        if (t === "plans") p.delete("tab");
        else p.set("tab", t);
        return p;
      },
      { replace: true, preventScrollReset: true },
    );
  const [d, problem] = useMemo((): [Datasheet | null, string] => {
    try {
      return [read(text), ""];
    } catch (error) {
      return [null, error instanceof Error ? error.message : ""];
    }
  }, [text]);
  const evidence = useEvidence(item.id, v.number, v.evidence, v.origin === "generated");
  const href = `/api/v1/datasheets/${item.id}/versions/${v.number}/yaml`;
  if (!d)
    return (
      <>
        <Notice tone="bad">
          The text is not valid YAML, so it cannot be drawn: {problem.split("\n")[0]}
        </Notice>
        <Yaml text={text} href={href} />
      </>
    );
  const conflicts = size(d.conflicts);
  const prices = d.plans.flatMap((p) => (typeof p.price === "number" ? [p.price] : []));
  const [low, high] = [Math.min(...prices), Math.max(...prices)];
  const paths = new Set(d.plans.flatMap((p) => p.endpoints.map((e) => e.path)));
  const { associated_saas, url, currency, syntax_version, ...header } = d.rest;
  return (
    <>
      <Stats
        items={[
          [d.plans.length, d.plans.length === 1 ? "plan" : "plans"],
          [paths.size || "Not stated", "endpoints"],
          [prices.length ? (low === 0 ? "Free" : money(low, d.currency)) : "Custom", "to start"],
          [prices.length ? money(high, d.currency) : "Custom", "the highest price"],
          ...(v.costUsd !== null ? [[dollars(v.costUsd), "to extract it"] as const] : []),
        ]}
      />
      <Notices v={v} conflicts={conflicts} tab={tab} open={open} />
      <Tabs
        now={tab}
        onChange={open}
        tabs={[
          ["plans", "Plans"],
          ["conflicts", `Conflicts (${conflicts})`],
          ["terms", "Other terms"],
          ["yaml", "ACM2YAML"],
        ]}
      />
      {tab === "plans" && (
        <>
          <p className="soft mb-4">
            {v.origin === "generated" ? "Click any value to read where it comes from. " : ""}Choose a plan to
            see its endpoints.
          </p>
          <Plans d={d} evidence={evidence} />
        </>
      )}
      {tab === "conflicts" && <Conflicts data={d.conflicts} evidence={evidence} />}
      {tab === "terms" && (
        <>
          <p className="text-soft mb-5 max-w-[68ch]">
            What the language has no place for. It is shown as it was written.
          </p>
          {size(d.extensions) ? (
            <Tree top data={d.extensions} evidence={evidence} />
          ) : (
            <p className="card text-soft p-8">There is nothing else.</p>
          )}
          <h2 className="mt-10 mb-4">Header</h2>
          <div className="card px-5.5 py-4">
            <Tree
              data={{ associated_saas, url, currency, consumption_units: d.units, syntax_version, ...header }}
              evidence={evidence}
            />
          </div>
        </>
      )}
      {tab === "yaml" && <Yaml text={text} href={href} />}
      {evidence.panel}
    </>
  );
}

export function DatasheetPage() {
  const { id = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const me = useMe();
  const item = useQuery({
    queryKey: ["datasheet", id],
    queryFn: () => data(api.GET("/datasheets/{datasheetId}", { params: { path: { datasheetId: id } } })),
  });
  const number = Number(params.get("version")) || item.data?.latestVersion || 0;
  const path = { datasheetId: id, number };
  const version = useQuery({
    queryKey: ["version", id, number],
    queryFn: () => data(api.GET("/datasheets/{datasheetId}/versions/{number}", { params: { path } })),
    enabled: number > 0,
  });
  const text = useQuery({
    queryKey: ["yaml", id, number],
    queryFn: () =>
      data(
        api.GET("/datasheets/{datasheetId}/versions/{number}/yaml", { params: { path }, parseAs: "text" }),
      ),
    enabled: number > 0,
    staleTime: Number.POSITIVE_INFINITY,
  });
  if (item.error) return <NotFound error={item.error} />;
  if (!item.data) return <Loading />;
  const d = item.data;
  const v = version.data;
  const url = d.url && /^https?:\/\//i.test(d.url) ? d.url : null;
  return (
    <>
      <Strip
        title={d.name}
        tile={<Tile icon={d.icon} name={d.name} big />}
        path={
          <>
            <Link className="link" to={`/users/${d.owner}`}>
              {d.owner}
            </Link>
            {d.collections.map((c, i) => (
              <span key={c.id}>
                {i ? ", " : " / "}
                <Link className="link" to={`/collections/${c.id}`}>
                  {c.name}
                </Link>
              </span>
            ))}
          </>
        }
      >
        {v && (
          <span className="bg-pale text-mint rounded-full px-3 py-1 text-[0.82rem] font-semibold">
            {ORIGIN[v.origin]}
          </span>
        )}
        {d.visibility === "private" && <PrivateMark />}
        {d.versions.length > 1 ? (
          <select
            aria-label="Version"
            className="bg-card border-line min-h-11 rounded-xl border px-3 text-[0.95rem]"
            value={number}
            onChange={(e) =>
              setParams((p) => {
                p.set("version", e.target.value);
                return p;
              })
            }
          >
            {d.versions.map((x) => (
              <option key={x.number} value={x.number}>
                Version {x.number}, {date(x.datasheetDate ?? x.createdAt)}
              </option>
            ))}
          </select>
        ) : (
          v && <span className="soft">Version 1, {date(v.datasheetDate ?? v.createdAt)}</span>
        )}
        {url && (
          <a className="btn" href={url} target="_blank" rel="noreferrer">
            Pricing page
          </a>
        )}
        <a className="btn btn-go" href={`/api/v1/datasheets/${id}/versions/${number}/yaml`}>
          <Icon name="download" size={18} />
          Get the Datasheet
        </a>
        {me?.username === d.owner && <OwnerActions d={d} />}
      </Strip>
      <div className="wrap pt-6">
        <ErrorNote error={version.error ?? text.error} />
        {v && text.data !== undefined && <Body key={`${id}-${number}`} item={d} v={v} text={text.data} />}
        {v?.producedBy && (
          <p className="soft mt-12">
            Generated by A-MINT4API {v.producedBy.package} with {v.producedBy.model}. It is a draft until a
            person reviews it.
          </p>
        )}
      </div>
    </>
  );
}
