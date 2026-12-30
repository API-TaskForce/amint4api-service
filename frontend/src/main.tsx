import { MutationCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MotionConfig } from "motion/react";
import { type ComponentType, lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter, Navigate, RouterProvider, useLocation } from "react-router";
import { type Me, Problem } from "./api/client";
import { useMe } from "./api/session";
import { Layout } from "./components/layout";
import { Loading } from "./components/ui";
import { Login, Register } from "./pages/access";
import { CollectionPage } from "./pages/collection";
import { Collections, Explore } from "./pages/explore";
import { NotFound } from "./pages/not-found";
import { UserPage } from "./pages/user";
import "./styles.css";

// These are not needed to look at what is public, or they are large.
const DatasheetPage = lazy(() => import("./pages/datasheet").then((m) => ({ default: m.DatasheetPage })));
const Extract = lazy(() => import("./pages/extract").then((m) => ({ default: m.Extract })));
const Settings = lazy(() => import("./pages/settings").then((m) => ({ default: m.Settings })));
const Admin = lazy(() => import("./pages/admin").then((m) => ({ default: m.Admin })));

const queries = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 10_000,
      retry: (n, error) => n < 2 && !(error instanceof Problem && error.status >= 400 && error.status < 500),
    },
  },
  mutationCache: new MutationCache({
    onError: (error) => {
      // The session ended: the page shows it, and what was written stays.
      if (error instanceof Problem && error.code === "login_required")
        void queries.invalidateQueries({ queryKey: ["me"] });
    },
  }),
});

/** A page that needs an account. The API decides it again in each call: this is only to guide. */
function Private({ page: Page, admin }: { page: ComponentType<{ me: Me }>; admin?: boolean }) {
  const me = useMe();
  const { pathname } = useLocation();
  if (me === undefined) return <Loading />;
  if (me === null) return <Navigate to={`/login?next=${encodeURIComponent(pathname)}`} replace />;
  if (admin && me.role !== "admin") return <NotFound />;
  return <Page me={me} />;
}

const late = (page: React.ReactNode) => <Suspense fallback={<Loading />}>{page}</Suspense>;

const router = createBrowserRouter([
  {
    element: <Layout />,
    errorElement: <NotFound error={new Error()} />,
    children: [
      { path: "/", element: <Explore /> },
      { path: "/collections", element: <Collections /> },
      { path: "/collections/:id", element: <CollectionPage /> },
      { path: "/datasheets/:id", element: late(<DatasheetPage />) },
      { path: "/users/:username", element: <UserPage /> },
      { path: "/login", element: <Login /> },
      { path: "/register", element: <Register /> },
      { path: "/extract", element: late(<Private page={Extract} />) },
      { path: "/settings", element: late(<Private page={Settings} />) },
      { path: "/admin", element: late(<Private page={Admin} admin />) },
      { path: "*", element: <NotFound /> },
    ],
  },
]);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queries}>
      <MotionConfig reducedMotion="user">
        <RouterProvider router={router} />
      </MotionConfig>
    </QueryClientProvider>
  </StrictMode>,
);
