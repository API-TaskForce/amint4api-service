import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { useNavigate } from "react-router";
import { api, type DatasheetDetail, data } from "../../api/client";
import { Tile } from "../../components/icons";
import { Confirm, ErrorNote, Field, Modal } from "../../components/ui";
import { CollectionForm } from "../collection";
import { FileText } from "../upload";

type Open = "visibility" | "collections" | "rename" | "version" | "delete" | null;

function InCollections({ d, onClose }: { d: DatasheetDetail; onClose: () => void }) {
  const queries = useQueryClient();
  const [creating, setCreating] = useState(false);
  const mine = useQuery({
    queryKey: ["collections-of", d.owner],
    queryFn: () =>
      data(api.GET("/collections", { params: { query: { owner: d.owner, order: "name", limit: 100 } } })),
  });
  const change = useMutation({
    mutationFn: ({ id, put }: { id: string; put: boolean }) => {
      const params = { path: { collectionId: id, datasheetId: d.id } };
      const url = "/collections/{collectionId}/datasheets/{datasheetId}";
      return data(put ? api.PUT(url, { params }) : api.DELETE(url, { params }));
    },
    onSuccess: () => queries.invalidateQueries(),
  });
  if (creating)
    return (
      <CollectionForm
        onClose={() => setCreating(false)}
        onDone={(c) => change.mutate({ id: c.id, put: true }, { onSuccess: () => setCreating(false) })}
      />
    );
  const inside = new Set(d.collections.map((c) => c.id));
  return (
    <Modal title="Collections" onClose={onClose}>
      <p className="text-soft mb-3">It can be in several. It is always the same Datasheet, and not a copy.</p>
      <ErrorNote error={mine.error ?? change.error} />
      <ul className="mb-4 max-h-80 overflow-auto">
        {mine.data?.items.map((c) => (
          <li key={c.id}>
            <label className="border-line flex min-h-14 cursor-pointer items-center gap-3 border-t py-2">
              <input
                type="checkbox"
                className="accent-go size-5"
                disabled={change.isPending}
                checked={inside.has(c.id)}
                onChange={(e) => change.mutate({ id: c.id, put: e.target.checked })}
              />
              <Tile icon={c.icon} name={c.name} />
              <span className="min-w-0 truncate">
                {c.name}
                {c.visibility === "private" && <span className="soft block">Private</span>}
              </span>
            </label>
          </li>
        ))}
        {mine.data?.items.length === 0 && <li className="text-soft">You have no collections yet.</li>}
      </ul>
      <div className="flex flex-wrap justify-between gap-3">
        <button type="button" className="btn" onClick={() => setCreating(true)}>
          New collection
        </button>
        <button type="button" className="btn btn-go" onClick={onClose}>
          Done
        </button>
      </div>
    </Modal>
  );
}

export function OwnerActions({ d }: { d: DatasheetDetail }) {
  const [open, setOpen] = useState<Open>(null);
  const [name, setName] = useState(d.name);
  const [text, setText] = useState("");
  const navigate = useNavigate();
  const queries = useQueryClient();
  const params = { path: { datasheetId: d.id } };
  const done = async () => {
    await queries.invalidateQueries();
    setOpen(null);
  };
  const change = useMutation({
    mutationFn: (body: { name?: string; visibility?: "public" | "private" }) =>
      data(api.PATCH("/datasheets/{datasheetId}", { params, body })),
    onSuccess: done,
  });
  const upload = useMutation({
    mutationFn: () => data(api.POST("/datasheets/{datasheetId}/versions", { params, body: { yaml: text } })),
    onSuccess: async (v) => {
      await done();
      setText("");
      await navigate(`/datasheets/${d.id}?version=${v.number}`);
    },
  });
  const remove = useMutation({
    mutationFn: () => data(api.DELETE("/datasheets/{datasheetId}", { params })),
    onSuccess: async () => {
      await navigate(`/users/${d.owner}`, { replace: true });
      await queries.invalidateQueries();
    },
  });
  const show = (o: Open) => () => {
    change.reset();
    upload.reset();
    setOpen(o);
  };
  const publish = d.visibility === "private";
  const close = () => setOpen(null);
  return (
    <div className="flex basis-full flex-wrap gap-3">
      <button type="button" className="btn" onClick={show("visibility")}>
        {publish ? "Publish" : "Make private"}
      </button>
      <button type="button" className="btn" onClick={show("collections")}>
        Collections
      </button>
      <button type="button" className="btn" onClick={show("rename")}>
        Rename
      </button>
      <button type="button" className="btn" onClick={show("version")}>
        New version
      </button>
      <button type="button" className="btn btn-bad" onClick={show("delete")}>
        Delete
      </button>
      {open === "visibility" && (
        <Confirm
          title={publish ? "Publish the Datasheet" : "Make it private"}
          text={
            publish
              ? "Everybody will see it, with all its versions and the comments of its text, also without an account. You can make it private again."
              : "Only you will see it. It also disappears from your public collections."
          }
          action={publish ? "Publish" : "Make private"}
          busy={change.isPending}
          error={change.error}
          onNo={close}
          onYes={() => change.mutate({ visibility: publish ? "public" : "private" })}
        />
      )}
      {open === "collections" && <InCollections d={d} onClose={close} />}
      {open === "rename" && (
        <Modal title="Rename" onClose={close}>
          <form
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              change.mutate({ name });
            }}
          >
            <Field label="Name">
              {(id) => (
                <input
                  id={id}
                  className="field"
                  required
                  maxLength={200}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              )}
            </Field>
            <ErrorNote error={change.error} />
            <button type="submit" className="btn btn-go" disabled={change.isPending}>
              Save the name
            </button>
          </form>
        </Modal>
      )}
      {open === "version" && (
        <Modal wide title="New version" onClose={close}>
          <p className="mb-4">
            <button
              type="button"
              className="link"
              onClick={() =>
                navigate("/extract", { state: { datasheetId: d.id, name: d.name, url: d.url ?? "" } })
              }
            >
              Extract it again
            </button>{" "}
            from its documentation, or upload the text. The versions that it has stay.
          </p>
          <FileText value={text} onChange={setText} />
          <ErrorNote error={upload.error} />
          <button
            type="button"
            className="btn btn-go"
            disabled={!text.trim() || upload.isPending}
            onClick={() => upload.mutate()}
          >
            Upload the version
          </button>
        </Modal>
      )}
      {open === "delete" && (
        <Confirm
          bad
          title="Delete the Datasheet"
          text="Its versions and its evidence are deleted too. This cannot be undone."
          action="Delete the Datasheet"
          busy={remove.isPending}
          error={remove.error}
          onNo={close}
          onYes={() => remove.mutate()}
        />
      )}
    </div>
  );
}
