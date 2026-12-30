import { useMutation, useQuery } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { api, data } from "../api/client";
import { useSessionChange } from "../api/session";
import { ErrorNote, Field, Strip } from "../components/ui";

/** Only a page of this web: an address of another site could be a trap. */
const inside = (to: string | null) => (to && /^\/(?![/\\])/.test(to) ? to : null);

export function Login() {
  const [params] = useSearchParams();
  const change = useSessionChange();
  const [input, setInput] = useState({ username: "", password: "" });
  const next = inside(params.get("next"));
  const login = useMutation({
    mutationFn: () => data(api.POST("/auth/login", { body: input })),
    onSuccess: (me) => change(me, next ?? `/users/${me.username}`),
  });
  return (
    <>
      <Strip
        title="Log in"
        text={next === "/extract" ? "Extracting an API needs an account. What you wrote is kept." : undefined}
      />
      <div className="wrap pt-6">
        <form
          className="card max-w-115 p-7"
          onSubmit={(e: FormEvent) => {
            e.preventDefault();
            login.mutate();
          }}
        >
          <Field label="User name or email">
            {(id) => (
              <input
                id={id}
                className="field"
                autoComplete="username"
                required
                value={input.username}
                onChange={(e) => setInput({ ...input, username: e.target.value })}
              />
            )}
          </Field>
          <Field label="Password">
            {(id) => (
              <input
                id={id}
                type="password"
                className="field"
                autoComplete="current-password"
                required
                value={input.password}
                onChange={(e) => setInput({ ...input, password: e.target.value })}
              />
            )}
          </Field>
          <ErrorNote error={login.error} />
          <div className="flex flex-wrap items-center gap-4">
            <button type="submit" className="btn btn-go" disabled={login.isPending}>
              Log in
            </button>
            <Link className="link" to={`/register${next ? `?next=${encodeURIComponent(next)}` : ""}`}>
              Create an account
            </Link>
          </div>
        </form>
      </div>
    </>
  );
}

export function Register() {
  const [params] = useSearchParams();
  const change = useSessionChange();
  const [input, setInput] = useState({ username: "", email: "", password: "" });
  const info = useQuery({ queryKey: ["info"], queryFn: () => data(api.GET("/info")) });
  const register = useMutation({
    mutationFn: () => data(api.POST("/auth/register", { body: input })),
    onSuccess: (me) => change(me, inside(params.get("next")) ?? `/users/${me.username}`),
  });
  if (info.data && !info.data.registrationOpen)
    return (
      <Strip
        title="Registration is closed"
        text="Ask the administrator for an account. You can see everything that is public without one."
      >
        <Link className="btn btn-go" to="/">
          Explore the Datasheets
        </Link>
      </Strip>
    );
  return (
    <>
      <Strip
        title="Create an account"
        text="To extract APIs and keep your own Datasheets and collections. To look at the public ones you do not need it."
      />
      <div className="wrap pt-6">
        <form
          className="card max-w-115 p-7"
          onSubmit={(e: FormEvent) => {
            e.preventDefault();
            register.mutate();
          }}
        >
          <Field label="User name" help="From 3 to 30 letters, numbers, - or _. Everybody can see it.">
            {(id) => (
              <input
                id={id}
                className="field"
                autoComplete="username"
                required
                pattern="[A-Za-z0-9_\-]{3,30}"
                value={input.username}
                onChange={(e) => setInput({ ...input, username: e.target.value })}
              />
            )}
          </Field>
          <Field label="Email" help="Only you and the administrator see it.">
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
          <Field label="Password" help="10 characters or more.">
            {(id) => (
              <input
                id={id}
                type="password"
                className="field"
                autoComplete="new-password"
                required
                minLength={10}
                maxLength={200}
                value={input.password}
                onChange={(e) => setInput({ ...input, password: e.target.value })}
              />
            )}
          </Field>
          <ErrorNote error={register.error} />
          <button type="submit" className="btn btn-go" disabled={register.isPending}>
            Create the account
          </button>
        </form>
      </div>
    </>
  );
}
