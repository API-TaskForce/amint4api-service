import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, type ReactNode, useEffect, useState } from "react";
import { api, data, type Me, type Schemas } from "../api/client";
import { useSessionChange } from "../api/session";
import { Confirm, Copy, ErrorNote, Field, Notice, Strip } from "../components/ui";
import { date, dollars } from "../datasheet/format";

function Section({
  id,
  title,
  text,
  children,
}: {
  id: string;
  title: string;
  text?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section id={id} className="card p-6 sm:p-7">
      <h2>{title}</h2>
      {text && <p className="text-soft mt-1.5 mb-4 max-w-[62ch]">{text}</p>}
      {children}
    </section>
  );
}

function ProviderKeys() {
  const queries = useQueryClient();
  const [key, setKey] = useState("");
  const [removing, setRemoving] = useState(false);
  const providers = useQuery({ queryKey: ["providers"], queryFn: () => data(api.GET("/providers")) });
  const keys = useQuery({ queryKey: ["provider-keys"], queryFn: () => data(api.GET("/me/provider-keys")) });
  const refresh = async () => {
    await queries.invalidateQueries({ queryKey: ["provider-keys"] });
    await queries.invalidateQueries({ queryKey: ["me"] });
  };
  const params = { path: { provider: "anthropic" } };
  const save = useMutation({
    mutationFn: () => data(api.PUT("/me/provider-keys/{provider}", { params, body: { key } })),
    onSuccess: async () => {
      setKey("");
      await refresh();
    },
  });
  const remove = useMutation({
    mutationFn: () => data(api.DELETE("/me/provider-keys/{provider}", { params })),
    onSuccess: async () => {
      setRemoving(false);
      await refresh();
    },
  });
  const mine = keys.data?.find((k) => k.provider === "anthropic");
  return (
    <Section
      id="keys"
      title="Model provider"
      text="Extractions are paid with your key. It is stored encrypted, it is only used for your extractions and nobody can see it again."
    >
      <ErrorNote error={providers.error ?? keys.error} />
      <ul className="grid gap-3">
        {providers.data?.map((p) => (
          <li key={p.id} className="border-line border-t pt-4">
            <div className="mb-3 flex flex-wrap items-center gap-3">
              <h3 className="text-lg font-semibold">{p.name}</h3>
              <span className="chip">{p.available ? p.models.join(", ") : "Coming soon"}</span>
            </div>
            {p.available && (
              <>
                {mine && (
                  <p className="mb-3 flex flex-wrap items-center gap-3">
                    <span>
                      Your key ends in <b className="font-mono">{mine.last4}</b>, checked on{" "}
                      {date(mine.checkedAt)}
                    </span>
                    <button type="button" className="btn btn-bad" onClick={() => setRemoving(true)}>
                      Delete the key
                    </button>
                  </p>
                )}
                <form
                  onSubmit={(e: FormEvent) => {
                    e.preventDefault();
                    save.mutate();
                  }}
                >
                  <Field
                    label={mine ? "Replace it with another key" : "Your Anthropic key"}
                    help="It is checked for free before saving it. Set a monthly limit for it in the Anthropic console."
                  >
                    {(id) => (
                      <input
                        id={id}
                        type="password"
                        className="field font-mono"
                        autoComplete="off"
                        required
                        placeholder="sk-ant-..."
                        value={key}
                        onChange={(e) => setKey(e.target.value)}
                      />
                    )}
                  </Field>
                  <ErrorNote error={save.error} />
                  <button type="submit" className="btn btn-go" disabled={save.isPending}>
                    {save.isPending ? "Checking…" : "Check and save"}
                  </button>
                </form>
              </>
            )}
          </li>
        ))}
      </ul>
      {removing && (
        <Confirm
          bad
          title="Delete the key"
          text="The extractions that wait will fail. The ones that run finish with it."
          action="Delete the key"
          busy={remove.isPending}
          error={remove.error}
          onNo={() => setRemoving(false)}
          onYes={() => remove.mutate()}
        />
      )}
    </Section>
  );
}

function AccessKeys() {
  const queries = useQueryClient();
  const [name, setName] = useState("");
  const [revoking, setRevoking] = useState<Schemas["AccessKey"] | null>(null);
  const keys = useQuery({ queryKey: ["access-keys"], queryFn: () => data(api.GET("/me/access-keys")) });
  const refresh = () => queries.invalidateQueries({ queryKey: ["access-keys"] });
  const create = useMutation({
    mutationFn: () => data(api.POST("/me/access-keys", { body: { name } })),
    onSuccess: () => {
      setName("");
      return refresh();
    },
  });
  const revoke = useMutation({
    mutationFn: (accessKeyId: string) =>
      data(api.DELETE("/me/access-keys/{accessKeyId}", { params: { path: { accessKeyId } } })),
    onSuccess: () => {
      setRevoking(null);
      return refresh();
    },
  });
  return (
    <Section
      id="access"
      title="Access keys"
      text="For other programs that act as you, such as a script. They cannot change your account or your keys."
    >
      <ErrorNote error={keys.error} />
      {create.data && (
        <Notice icon="lock">
          <p className="mb-2 font-medium">Copy the key now. It is not shown again.</p>
          <p className="mb-3 font-mono text-sm [overflow-wrap:anywhere]">{create.data.key}</p>
          <Copy text={create.data.key} label="Copy the key" />
        </Notice>
      )}
      <ul className="mb-4">
        {keys.data?.map((k) => (
          <li
            key={k.id}
            className="border-line flex flex-wrap items-center justify-between gap-3 border-t py-3"
          >
            <span className="min-w-0">
              {k.name}{" "}
              <span className="soft block">
                Ends in {k.last4}. {k.lastUsedAt ? `Used on ${date(k.lastUsedAt)}` : "Never used"}
              </span>
            </span>
            <button type="button" className="btn btn-bad" onClick={() => setRevoking(k)}>
              Revoke
            </button>
          </li>
        ))}
      </ul>
      <form
        className="flex flex-wrap items-end gap-3"
        onSubmit={(e: FormEvent) => {
          e.preventDefault();
          create.mutate();
        }}
      >
        <div className="max-w-80 flex-1 [&>div]:mb-0">
          <Field label="Name of the new key">
            {(id) => (
              <input
                id={id}
                className="field"
                required
                maxLength={100}
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            )}
          </Field>
        </div>
        <button type="submit" className="btn min-h-12" disabled={create.isPending}>
          Create the key
        </button>
      </form>
      <div className="mt-3">
        <ErrorNote error={create.error} />
      </div>
      {revoking && (
        <Confirm
          bad
          title="Revoke the key"
          text={`${revoking.name} stops working at once.`}
          action="Revoke the key"
          busy={revoke.isPending}
          error={revoke.error}
          onNo={() => setRevoking(null)}
          onYes={() => revoke.mutate(revoking.id)}
        />
      )}
    </Section>
  );
}

function Account({ me }: { me: Me }) {
  const queries = useQueryClient();
  const change = useSessionChange();
  const empty = { email: me.email, newPassword: "", currentPassword: "" };
  const [input, setInput] = useState(empty);
  const [leaving, setLeaving] = useState(false);
  const save = useMutation({
    mutationFn: () =>
      data(
        api.PATCH("/me", {
          body: {
            currentPassword: input.currentPassword,
            ...(input.email !== me.email && { email: input.email }),
            ...(input.newPassword && { newPassword: input.newPassword }),
          },
        }),
      ),
    onSuccess: (now) => {
      queries.setQueryData(["me"], now);
      setInput({ ...empty, email: now.email });
    },
  });
  const logout = useMutation({
    mutationFn: () => data(api.POST("/auth/logout")),
    onSuccess: () => change(null, "/"),
  });
  const leave = useMutation({
    mutationFn: () => data(api.DELETE("/me")),
    onSuccess: () => change(null, "/"),
  });
  return (
    <Section id="account" title="Account">
      <form
        className="mt-4"
        onSubmit={(e: FormEvent) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <Field label="Email">
          {(id) => (
            <input
              id={id}
              type="email"
              className="field"
              autoComplete="email"
              required
              value={input.email}
              onChange={(e) => setInput({ ...input, email: e.target.value })}
            />
          )}
        </Field>
        <Field label="New password" help="Leave it empty to keep the one you have.">
          {(id) => (
            <input
              id={id}
              type="password"
              className="field"
              autoComplete="new-password"
              minLength={10}
              maxLength={200}
              value={input.newPassword}
              onChange={(e) => setInput({ ...input, newPassword: e.target.value })}
            />
          )}
        </Field>
        <Field label="Current password" help="It is needed to save any change.">
          {(id) => (
            <input
              id={id}
              type="password"
              className="field"
              autoComplete="current-password"
              required
              value={input.currentPassword}
              onChange={(e) => setInput({ ...input, currentPassword: e.target.value })}
            />
          )}
        </Field>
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
      <div className="border-line mt-7 flex flex-wrap gap-3 border-t pt-5">
        <button type="button" className="btn" onClick={() => logout.mutate()}>
          Log out
        </button>
        <button type="button" className="btn btn-bad" onClick={() => setLeaving(true)}>
          Delete the account
        </button>
      </div>
      <ErrorNote error={logout.error} />
      {leaving && (
        <Confirm
          bad
          title="Delete the account"
          text="Your Datasheets, collections and keys are deleted, also the public ones. This cannot be undone."
          action="Delete everything"
          busy={leave.isPending}
          error={leave.error}
          onNo={() => setLeaving(false)}
          onYes={() => leave.mutate()}
        />
      )}
    </Section>
  );
}

export function Settings({ me }: { me: Me }) {
  useEffect(() => {
    if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
  }, []);
  return (
    <>
      <Strip title="Settings" />
      <div className="wrap grid max-w-240 gap-5 pt-6">
        {me.budget && (
          <Section id="budget" title="Budget" text="Your account can also use the key of the service.">
            <p>
              {dollars(me.budget.availableUsd)} left of {dollars(me.budget.totalUsd)}. Spent:{" "}
              {dollars(me.budget.spentUsd)}. Reserved by the extractions in progress:{" "}
              {dollars(me.budget.reservedUsd)}.
            </p>
          </Section>
        )}
        <ProviderKeys />
        <AccessKeys />
        <Account me={me} />
      </div>
    </>
  );
}
