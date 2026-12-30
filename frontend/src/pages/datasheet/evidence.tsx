import { useQuery } from "@tanstack/react-query";
import { type ComponentType, type ReactNode, useCallback, useMemo, useState } from "react";
import { api, data, type Fact } from "../../api/client";
import { Icon } from "../../components/icons";
import { ErrorNote, Side } from "../../components/ui";

type Opened = { label: string; text: ReactNode; codes: string[] };
type ValueProps = { label: string; children: ReactNode; at?: string; codes?: string[] };

export type Evidence = {
  /** A value of the Datasheet. If its facts are known, it opens them. */
  Value: ComponentType<ValueProps>;
  panel: ReactNode;
};

const safe = (url: string) => (/^https?:\/\//i.test(url) ? url : undefined);

/** Several extractors read the same sentence. A quote that is inside another one of the same page is left out. */
export function quotes(facts: Fact[]): Fact["evidence"] {
  const all = facts.flatMap((f) => f.evidence);
  const plain = (x: string) =>
    x
      .replace(/[\s|*]+/g, " ")
      .trim()
      .toLowerCase();
  return all.filter((e, i) => {
    const text = plain(e.quote);
    return !all.some((o, j) => {
      const other = plain(o.quote);
      return j !== i && o.url === e.url && other.includes(text) && (other !== text || j < i);
    });
  });
}

function Facts({ codes, facts }: { codes: string[]; facts: Map<string, Fact> }) {
  const found = codes.flatMap((c) => facts.get(c) ?? []);
  if (!found.length) return <p className="mt-5">The facts of this value were not stored.</p>;
  return (
    <div className="mt-6">
      {quotes(found).map((e, i) => (
        <figure key={i} className="mb-6">
          <blockquote className="font-serif text-[1.45rem] leading-snug">
            <mark className="bg-mark text-ink rounded-md [box-decoration-break:clone] px-1.5 py-0.5 [overflow-wrap:anywhere]">
              {e.quote}
            </mark>
          </blockquote>
          <figcaption className="soft mt-2 [overflow-wrap:anywhere]">
            <a className="link" href={safe(e.url)} target="_blank" rel="noreferrer">
              {e.url.replace(/^https?:\/\/(www\.)?/, "")}
            </a>
          </figcaption>
        </figure>
      ))}
      {found.some((f) => f.conflict) && (
        <p className="text-warn text-sm">The sources do not agree about this value. See the conflicts.</p>
      )}
    </div>
  );
}

export function useEvidence(
  id: string,
  number: number,
  places: Record<string, string[]>,
  generated: boolean,
): Evidence {
  const [opened, setOpened] = useState<Opened | null>(null);
  const [asked, setAsked] = useState(false);
  const query = useQuery({
    queryKey: ["facts", id, number],
    queryFn: () =>
      data(
        api.GET("/datasheets/{datasheetId}/versions/{number}/facts", {
          params: { path: { datasheetId: id, number } },
        }),
      ),
    enabled: asked,
    staleTime: Number.POSITIVE_INFINITY, // a version never changes
  });
  const facts = useMemo(() => new Map(query.data?.map((f) => [f.code, f])), [query.data]);
  const close = useCallback(() => setOpened(null), []);
  const Value = useCallback(
    ({ label, children, at, codes = at ? places[at] : undefined }: ValueProps) =>
      codes?.length && generated ? (
        <button
          type="button"
          className="value"
          aria-haspopup="dialog"
          onClick={(e) => {
            e.stopPropagation();
            setAsked(true);
            setOpened({ label, text: children, codes });
          }}
        >
          {children}
        </button>
      ) : (
        <span title={generated ? "The Datasheet does not say where this value comes from" : undefined}>
          {children}
        </span>
      ),
    [places, generated],
  );
  const panel = (
    <Side open={!!opened} label={opened?.label ?? ""} onClose={close}>
      <div className="flex items-center justify-between gap-3">
        <span className="soft">{opened?.label}</span>
        {/* biome-ignore lint/a11y/noAutofocus: the panel has just been opened by the person */}
        <button type="button" className="btn px-2.5" onClick={close} aria-label="Close" autoFocus>
          <Icon name="close" />
        </button>
      </div>
      <p className="font-serif text-3xl leading-tight">{opened?.text}</p>
      <ErrorNote error={query.error} />
      {query.data
        ? opened && <Facts codes={opened.codes} facts={facts} />
        : !query.error && <p className="soft mt-5">Looking for the sources…</p>}
    </Side>
  );
  return { Value, panel };
}
