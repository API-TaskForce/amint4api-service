import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { api, type Collection, data, type IconName, type Visibility } from "../api/client";
import { useMe } from "../api/session";
import { DatasheetCard } from "../components/cards";
import { ICONS, Icon, Tile } from "../components/icons";
import { Confirm, ErrorNote, Field, Loading, Modal, PrivateMark, Stats, Strip } from "../components/ui";
import { NotFound } from "./not-found";

type Input = { name: string; description: string; icon: IconName; visibility: Visibility };

/** To create a collection, or to change one. */
export function CollectionForm({
  item,
  onDone,
  onClose,
}: {
  item?: Collection;
  onDone: (c: Collection) => void;
  onClose: () => void;
}) {
  const queries = useQueryClient();
  const [input, setInput] = useState<Input>({
    name: item?.name ?? "",
    description: item?.description ?? "",
    icon: item?.icon ?? "folder",
    visibility: item?.visibility ?? "private",
  });
  const save = useMutation({
    mutationFn: () =>
      data(
        item
          ? api.PATCH("/collections/{collectionId}", {
              params: { path: { collectionId: item.id } },
              body: input,
            })
          : api.POST("/collections", { body: input }),
      ),
    onSuccess: async (c) => {
      await queries.invalidateQueries();
      onDone(c);
    },
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate();
  };
  return (
    <Modal title={item ? "Edit the collection" : "New collection"} onClose={onClose}>
      <form onSubmit={submit}>
        <Field label="Name">
          {(id) => (
            <input
              id={id}
              className="field"
              required
              maxLength={200}
              value={input.name}
              onChange={(e) => setInput({ ...input, name: e.target.value })}
            />
          )}
        </Field>
        <Field label="Description">
          {(id) => (
            <textarea
              id={id}
              className="field py-3"
              rows={3}
              maxLength={2000}
              value={input.description}
              onChange={(e) => setInput({ ...input, description: e.target.value })}
            />
          )}
        </Field>
        <fieldset className="mb-4">
          <legend className="mb-1.5 font-medium">Icon</legend>
          <div className="flex flex-wrap gap-2">
            {ICONS.map((icon) => (
              <label
                key={icon}
                className="relative has-checked:ring-mint has-focus-visible:outline-mint cursor-pointer rounded-[14px] ring-offset-2 ring-offset-(--c-card) has-checked:ring-2 has-focus-visible:outline-3"
              >
                <input
                  type="radio"
                  name="icon"
                  className="sr-only"
                  checked={input.icon === icon}
                  onChange={() => setInput({ ...input, icon })}
                  aria-label={icon}
                />
                <Tile icon={icon} name={icon} />
              </label>
            ))}
          </div>
        </fieldset>
        <VisibilityChoice
          value={input.visibility}
          onChange={(visibility) => setInput({ ...input, visibility })}
          what="collection"
        />
        <ErrorNote error={save.error} />
        <div className="flex justify-end">
          <button type="submit" className="btn btn-go" disabled={save.isPending}>
            {item ? "Save the changes" : "Create the collection"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export function VisibilityChoice(props: {
  value: Visibility;
  onChange: (v: Visibility) => void;
  what: string;
}) {
  const options: [Visibility, string, string][] = [
    ["private", "Private", "Only you see it."],
    [
      "public",
      "Public",
      props.what === "collection"
        ? "Everybody sees it, with the public Datasheets in it."
        : "Everybody sees it, also without an account.",
    ],
  ];
  return (
    <fieldset className="mb-5">
      <legend className="mb-1.5 font-medium">Who can see it</legend>
      {options.map(([value, name, text]) => (
        <label key={value} className="flex min-h-11 cursor-pointer items-start gap-3 py-1.5">
          <input
            type="radio"
            name="visibility"
            className="accent-go mt-1 size-4.5"
            checked={props.value === value}
            onChange={() => props.onChange(value)}
          />
          <span>
            {name} <span className="soft block">{text}</span>
          </span>
        </label>
      ))}
    </fieldset>
  );
}

export function CollectionPage() {
  const { id = "" } = useParams();
  const me = useMe();
  const navigate = useNavigate();
  const queries = useQueryClient();
  const [open, setOpen] = useState<"edit" | "delete" | null>(null);
  const path = { params: { path: { collectionId: id } } };
  const query = useQuery({
    queryKey: ["collection", id],
    queryFn: () => data(api.GET("/collections/{collectionId}", path)),
  });
  const remove = useMutation({
    mutationFn: () => data(api.DELETE("/collections/{collectionId}", path)),
    onSuccess: async () => {
      await navigate(`/users/${me?.username}`, { replace: true });
      await queries.invalidateQueries();
    },
  });
  const takeOut = useMutation({
    mutationFn: (datasheetId: string) =>
      data(
        api.DELETE("/collections/{collectionId}/datasheets/{datasheetId}", {
          params: { path: { collectionId: id, datasheetId } },
        }),
      ),
    onSuccess: () => queries.invalidateQueries(),
  });
  if (query.error) return <NotFound error={query.error} />;
  if (!query.data) return <Loading />;
  const c = query.data;
  const mine = me?.username === c.owner;
  const sum = (f: (d: (typeof c.datasheets)[number]) => number) => c.datasheets.reduce((n, d) => n + f(d), 0);
  return (
    <>
      <Strip
        title={c.name}
        text={c.description}
        tile={<Tile icon={c.icon} name={c.name} big />}
        path={
          <>
            <Link className="link" to="/collections">
              Collections
            </Link>{" "}
            /{" "}
            <Link className="link" to={`/users/${c.owner}`}>
              {c.owner}
            </Link>
          </>
        }
      >
        {c.visibility === "private" && <PrivateMark />}
        {c.datasheets.length > 0 && (
          <a className="btn" href={`/api/v1/collections/${id}/download`}>
            <Icon name="download" size={18} />
            Download all
          </a>
        )}
        {mine && (
          <>
            <button type="button" className="btn" onClick={() => setOpen("edit")}>
              Edit
            </button>
            <button type="button" className="btn btn-bad" onClick={() => setOpen("delete")}>
              Delete
            </button>
          </>
        )}
      </Strip>
      <div className="wrap pt-6">
        <Stats
          items={[
            [c.datasheetCount, "Datasheets"],
            [sum((d) => d.planCount), "plans"],
            [sum((d) => d.endpointCount), "endpoints"],
            [c.datasheets.filter((d) => d.minPrice === 0).length, "with a free plan"],
          ]}
        />
        <ErrorNote error={takeOut.error} />
        {c.datasheets.length ? (
          <ul className="grid-cards">
            {c.datasheets.map((d) => (
              <li key={d.id} className="grid min-w-0 content-start gap-1.5">
                <DatasheetCard d={d} level="h2" />
                {mine && (
                  <button
                    type="button"
                    className="soft min-h-8 justify-self-start underline"
                    disabled={takeOut.isPending}
                    onClick={() => takeOut.mutate(d.id)}
                    aria-label={`Take ${d.name} out`}
                  >
                    Take it out
                  </button>
                )}
              </li>
            ))}
          </ul>
        ) : (
          <p className="card text-soft p-8">
            {mine
              ? "It is empty. Open one of your Datasheets and choose “Collections” to add it."
              : "There are no public Datasheets in it."}
          </p>
        )}
      </div>
      {open === "edit" && (
        <CollectionForm item={c} onClose={() => setOpen(null)} onDone={() => setOpen(null)} />
      )}
      {open === "delete" && (
        <Confirm
          bad
          title="Delete the collection"
          text="Its Datasheets are not deleted. This cannot be undone."
          action="Delete the collection"
          busy={remove.isPending}
          error={remove.error}
          onNo={() => setOpen(null)}
          onYes={() => remove.mutate()}
        />
      )}
    </>
  );
}
