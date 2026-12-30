/** The API, with the types of its contract. */
import createClient, { type Middleware } from "openapi-fetch";
import type { components, paths } from "./schema";

export type Schemas = components["schemas"];
export type Me = Schemas["Me"];
export type DatasheetSummary = Schemas["DatasheetSummary"];
export type DatasheetDetail = Schemas["Datasheet"];
export type Version = Schemas["Version"];
export type Fact = Schemas["Fact"];
export type CollectionSummary = Schemas["CollectionSummary"];
export type Collection = Schemas["Collection"];
export type Extraction = Schemas["Extraction"];
export type IconName = CollectionSummary["icon"];
export type Visibility = DatasheetSummary["visibility"];

/** An error that the API explains. `code` is for the web and `message` for people. */
export class Problem extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly errors: string[] = [],
  ) {
    super(message);
  }
}

const explain: Middleware = {
  async onResponse({ response }) {
    if (response.ok) return;
    const body = await response.json().catch(() => null);
    throw new Problem(
      response.status,
      body?.code ?? "unavailable",
      body?.detail ?? "The service does not answer. Try again in a moment.",
      body?.errors ?? [],
    );
  },
  onError() {
    return new Problem(0, "unavailable", "The service does not answer. Check your connection and try again.");
  },
};

const baseUrl = "/api/v1";
export const api = createClient<paths>({ baseUrl });
/** Without the session: what it gives is exactly what a visitor sees. */
export const visitorApi = createClient<paths>({ baseUrl, credentials: "omit" });
api.use(explain);
visitorApi.use(explain);

/** The answer of a call. The middleware has already raised its errors. */
export async function data<T>(call: Promise<{ data?: T }>): Promise<T> {
  return (await call).data as T;
}
