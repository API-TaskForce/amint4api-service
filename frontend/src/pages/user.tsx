import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { api, data, visitorApi } from "../api/client";
import { useMe } from "../api/session";
import { CollectionCard, DatasheetCard } from "../components/cards";
import { Icon, Tile } from "../components/icons";
import { List, totalOf, useList } from "../components/list";
import { Loading, Notice, Stats, Strip } from "../components/ui";
import { date } from "../datasheet/format";
import { CollectionForm } from "./collection";
import { NotFound } from "./not-found";
import { Upload } from "./upload";

export function UserPage() {
  const { username = "" } = useParams();
  const me = useMe();
  const navigate = useNavigate();
  const [visitor, setVisitor] = useState(false);
  const [open, setOpen] = useState<"upload" | "collection" | null>(null);
  const [q, setQ] = useState("");
  const own = me?.username.toLowerCase() === username.toLowerCase();
  const mine = own && !visitor;
  // As a visitor nothing is guessed: it is asked to the API without the session.
  const from = visitor ? visitorApi : api;
  const profile = useQuery({
    queryKey: ["profile", username],
    queryFn: () => data(api.GET("/users/{username}", { params: { path: { username } } })),
  });
  const query = { owner: username, q: q || undefined, order: "name" as const };
  const datasheets = useList(["datasheets-of", username, visitor, q], (page) =>
    data(from.GET("/datasheets", { params: { query: { ...query, ...page } } })),
  );
  const collections = useList(["collections-of-user", username, visitor, q], (page) =>
    data(from.GET("/collections", { params: { query: { ...query, ...page } } })),
  );
  if (profile.error) return <NotFound error={profile.error} />;
  if (!profile.data) return <Loading />;
  const p = profile.data;
  return (
    <>
      <Strip
        title={p.username}
        tile={<Tile name={p.username} big />}
        text={`Here since ${date(p.createdAt)}`}
      >
        {own && (
          <button type="button" className="btn" aria-pressed={visitor} onClick={() => setVisitor(!visitor)}>
            <Icon name="eye" size={18} />
            {visitor ? "Back to your view" : "View as visitor"}
          </button>
        )}
        {mine && (
          <>
            <button type="button" className="btn" onClick={() => setOpen("upload")}>
              <Icon name="upload" size={18} />
              Upload
            </button>
            <Link className="btn btn-go" to="/extract">
              Extract an API
            </Link>
            <Link className="btn" to="/settings">
              Settings
            </Link>
            {me?.role === "admin" && (
              <Link className="btn" to="/admin">
                Administration
              </Link>
            )}
          </>
        )}
      </Strip>
      <div className="wrap pt-6">
        {visitor && <Notice icon="eye">This is exactly what a visitor sees.</Notice>}
        {!q && (
          <Stats
            items={[
              [mine ? (totalOf(datasheets) ?? "…") : p.publicDatasheets, "Datasheets"],
              [mine ? (totalOf(collections) ?? "…") : p.publicCollections, "collections"],
              ...(mine ? ([[p.publicDatasheets, "public Datasheets"]] as const) : []),
            ]}
          />
        )}
        <input
          type="search"
          className="field mb-8 max-w-100"
          placeholder="Search in this profile"
          aria-label="Search in this profile"
          value={q}
          maxLength={200}
          onChange={(e) => setQ(e.target.value)}
        />
        <h2 className="mb-4">Datasheets</h2>
        <List
          list={datasheets}
          card={(d) => <DatasheetCard d={d} />}
          empty={
            q
              ? "No Datasheet matches."
              : mine
                ? "You have no Datasheets yet. Extract an API or upload a file."
                : "There are no public Datasheets."
          }
        />
        <div className="mt-12 mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2>Collections</h2>
          {mine && (
            <button type="button" className="btn" onClick={() => setOpen("collection")}>
              <Icon name="plus" size={18} />
              New collection
            </button>
          )}
        </div>
        <List
          wide
          list={collections}
          card={(c) => <CollectionCard c={c} />}
          empty={
            q
              ? "No collection matches."
              : mine
                ? "You have no collections yet."
                : "There are no public collections."
          }
        />
      </div>
      {open === "upload" && <Upload onClose={() => setOpen(null)} />}
      {open === "collection" && (
        <CollectionForm onClose={() => setOpen(null)} onDone={(c) => navigate(`/collections/${c.id}`)} />
      )}
    </>
  );
}
