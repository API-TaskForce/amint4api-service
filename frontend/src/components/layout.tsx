import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import { useMe } from "../api/session";
import { Icon } from "./icons";

function ThemeButton() {
  const root = document.documentElement;
  const isDark = () =>
    root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  const [dark, setDark] = useState(isDark);
  return (
    <button
      type="button"
      className="grid size-11 place-items-center rounded-xl"
      aria-label={dark ? "Use the light mode" : "Use the dark mode"}
      onClick={() => {
        const theme = dark ? "light" : "dark";
        root.dataset.theme = theme;
        try {
          localStorage.setItem("theme", theme);
        } catch {
          // Without storage it lasts until the page is closed.
        }
        setDark(!dark);
      }}
    >
      <Icon name={dark ? "sun" : "moon"} />
    </button>
  );
}

/** It stays while the page moves. Over the picture of the first page it has no background until then. */
function Header({ picture }: { picture: boolean }) {
  const me = useMe();
  const { pathname } = useLocation();
  const [moved, setMoved] = useState(false);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const look = () => setMoved(scrollY > 24);
    look();
    addEventListener("scroll", look, { passive: true });
    return () => removeEventListener("scroll", look);
  }, []);
  // biome-ignore lint/correctness/useExhaustiveDependencies: the menu closes in a new page
  useEffect(() => setOpen(false), [pathname]);

  const clear = picture && !moved && !open;
  const item = ({ isActive }: { isActive: boolean }) =>
    `inline-flex min-h-11 items-center rounded-xl px-3.5 text-[0.95rem] font-medium no-underline transition-colors ${
      clear ? "hover:bg-white/15" : isActive ? "bg-pale text-mint" : "text-soft hover:bg-chip hover:text-ink"
    }`;
  const links = (
    <>
      <NavLink to="/" end className={item}>
        Datasheets
      </NavLink>
      <NavLink to="/collections" className={item}>
        Collections
      </NavLink>
      {me && (
        <NavLink to={`/users/${me.username}`} className={item}>
          {me.username}
        </NavLink>
      )}
      {me === null && (
        <NavLink to="/login" className={item}>
          Log in
        </NavLink>
      )}
    </>
  );
  return (
    <header
      className={`sticky top-0 z-20 border-b transition-colors duration-300 ${picture ? "-mb-[4.1875rem]" : ""} ${
        clear ? "border-transparent text-white" : "border-line bg-page/95 text-ink backdrop-blur-xl"
      }`}
    >
      <nav aria-label="Main" className="wrap">
        <div className="flex h-16.5 items-center gap-1">
          <Link
            to="/"
            className="me-auto inline-flex min-h-11 items-center gap-2.5 font-serif text-[1.65rem] leading-none no-underline"
          >
            <img src="/favicon.svg" alt="" width={28} height={28} />
            A-MINT4API
          </Link>
          <div className="hidden items-center gap-1 md:flex">{links}</div>
          <NavLink
            to="/extract"
            className={`ms-2 inline-flex min-h-10 items-center rounded-xl px-4 text-[0.95rem] font-semibold no-underline transition-colors ${
              clear ? "bg-[#7ff0c5] text-[#07211a] hover:bg-white" : "bg-go text-ongo hover:opacity-90"
            }`}
          >
            Extract
          </NavLink>
          <ThemeButton />
          <button
            type="button"
            className="grid size-11 place-items-center rounded-xl md:hidden"
            aria-label={open ? "Close the menu" : "Open the menu"}
            aria-expanded={open}
            onClick={() => setOpen(!open)}
          >
            <Icon name={open ? "close" : "menu"} />
          </button>
        </div>
        {open && <div className="flex flex-col gap-1 pb-4 md:hidden">{links}</div>}
      </nav>
    </header>
  );
}

export function Layout() {
  const { pathname } = useLocation();
  // biome-ignore lint/correctness/useExhaustiveDependencies: a new page starts at its top
  useEffect(() => {
    scrollTo(0, 0);
  }, [pathname]);
  return (
    <>
      <a href="#content" className="btn absolute top-2 left-2 z-30 -translate-y-20 focus:translate-y-0">
        Skip to the content
      </a>
      <Header picture={pathname === "/"} />
      <main id="content" className="min-h-[70vh] pb-20">
        <Outlet />
      </main>
      <footer className="border-line border-t">
        <div className="wrap soft flex flex-wrap justify-between gap-x-8 gap-y-2 py-7">
          <span>Generated Datasheets are drafts. Check the source of a value before you rely on it.</span>
          <a className="link" href="/docs">
            API for programs
          </a>
        </div>
      </footer>
    </>
  );
}
