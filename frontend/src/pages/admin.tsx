import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useDeferredValue, useState } from "react";
import { Link } from "react-router";
import { api, data, type Schemas } from "../api/client";
import { totalOf, useList } from "../components/list";
import { Confirm, ErrorNote, Field, Modal, Notice, Strip, Tabs } from "../components/ui";
import { count, date, dollars } from "../datasheet/format";

type User = Schemas["AdminUser"];
type ServiceSettings = Schemas["ServiceSettings"];

function Check({
  label,
  checked,
  onChange,
}: {
  label: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <label className="mb-3 flex min-h-10 cursor-pointer items-center gap-3">
      <input
        type="checkbox"
        className="accent-go size-5"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
      />
      {label}
    </label>
  );
}

function NumberField(props: {
  label: string;
  help?: string;
  value: number;
  step?: string;
  min?: number;
  onChange: (v: number) => void;
}) {
  return (
    <Field label={props.label} help={props.help}>
      {(id) => (
        <input
          id={id}
          type="number"
          className="field"
          required
          min={props.min ?? 0}
          step={props.step ?? "1"}
          value={Number.isNaN(props.value) ? "" : props.value}
          onChange={(e) => props.onChange(e.target.valueAsNumber)}
        />
      )}
    </Field>
  );
}

function UserForm({ user, onClose }: { user?: User; onClose: () => void }) {
  const queries = useQueryClient();
  const [input, setInput] = useState({
    username: "",
    password: "",
    email: user?.email ?? "",
    role: user?.role ?? ("user" as User["role"]),
    active: user?.active ?? true,
    sponsored: user?.sponsored ?? false,
    budgetUsd: user?.budgetUsd ?? 5,
  });
  const [deleting, setDeleting] = useState(false);
  const done = async () => {
    await queries.invalidateQueries();
    onClose();
  };
  const save = useMutation({
    mutationFn: () => {
      const { username, password, ...rest } = input;
      return data(
        user
          ? api.PATCH("/admin/users/{userId}", {
              params: { path: { userId: user.id } },
              body: { ...rest, ...(password && { password }) },
            })
          : api.POST("/admin/users", { body: { ...rest, username, password } }),
      );
    },
    onSuccess: done,
  });
  const remove = useMutation({
    mutationFn: () => data(api.DELETE("/admin/users/{userId}", { params: { path: { userId: user!.id } } })),
    onSuccess: done,
  });
  if (deleting)
    return (
      <Confirm
        bad
        title={`Delete ${user?.username}`}
        text="Its Datasheets, collections and keys are deleted, also the public ones. This cannot be undone."
        action="Delete the account"
        busy={remove.isPending}
        error={remove.error}
        onNo={() => setDeleting(false)}
        onYes={() => remove.mutate()}
      />
    );
  return (
    <Modal title={user ? user.username : "New account"} onClose={onClose}>
      <form
        onSubmit={(e: FormEvent) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        {!user && (
          <Field label="User name" help="From 3 to 30 letters, numbers, - or _.">
            {(id) => (
              <input
                id={id}
                className="field"
                autoComplete="off"
                required
                pattern="[A-Za-z0-9_\-]{3,30}"
                value={input.username}
                onChange={(e) => setInput({ ...input, username: e.target.value })}
              />
            )}
          </Field>
        )}
        <Field label="Email">
          {(id) => (
            <input
              id={id}
              type="email"
              className="field"
              autoComplete="off"
              required
              value={input.email}
              onChange={(e) => setInput({ ...input, email: e.target.value })}
            />
          )}
        </Field>
        <Field
          label={user ? "New password" : "Password"}
          help={
            user ? "Leave it empty to keep the one it has." : "10 characters or more. Send it in a safe way."
          }
        >
          {(id) => (
            <input
              id={id}
              type="password"
              className="field"
              autoComplete="new-password"
              required={!user}
              minLength={10}
              maxLength={200}
              value={input.password}
              onChange={(e) => setInput({ ...input, password: e.target.value })}
            />
          )}
        </Field>
        <Check
          label="Administrator"
          checked={input.role === "admin"}
          onChange={(v) => setInput({ ...input, role: v ? "admin" : "user" })}
        />
        <Check label="Active" checked={input.active} onChange={(active) => setInput({ ...input, active })} />
        <Check
          label="It can use the key of the service"
          checked={input.sponsored}
          onChange={(sponsored) => setInput({ ...input, sponsored })}
        />
        {input.sponsored && (
          <NumberField
            label="Budget, in USD"
            step="0.01"
            value={input.budgetUsd}
            onChange={(budgetUsd) => setInput({ ...input, budgetUsd })}
            help={user && `Spent: ${dollars(user.spentUsd)}. Reserved: ${dollars(user.reservedUsd)}.`}
          />
        )}
        <ErrorNote error={save.error} />
        <div className="flex flex-wrap justify-between gap-3">
          <button type="submit" className="btn btn-go" disabled={save.isPending}>
            {user ? "Save the changes" : "Create the account"}
          </button>
          {user && (
            <button type="button" className="btn btn-bad" onClick={() => setDeleting(true)}>
              Delete the account
            </button>
          )}
        </div>
      </form>
    </Modal>
  );
}

function Users() {
  const [q, setQ] = useState("");
  const search = useDeferredValue(q);
  const [open, setOpen] = useState<User | "new" | null>(null);
  const list = useList(["admin-users", search], (page) =>
    data(api.GET("/admin/users", { params: { query: { q: search || undefined, ...page } } })),
  );
  return (
    <>
      <div className="mb-4 flex flex-wrap justify-between gap-3">
        <input
          type="search"
          className="field max-w-90"
          placeholder="Search a user or an email"
          aria-label="Search a user or an email"
          maxLength={200}
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <button type="button" className="btn btn-go min-h-12" onClick={() => setOpen("new")}>
          New account
        </button>
      </div>
      <ErrorNote error={list.error} />
      <p className="soft mb-2">{count(totalOf(list) ?? 0, "account")}</p>
      <ul className="card">
        {list.data?.pages
          .flatMap((p) => p.items)
          .map((u) => (
            <li
              key={u.id}
              className="border-line flex flex-wrap items-center justify-between gap-3 border-t px-5 py-3.5 first:border-0"
            >
              <span className="min-w-0">
                <Link className="font-semibold" to={`/users/${u.username}`}>
                  {u.username}
                </Link>{" "}
                <span className="soft">
                  {[u.role === "admin" && "administrator", !u.active && "disabled"]
                    .filter(Boolean)
                    .join(", ")}
                </span>
                <span className="soft block [overflow-wrap:anywhere]">
                  {u.email}
                  {u.sponsored && `, ${dollars(u.spentUsd)} spent of ${dollars(u.budgetUsd)}`}
                </span>
              </span>
              <button
                type="button"
                className="btn"
                onClick={() => setOpen(u)}
                aria-label={`Edit ${u.username}`}
              >
                Edit
              </button>
            </li>
          ))}
      </ul>
      {list.hasNextPage && (
        <button type="button" className="btn mt-4" onClick={() => list.fetchNextPage()}>
          Show more
        </button>
      )}
      {open && <UserForm user={open === "new" ? undefined : open} onClose={() => setOpen(null)} />}
    </>
  );
}

function SettingsForm({ now }: { now: ServiceSettings }) {
  const queries = useQueryClient();
  const { serviceKeyConfigured, spentUsd, reservedUsd, ...editable } = now;
  const [input, setInput] = useState(editable);
  const save = useMutation({
    mutationFn: () => data(api.PATCH("/admin/settings", { body: input })),
    onSuccess: async (s) => {
      queries.setQueryData(["admin-settings"], s);
      await queries.invalidateQueries({ queryKey: ["info"] });
    },
  });
  const set = (part: Partial<typeof input>) => setInput({ ...input, ...part });
  return (
    <form
      className="card max-w-160 p-6 sm:p-7"
      onSubmit={(e: FormEvent) => {
        e.preventDefault();
        save.mutate();
      }}
    >
      {!serviceKeyConfigured && (
        <Notice>
          The service has no Anthropic key, so the accounts with a budget cannot use it. It is set in the
          server, with A4A_SERVICE_ANTHROPIC_KEY.
        </Notice>
      )}
      <Check
        label="Anybody can create an account"
        checked={input.registrationOpen}
        onChange={(registrationOpen) => set({ registrationOpen })}
      />
      <NumberField
        label="Total budget of the service, in USD"
        step="0.01"
        value={input.totalBudgetUsd}
        onChange={(totalBudgetUsd) => set({ totalBudgetUsd })}
        help={`Spent: ${dollars(spentUsd)}. Reserved by the extractions in progress: ${dollars(reservedUsd)}.`}
      />
      <NumberField
        label="Limit of each extraction, in USD"
        step="0.01"
        min={0.01}
        value={input.extractionLimitUsd}
        onChange={(extractionLimitUsd) => set({ extractionLimitUsd })}
        help="Also for the ones that users pay. The requests in progress when it is reached are paid too."
      />
      <NumberField
        label="Maximum time of each extraction, in minutes"
        min={1}
        value={input.extractionMaxMinutes}
        onChange={(extractionMaxMinutes) => set({ extractionMaxMinutes })}
      />
      <NumberField
        label="Extractions at the same time"
        min={1}
        value={input.concurrentExtractions}
        onChange={(concurrentExtractions) => set({ concurrentExtractions })}
        help="Each one opens a browser, so they need memory."
      />
      <NumberField
        label="Datasheets that an account can keep"
        value={input.maxDatasheetsPerUser}
        onChange={(maxDatasheetsPerUser) => set({ maxDatasheetsPerUser })}
      />
      <ErrorNote error={save.error} />
      {save.isSuccess && (
        <p className="text-mint mb-3" role="status">
          Saved.
        </p>
      )}
      <button type="submit" className="btn btn-go" disabled={save.isPending}>
        Save the changes
      </button>
    </form>
  );
}

function Hidden() {
  const queries = useQueryClient();
  const [address, setAddress] = useState("");
  const list = useQuery({ queryKey: ["admin-hidden"], queryFn: () => data(api.GET("/admin/hidden")) });
  const change = useMutation({
    mutationFn: ({ kind, id, hidden }: { kind: string; id: string; hidden: boolean }) =>
      data(
        kind === "datasheet"
          ? api.PATCH("/admin/datasheets/{datasheetId}", {
              params: { path: { datasheetId: id } },
              body: { hidden },
            })
          : api.PATCH("/admin/collections/{collectionId}", {
              params: { path: { collectionId: id } },
              body: { hidden },
            }),
      ),
    onSuccess: async () => {
      setAddress("");
      await queries.invalidateQueries();
    },
  });
  const found = address.match(/\/(datasheet|collection)s\/([0-9a-f-]{36})/i);
  return (
    <>
      <form
        className="card mb-6 max-w-160 p-6"
        onSubmit={(e: FormEvent) => {
          e.preventDefault();
          if (found) change.mutate({ kind: found[1]!.toLowerCase(), id: found[2]!, hidden: true });
        }}
      >
        <Field
          label="Hide something public"
          help="Copy here the address of its page. Only its owner will see it."
        >
          {(id) => (
            <input
              id={id}
              className="field"
              required
              value={address}
              onChange={(e) => setAddress(e.target.value)}
            />
          )}
        </Field>
        <ErrorNote error={change.error ?? (address && !found ? new Error("address") : null)} />
        <button type="submit" className="btn" disabled={!found || change.isPending}>
          Hide it
        </button>
      </form>
      <ErrorNote error={list.error} />
      {list.data?.length ? (
        <ul className="card">
          {list.data.map((h) => (
            <li
              key={h.id}
              className="border-line flex flex-wrap items-center justify-between gap-3 border-t px-5 py-3.5 first:border-0"
            >
              <span className="min-w-0">
                <b className="font-semibold">{h.name}</b>
                <span className="soft block">
                  {h.kind === "datasheet" ? "Datasheet" : "Collection"} of {h.owner}, hidden on{" "}
                  {date(h.hiddenAt)}
                </span>
              </span>
              <button
                type="button"
                className="btn"
                disabled={change.isPending}
                onClick={() => change.mutate({ kind: h.kind, id: h.id, hidden: false })}
              >
                Show it again
              </button>
            </li>
          ))}
        </ul>
      ) : (
        list.data && <p className="card text-soft p-8">Nothing is hidden.</p>
      )}
    </>
  );
}

export function Admin() {
  const [tab, setTab] = useState<"users" | "settings" | "hidden">("users");
  const settings = useQuery({
    queryKey: ["admin-settings"],
    queryFn: () => data(api.GET("/admin/settings")),
  });
  return (
    <>
      <Strip title="Administration" />
      <div className="wrap pt-4">
        <Tabs
          now={tab}
          onChange={setTab}
          tabs={[
            ["users", "Accounts"],
            ["settings", "Money and limits"],
            ["hidden", "Hidden content"],
          ]}
        />
        {tab === "users" && <Users />}
        {tab === "settings" &&
          (settings.data ? <SettingsForm now={settings.data} /> : <ErrorNote error={settings.error} />)}
        {tab === "hidden" && <Hidden />}
      </div>
    </>
  );
}
