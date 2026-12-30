import { AnimatePresence, motion } from "motion/react";
import { type ReactNode, useEffect, useId, useRef, useState } from "react";
import { Problem } from "../api/client";
import { type AnyIcon, Icon } from "./icons";

/** Pale band with the title of a page. */
export function Strip(props: {
  path?: ReactNode;
  tile?: ReactNode;
  title: string;
  text?: ReactNode;
  children?: ReactNode;
}) {
  useEffect(() => {
    document.title = `${props.title} - A-MINT4API`;
  }, [props.title]);
  return (
    <section className="from-pale to-page wrap bg-linear-to-b pt-11 pb-2">
      {props.path && <nav className="soft mb-3">{props.path}</nav>}
      <h1 className="flex items-center gap-4">
        {props.tile}
        <span className="[overflow-wrap:anywhere]">{props.title}</span>
      </h1>
      {props.text && <p className="text-soft mt-3 max-w-[60ch] whitespace-pre-line">{props.text}</p>}
      {props.children && <div className="mt-5 flex flex-wrap items-center gap-3">{props.children}</div>}
    </section>
  );
}

export function Stats({ items }: { items: (readonly [value: ReactNode, label: string])[] }) {
  return (
    <dl className="mb-7 flex flex-wrap gap-x-13 gap-y-4">
      {items.map(([value, label]) => (
        <div key={label} className="flex flex-col-reverse">
          <dt className="soft">{label}</dt>
          <dd className="font-serif text-[2.6rem] leading-[1.05]">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Tabs<T extends string>(props: {
  tabs: readonly (readonly [T, string])[];
  now: T;
  onChange: (tab: T) => void;
}) {
  const id = useId();
  return (
    <div role="tablist" className="border-line mb-5 flex gap-7 overflow-x-auto border-b">
      {props.tabs.map(([tab, name]) => (
        <button
          key={tab}
          type="button"
          role="tab"
          aria-selected={tab === props.now}
          onClick={() => props.onChange(tab)}
          className={`relative min-h-12 flex-none font-medium ${tab === props.now ? "text-mint" : "text-soft"}`}
        >
          {name}
          {tab === props.now && (
            <motion.span layoutId={id} className="bg-mint absolute inset-x-0 bottom-0 h-0.5 rounded" />
          )}
        </button>
      ))}
    </div>
  );
}

export function Notice({
  tone = "warn",
  icon = "alert",
  children,
}: {
  tone?: "warn" | "bad";
  icon?: AnyIcon;
  children: ReactNode;
}) {
  const color = tone === "bad" ? "bg-badbg text-bad" : "bg-warnbg text-warn";
  return (
    <div
      className={`${color} mb-4 flex items-start gap-3 rounded-2xl px-4.5 py-3.5`}
      role={tone === "bad" ? "alert" : undefined}
    >
      <span className="mt-0.5">
        <Icon name={icon} />
      </span>
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}

/** What the API says about an error, with its list if it has one. */
export function ErrorNote({ error }: { error: unknown }) {
  if (!error) return null;
  const problem = error instanceof Problem ? error : null;
  return (
    <Notice tone="bad">
      {problem?.message ?? "Something failed in this page. Reload it."}
      {!!problem?.errors.length && (
        <ul className="mt-2 list-disc ps-5 text-sm [overflow-wrap:anywhere]">
          {problem.errors.map((e) => (
            <li key={e}>{e}</li>
          ))}
        </ul>
      )}
    </Notice>
  );
}

export function Loading() {
  return (
    <div className="wrap py-10" role="status" aria-label="Loading">
      <div className="grid-cards">
        {[1, 2, 3].map((n) => (
          <div key={n} className="card h-44 animate-pulse" />
        ))}
      </div>
    </div>
  );
}

export function Field(props: { label: string; help?: ReactNode; children: (id: string) => ReactNode }) {
  const id = useId();
  return (
    <div className="mb-4">
      <label htmlFor={id} className="mb-1.5 block font-medium">
        {props.label}
      </label>
      {props.children(id)}
      {props.help && <p className="soft mt-1.5">{props.help}</p>}
    </div>
  );
}

export function Modal(props: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = dialog.current;
    d?.showModal();
    return () => d?.close();
  }, []);
  return (
    <dialog
      ref={dialog}
      onCancel={props.onClose}
      aria-label={props.title}
      className={`bg-card text-ink w-[calc(100vw-2rem)] rounded-3xl p-6 backdrop:bg-black/45 sm:p-7 ${props.wide ? "max-w-3xl" : "max-w-lg"}`}
    >
      <div className="mb-4 flex items-start justify-between gap-4">
        <h2>{props.title}</h2>
        <button type="button" className="btn px-2.5" onClick={props.onClose} aria-label="Close">
          <Icon name="close" />
        </button>
      </div>
      {props.children}
    </dialog>
  );
}

/** Asks before what cannot be undone, or before others can see something. */
export function Confirm(props: {
  title: string;
  text: ReactNode;
  action: string;
  bad?: boolean;
  busy: boolean;
  error: unknown;
  onYes: () => void;
  onNo: () => void;
}) {
  return (
    <Modal title={props.title} onClose={props.onNo}>
      <div className="mb-5">{props.text}</div>
      <ErrorNote error={props.error} />
      <div className="flex flex-wrap justify-end gap-3">
        <button type="button" className="btn" onClick={props.onNo}>
          Cancel
        </button>
        <button
          type="button"
          className={`btn ${props.bad ? "btn-bad" : "btn-go"}`}
          disabled={props.busy}
          onClick={props.onYes}
        >
          {props.action}
        </button>
      </div>
    </Modal>
  );
}

/** Panel at the side, or at the bottom on a phone. */
export function Side({
  open,
  label,
  onClose,
  children,
}: {
  open: boolean;
  label: string;
  onClose: () => void;
  children: ReactNode;
}) {
  useEffect(() => {
    if (!open) return;
    const key = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    addEventListener("keydown", key);
    return () => removeEventListener("keydown", key);
  }, [open, onClose]);
  return (
    <AnimatePresence>
      {open && (
        <motion.aside
          role="dialog"
          aria-label={label}
          initial={{ opacity: 0, x: 28 }}
          animate={{ opacity: 1, x: 0 }}
          exit={{ opacity: 0, x: 28 }}
          transition={{ duration: 0.22, ease: [0.2, 0.8, 0.2, 1] }}
          className="card fixed inset-x-0 bottom-0 z-20 max-h-[72vh] overflow-auto rounded-b-none p-6 shadow-2xl sm:inset-y-3 sm:right-3 sm:left-auto sm:max-h-none sm:w-105 sm:rounded-3xl"
        >
          {children}
        </motion.aside>
      )}
    </AnimatePresence>
  );
}

export function Copy({ text, label = "Copy" }: { text: string; label?: string }) {
  const [state, setState] = useState(label);
  return (
    <button
      type="button"
      className="btn"
      onClick={() =>
        navigator.clipboard.writeText(text).then(
          () => setState("Copied"),
          () => setState("Select it to copy it"),
        )
      }
    >
      {state}
    </button>
  );
}

export function PrivateMark() {
  return (
    <span className="soft inline-flex items-center gap-1">
      <Icon name="lock" size={15} />
      Private
    </span>
  );
}
