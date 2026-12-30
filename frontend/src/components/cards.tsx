import { Link } from "react-router";
import type { CollectionSummary, DatasheetSummary } from "../api/client";
import { count, dollars, money } from "../datasheet/format";
import { Tile } from "./icons";
import { PrivateMark } from "./ui";

export const ORIGIN = { generated: "Generated draft", uploaded: "Uploaded", reference: "Reference" } as const;

function Price({ d }: { d: DatasheetSummary }) {
  const { minPrice: min, maxPrice: max, currency } = d;
  return (
    <p className="flex flex-wrap items-baseline gap-x-2.5">
      <span className="font-serif text-[2.1rem] leading-none">
        {min === null ? "Custom" : min === 0 ? "Free" : `From ${money(min, currency)}`}
      </span>
      {max !== null && max !== min && <span className="soft">up to {money(max, currency)}</span>}
    </p>
  );
}

export function DatasheetCard({ d, level: Heading = "h3" }: { d: DatasheetSummary; level?: "h2" | "h3" }) {
  return (
    <Link to={`/datasheets/${d.id}`} className="card card-link flex flex-col gap-4 p-5.5">
      <div className="flex items-center gap-3.5">
        <Tile icon={d.icon} name={d.name} />
        <div className="min-w-0 flex-1">
          <Heading className="truncate font-sans text-lg leading-tight font-semibold tracking-normal">
            {d.name}
          </Heading>
          <span className="soft">
            {d.owner}
            {d.costUsd !== null && `, ${dollars(d.costUsd)} to extract`}
          </span>
        </div>
        {d.visibility === "private" && <PrivateMark />}
      </div>
      <Price d={d} />
      <div className="mt-auto flex flex-wrap gap-1.5">
        <span className={`chip ${d.origin === "reference" ? "bg-pale text-mint font-medium" : ""}`}>
          {ORIGIN[d.origin]}
        </span>
        <span className="chip">{count(d.planCount, "plan")}</span>
        {d.endpointCount > 0 && <span className="chip">{count(d.endpointCount, "endpoint")}</span>}
        {d.conflictCount > 0 && (
          <span className="chip bg-warnbg text-warn">{count(d.conflictCount, "conflict")}</span>
        )}
      </div>
    </Link>
  );
}

export function CollectionCard({ c }: { c: CollectionSummary }) {
  const more = c.datasheetCount - c.datasheetNames.length;
  return (
    <Link to={`/collections/${c.id}`} className="card card-link flex flex-col gap-4 p-5.5">
      <div className="flex items-center gap-3.5">
        <Tile icon={c.icon} name={c.name} />
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-lg leading-tight font-semibold">{c.name}</h3>
          <span className="soft">
            {c.owner}, {count(c.datasheetCount, "Datasheet")}
          </span>
        </div>
        {c.visibility === "private" && <PrivateMark />}
      </div>
      {c.description && <p className="text-soft line-clamp-2">{c.description}</p>}
      <div className="mt-auto flex flex-wrap gap-1.5">
        {c.datasheetNames.map((n) => (
          <span key={n} className="chip max-w-full truncate">
            {n}
          </span>
        ))}
        {more > 0 && <span className="chip">+{more}</span>}
      </div>
    </Link>
  );
}
