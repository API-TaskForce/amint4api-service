import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { type FormEvent, useEffect, useState } from "react";
import { Link, useLocation } from "react-router";
import { api, data, type Extraction, type Me } from "../api/client";
import { Icon } from "../components/icons";
import { ErrorNote, Field, Notice, Strip } from "../components/ui";
import { count, date, dollars } from "../datasheet/format";
import { draft, type Draft as Input, keep } from "../draft";

type PayWith = Me["canExtractWith"][number];

const STAGES = [
  ["discovery", "Find the pages of the documentation"],
  ["snapshot", "Read the pages"],
  ["routing", "Choose the ones with plans or limits"],
  ["extraction", "Extract the facts"],
  ["merge", "Join them and look for conflicts"],
  ["generation", "Write and check the Datasheet"],
] as const;

const HELP: Record<string, string> = {
  no_sources: "No page with plans or limits was found. Try the address of its pricing page.",
  provider_error: "Anthropic failed, or the key has no credit. Try again later.",
  invalid_credential: "Anthropic refused the key. Check it in your settings.",
  limit_reached: "It reached its spending limit before finishing. The administrator can raise it.",
  timeout: "It took too long and was stopped.",
  internal: "The service failed. Try again, and tell the administrator if it happens twice.",
};

const isActive = (e: Extraction) => e.state === "waiting" || e.state === "running";

function Payment({
  me,
  limit,
  pay,
  setPay,
}: {
  me: Me;
  limit: number | undefined;
  pay: PayWith;
  setPay: (p: PayWith) => void;
}) {
  const text = {
    own_key: "With your Anthropic key",
    service: `With the key of the service (${dollars(me.budget?.availableUsd ?? 0)} left)`,
  };
  return (
    <fieldset className="mb-5">
      <legend className="mb-1 font-medium">Who pays</legend>
      {me.canExtractWith.length > 1 ? (
        me.canExtractWith.map((p) => (
          <label key={p} className="flex min-h-10 cursor-pointer items-center gap-3">
            <input
              type="radio"
              name="pay"
              className="accent-go size-4.5"
              checked={pay === p}
              onChange={() => setPay(p)}
            />
            {text[p]}
          </label>
        ))
      ) : (
        <p>{text[pay]}</p>
      )}
      <p className="soft mt-1">
        Most APIs cost from $0.25 to $0.90, and the largest ones more than $2.
        {limit !== undefined && ` It stops at about ${dollars(limit)}.`}
      </p>
    </fieldset>
  );
}

function Form({ me, limit }: { me: Me; limit: number | undefined }) {
  const asked = useLocation().state as Partial<Input> | null;
  const queries = useQueryClient();
  const [input, setInput] = useState<Input>(() =>
    asked?.name ? { domains: "", url: "", name: "", ...asked } : draft(),
  );
  const [pay, setPay] = useState<PayWith>(me.canExtractWith[0]!);
  const change = (part: Partial<Input>) => {
    const next = { ...input, ...part };
    setInput(next);
    keep(next);
  };
  const start = useMutation({
    mutationFn: () => {
      const domains = input.domains.split(/[\s,]+/).filter(Boolean);
      return data(
        api.POST("/extractions", {
          body: {
            name: input.name,
            url: input.url,
            payWith: pay,
            ...(domains.length && { domains }),
            ...(input.datasheetId && { datasheetId: input.datasheetId }),
          },
        }),
      );
    },
    onSuccess: async () => {
      keep(null);
      setInput({ name: "", url: "", domains: "" });
      await queries.invalidateQueries({ queryKey: ["extractions"] });
      await queries.invalidateQueries({ queryKey: ["me"] });
    },
  });
  return (
    <form
      className="card self-start p-6 sm:p-7"
      onSubmit={(e: FormEvent) => {
        e.preventDefault();
        start.mutate();
      }}
    >
      {input.datasheetId && (
        <Notice icon="plus">
          The result will be a new version of {input.name}.{" "}
          <button type="button" className="underline" onClick={() => change({ datasheetId: undefined })}>
            Make it a separate one
          </button>
        </Notice>
      )}
      <Field label="Name of the API">
        {(id) => (
          <input
            id={id}
            className="field"
            required
            maxLength={200}
            placeholder="Geocodify"
            value={input.name}
            onChange={(e) => change({ name: e.target.value })}
          />
        )}
      </Field>
      <Field label="Pricing page or documentation">
        {(id) => (
          <input
            id={id}
            type="url"
            className="field"
            required
            maxLength={2000}
            placeholder="https://geocodify.com/pricing"
            value={input.url}
            onChange={(e) => change({ url: e.target.value })}
          />
        )}
      </Field>
      <details className="mb-5" open={!!input.domains || undefined}>
        <summary className="soft mb-2">More options</summary>
        <Field
          label="Official domains"
          help="If the documentation is in another domain, write all of them, such as example.com, example.dev."
        >
          {(id) => (
            <input
              id={id}
              className="field"
              value={input.domains}
              onChange={(e) => change({ domains: e.target.value })}
            />
          )}
        </Field>
      </details>
      <Payment me={me} limit={limit} pay={pay} setPay={setPay} />
      <ErrorNote error={start.error} />
      <button type="submit" className="btn btn-go" disabled={start.isPending}>
        Start the extraction
      </button>
    </form>
  );
}

type Activity = NonNullable<Extraction["activity"]>;

/** What it is doing, in words. The numbers and the pages are the ones that the pipeline says. */
function sentence({ action, url, done, total, facts }: Activity): string {
  const page = url ? url.replace(/^https?:\/\/(www\.)?/i, "").replace(/\/$/, "") : "a page";
  const draft = (n: number) => `draft ${Math.min(n, total ?? n)}${total ? ` of ${total}` : ""}`;
  return {
    search_plans: "Searching the web for its plans and prices",
    search_limits: "Searching the web for its rate limits",
    search_endpoints: "Searching the web for its endpoints",
    explore_site: "Looking through the pages of its site",
    read_page: `Reading ${page}`,
    open_page: `Opening ${page} in a browser`,
    choose_page: `Checking if there are plans or limits in ${page}`,
    find_prices: `Extracting prices from ${page}`,
    find_quotas: `Extracting quotas from ${page}`,
    find_rates: `Extracting rate limits from ${page}`,
    find_endpoints: `Extracting endpoints from ${page}`,
    join_facts: `Comparing ${facts ?? "the"} facts and looking for conflicts`,
    write_datasheet: `Writing ${draft(done + 1)} of the Datasheet`,
    correct_datasheet: `Correcting ${draft(done)} of the Datasheet`,
  }[action];
}

/** How much of the stage is done, if it is known. */
const part = (a: Extraction["activity"]) => (a?.total ? Math.min(a.done / a.total, 1) : null);

function Clock({ since }: { since: string }) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const seconds = Math.max(0, Math.floor((now - Date.parse(since)) / 1000));
  return (
    <span className="tabular-nums">
      {seconds >= 60 && `${Math.floor(seconds / 60)} min `}
      {seconds % 60} s
    </span>
  );
}

function Doing({ a }: { a: Activity }) {
  const text = sentence(a);
  const done = part(a);
  const more = [
    done !== null && !a.action.endsWith("datasheet") && `${Math.round(done * 100)}% of this step`,
    a.facts && a.action !== "join_facts" && `${count(a.facts, "fact")} found so far`,
    a.action === "write_datasheet" && "Each draft can take two minutes",
  ].filter(Boolean);
  return (
    <div className="mt-1 font-normal">
      <div className="relative h-6 overflow-hidden">
        <AnimatePresence initial={false}>
          <motion.p
            key={text}
            title={text}
            className="working absolute inset-x-0 truncate"
            initial={{ y: 18, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: -18, opacity: 0 }}
            transition={{ duration: 0.3 }}
          >
            {text}…
          </motion.p>
        </AnimatePresence>
      </div>
      {more.length > 0 && <p className="soft">{more.join(", ")}</p>}
    </div>
  );
}

function Steps({ e }: { e: Extraction }) {
  const now = STAGES.findIndex(([s]) => s === e.stage);
  return (
    <>
      <div className="bg-pale mt-4 mb-5 h-2 overflow-hidden rounded-full" aria-hidden="true">
        <div
          className="h-full rounded-full bg-linear-to-r from-[#0b8f6c] to-[#7ff0c5] transition-[width] duration-1000"
          style={{ width: `${((Math.max(now, 0) + (part(e.activity) ?? 0.5)) / STAGES.length) * 100}%` }}
        />
      </div>
      <ol className="mb-5 grid gap-2.5">
        {STAGES.map(([stage, text], i) => (
          <li
            key={stage}
            aria-current={i === now ? "step" : undefined}
            className={`grid grid-cols-[1.25rem_minmax(0,1fr)] gap-x-3 ${i === now ? "font-semibold" : "text-soft"}`}
          >
            {i < now ? (
              <span className="bg-mint text-page mt-0.5 grid size-5 place-items-center rounded-full">
                <Icon name="check" size={13} />
              </span>
            ) : (
              <span
                className={`mt-0.5 size-5 rounded-full border-2 ${i === now ? "border-mint animate-spin border-t-transparent" : "border-line"}`}
              />
            )}
            <div className="min-w-0">
              {text}
              {i === now && e.activity && <Doing a={e.activity} />}
            </div>
          </li>
        ))}
      </ol>
    </>
  );
}

function Item({ e }: { e: Extraction }) {
  const queries = useQueryClient();
  const cancel = useMutation({
    mutationFn: () =>
      data(api.POST("/extractions/{extractionId}/cancel", { params: { path: { extractionId: e.id } } })),
    onSuccess: () => queries.invalidateQueries({ queryKey: ["extractions"] }),
  });
  const state = {
    waiting: `Waiting${e.position ? `, number ${e.position} in the queue` : ""}`,
    running: "Running",
    completed: `Completed on ${date(e.finishedAt ?? e.createdAt)}`,
    failed: "Failed",
    cancelled: "Cancelled",
    interrupted: "Interrupted because the service stopped",
  }[e.state];
  return (
    <li className="card p-5.5">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="min-w-0">
          <h3 className="text-lg font-semibold [overflow-wrap:anywhere]">{e.name}</h3>
          <p className="soft" aria-live={isActive(e) ? "polite" : undefined}>
            {state}
            {e.state === "running" && e.startedAt && (
              <span aria-hidden="true">
                {" "}
                for <Clock since={e.startedAt} />
              </span>
            )}
          </p>
        </div>
        {e.state !== "waiting" && (
          <p className="ms-auto text-end">
            <span className="font-serif text-[2.1rem] leading-none">{dollars(e.costUsd)}</span>
            <span className="soft block">
              {isActive(e)
                ? `of about ${dollars(e.limitUsd)}`
                : e.paidBy === "service"
                  ? "paid by the service"
                  : "with your key"}
            </span>
          </p>
        )}
        {e.datasheetId && e.version && (
          <Link className="btn btn-go" to={`/datasheets/${e.datasheetId}?version=${e.version}`}>
            Open the draft
          </Link>
        )}
      </div>
      {e.state === "running" && <Steps e={e} />}
      {isActive(e) && (
        <button
          type="button"
          className="btn mt-3"
          disabled={cancel.isPending || cancel.isSuccess}
          onClick={() => cancel.mutate()}
        >
          {cancel.isSuccess ? "Cancelling…" : "Cancel"}
        </button>
      )}
      <ErrorNote error={cancel.error} />
      {e.error && <p className="mt-3">{HELP[e.error.code]}</p>}
      {e.failures.length > 0 && (
        <details className="soft mt-3">
          <summary>
            {e.failures.length === 1 ? "1 thing" : `${e.failures.length} things`} could not be read
          </summary>
          <ul className="mt-1 list-disc ps-5 [overflow-wrap:anywhere]">
            {e.failures.map((f, i) => (
              <li key={i}>
                {f.url ?? f.stage}: {f.reason}
              </li>
            ))}
          </ul>
        </details>
      )}
    </li>
  );
}

export function Extract({ me }: { me: Me }) {
  const queries = useQueryClient();
  const list = useQuery({
    queryKey: ["extractions"],
    queryFn: () => data(api.GET("/extractions", { params: { query: { limit: 30 } } })),
    refetchInterval: (q) => (q.state.data?.items.some(isActive) ? 1500 : false),
  });
  const active = list.data?.items.filter(isActive).length;
  // When one ends there are a new Datasheet and less money.
  // biome-ignore lint/correctness/useExhaustiveDependencies: only when the number changes
  useEffect(() => {
    if (active === undefined) return;
    for (const key of ["me", "datasheets", "datasheets-of", "datasheet"])
      void queries.invalidateQueries({ queryKey: [key] });
  }, [active]);
  const info = useQuery({ queryKey: ["info"], queryFn: () => data(api.GET("/info")) }).data;
  return (
    <>
      <Strip
        title="Extract an API"
        text="Give its name and its pricing page. The result is a draft, private until you publish it."
      />
      <div className="wrap grid gap-6 pt-6 lg:grid-cols-[5fr_6fr]">
        {me.canExtractWith.length ? (
          <Form me={me} limit={info?.extractionLimitUsd} />
        ) : (
          <div className="card self-start p-7">
            <h2 className="mb-3">First, a key</h2>
            <p className="mb-5">
              An extraction uses Claude Haiku 5.5, and it is paid with your Anthropic key. It is stored
              encrypted, and you can delete it at any moment.
            </p>
            <Link className="btn btn-go" to="/settings#keys">
              Add your key
            </Link>
          </div>
        )}
        <section aria-label="Your extractions">
          <ErrorNote error={list.error} />
          {list.data?.items.length ? (
            <ul className="grid gap-4">
              {list.data.items.map((e) => (
                <Item key={e.id} e={e} />
              ))}
            </ul>
          ) : (
            list.data && (
              <p className="card text-soft p-7">
                Your extractions will be here. One takes from 4 to 20 minutes, and you can close the page
                meanwhile.
              </p>
            )
          )}
        </section>
      </div>
    </>
  );
}
