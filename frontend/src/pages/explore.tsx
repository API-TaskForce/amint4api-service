import { type ReactNode, useDeferredValue, useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { api, type DatasheetSummary, data } from "../api/client";
import aurora from "../assets/aurora.svg";
import { CollectionCard, DatasheetCard } from "../components/cards";
import { Icon } from "../components/icons";
import { List, totalOf, useList } from "../components/list";
import { Strip } from "../components/ui";
import { count } from "../datasheet/format";
import { fromAddress, keep } from "../draft";

type Origin = DatasheetSummary["origin"];
const ORIGINS: [Origin | "", string][] = [
  ["", "All"],
  ["reference", "References"],
  ["generated", "Generated drafts"],
  ["uploaded", "Uploaded"],
];

/** The search is in the address, so that it can be shared. */
function useSearch() {
  const [params, setParams] = useSearchParams();
  const set = (name: string, value: string) =>
    setParams(
      (p) => {
        if (value) p.set(name, value);
        else p.delete(name);
        return p;
      },
      { replace: true, preventScrollReset: true },
    );
  return [params, set] as const;
}

function SearchBox(props: { value: string; label: string; onChange: (value: string) => void }) {
  return (
    <div className="bg-white focus-within:ring-[#7ff0c5] flex max-w-140 items-center gap-3 rounded-2xl px-5 text-[#11211c] shadow-xl focus-within:ring-4">
      <Icon name="search" />
      <input
        type="search"
        value={props.value}
        onChange={(e) => props.onChange(e.target.value)}
        maxLength={200}
        placeholder={props.label}
        aria-label={props.label}
        className="h-15 w-full bg-transparent outline-none placeholder:text-[#566761]"
      />
    </div>
  );
}

/** The two things that a visitor can do. Extracting costs money, so here it only prepares the form. */
function Start({ q, onSearch }: { q: string; onSearch: (value: string) => void }) {
  const [extract, setExtract] = useState(false);
  const [address, setAddress] = useState("");
  const [wrong, setWrong] = useState(false);
  const go = useNavigate();
  const tab = (on: boolean) =>
    `inline-flex min-h-11 items-center gap-2 rounded-full px-4.5 text-[0.95rem] font-medium transition-colors ${
      on ? "bg-white text-[#11211c]" : "bg-[#061a18]/55 text-white hover:bg-[#061a18]/80"
    }`;
  return (
    <>
      <div className="mb-3 flex flex-wrap gap-2">
        <button
          type="button"
          aria-pressed={!extract}
          className={tab(!extract)}
          onClick={() => setExtract(false)}
        >
          <Icon name="search" size={18} /> Find a Datasheet
        </button>
        <button
          type="button"
          aria-pressed={extract}
          className={tab(extract)}
          onClick={() => setExtract(true)}
        >
          <Icon name="ai" size={18} /> Extract a new one
        </button>
      </div>
      {extract ? (
        <form
          noValidate
          onSubmit={(e) => {
            e.preventDefault();
            const input = fromAddress(address);
            setWrong(!input);
            if (!input) return;
            keep(input);
            go("/extract");
          }}
        >
          <div className="flex max-w-160 items-center gap-2 rounded-2xl bg-white p-2 ps-5 text-[#11211c] shadow-xl focus-within:ring-4 focus-within:ring-[#7ff0c5]">
            <input
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              inputMode="url"
              maxLength={2000}
              // biome-ignore lint/a11y/noAutofocus: the person has just asked for it
              autoFocus
              placeholder="geocodify.com/pricing"
              aria-label="Pricing page of the API"
              aria-invalid={wrong}
              aria-describedby="start-help"
              className="h-11 w-full min-w-0 bg-transparent outline-none placeholder:text-[#566761]"
            />
            <button type="submit" className="btn border-[#0b6b52] bg-[#0b6b52] text-white">
              Continue
            </button>
          </div>
          <p
            id="start-help"
            role={wrong ? "alert" : undefined}
            className="mt-3 w-fit rounded-2xl bg-[#061a18]/75 px-4 py-2 text-[0.95rem] text-white"
          >
            {wrong
              ? "That is not a web address. Paste the one of the pricing page."
              : "Paste its pricing page. You see the cost before it starts."}
          </p>
        </form>
      ) : (
        <SearchBox label="Search an API or a user" value={q} onChange={onSearch} />
      )}
    </>
  );
}

function OrderBox({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <select
      aria-label="Order"
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="bg-card border-line min-h-11 rounded-full border px-4 text-[0.95rem] font-medium"
    >
      <option value="">Newest first</option>
      <option value="name">By name</option>
    </select>
  );
}

function Hero({ children }: { children: ReactNode }) {
  return (
    <section className="wrap relative flex min-h-150 items-center overflow-hidden bg-[#061a18] text-white sm:min-h-160">
      <img src={aurora} alt="" className="absolute inset-0 size-full object-cover object-bottom" />
      <div className="relative w-full pt-34 pb-28 sm:pb-36">
        <h1 className="text-[clamp(3.2rem,8.4vw,6.5rem)] leading-[0.96]">
          What every API
          <br />
          <em className="text-[#b9ffe2]">really</em> costs.
        </h1>
        <p className="mt-5 mb-7 max-w-[46ch] text-[1.15rem] text-[#e2f5ee]">
          Plans, quotas and rate limits of APIs. Every generated value comes with the sentence it was taken
          from.
        </p>
        {children}
      </div>
    </section>
  );
}

export function Explore() {
  const [params, set] = useSearch();
  const q = params.get("q") ?? "";
  const origin = (params.get("origin") ?? "") as Origin | "";
  const order = params.get("order") === "name" ? "name" : "updated";
  const search = useDeferredValue(q);
  useEffect(() => {
    document.title = "A-MINT4API";
  }, []);
  const list = useList(["datasheets", search, origin, order], (page) =>
    data(
      api.GET("/datasheets", {
        params: { query: { q: search || undefined, origin: origin || undefined, order, ...page } },
      }),
    ),
  );
  const collections = useList(["collections", "", "updated"], (page) =>
    data(api.GET("/collections", { params: { query: page } })),
  );
  const first = collections.data?.pages[0]?.items.slice(0, 4) ?? [];
  const total = totalOf(list);
  return (
    <>
      <Hero>
        <Start q={q} onSearch={(v) => set("q", v)} />
      </Hero>
      <div className="wrap pt-9">
        {!q && !origin && first.length > 0 && (
          <section className="mb-12">
            <div className="mb-4 flex items-baseline justify-between gap-4">
              <h2>Collections</h2>
              <Link className="link" to="/collections">
                See all
              </Link>
            </div>
            <div className="grid-wide">
              {first.map((c) => (
                <CollectionCard key={c.id} c={c} />
              ))}
            </div>
          </section>
        )}
        <h2 className="mb-4">Datasheets</h2>
        <div className="flex flex-wrap justify-between gap-3">
          <div className="flex flex-wrap gap-2">
            {ORIGINS.map(([value, name]) => (
              <button
                key={name}
                type="button"
                aria-pressed={value === origin}
                onClick={() => set("origin", value)}
                className={`min-h-11 rounded-full border px-4 text-[0.95rem] font-medium ${value === origin ? "bg-ink text-page border-ink" : "bg-card border-line"}`}
              >
                {name}
              </button>
            ))}
          </div>
          <OrderBox value={params.get("order") ?? ""} onChange={(v) => set("order", v)} />
        </div>
        <p className="soft my-4" aria-live="polite">
          {total !== undefined && count(total, "Datasheet")}
        </p>
        <List
          list={list}
          card={(d) => <DatasheetCard d={d} />}
          empty={
            q || origin ? (
              "No Datasheet matches. Try a shorter word or another filter."
            ) : (
              <>
                There are no public Datasheets yet.{" "}
                <Link className="link" to="/extract">
                  Extract the first one
                </Link>
                .
              </>
            )
          }
        />
      </div>
    </>
  );
}

export function Collections() {
  const [params, set] = useSearch();
  const q = params.get("q") ?? "";
  const order = params.get("order") === "name" ? "name" : "updated";
  const search = useDeferredValue(q);
  const list = useList(["collections", search, order], (page) =>
    data(api.GET("/collections", { params: { query: { q: search || undefined, order, ...page } } })),
  );
  return (
    <>
      <Strip title="Collections" text="Datasheets that somebody put together. One can be in several." />
      <div className="wrap pt-6">
        <div className="mb-6 flex flex-wrap justify-between gap-3">
          <input
            type="search"
            className="field max-w-100"
            placeholder="Search a collection or a user"
            aria-label="Search a collection or a user"
            value={q}
            maxLength={200}
            onChange={(e) => set("q", e.target.value)}
          />
          <OrderBox value={params.get("order") ?? ""} onChange={(v) => set("order", v)} />
        </div>
        <List
          wide
          list={list}
          card={(c) => <CollectionCard c={c} />}
          empty={q ? "No collection matches. Try a shorter word." : "There are no public collections yet."}
        />
      </div>
    </>
  );
}
