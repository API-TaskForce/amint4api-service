import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { api, data, type Me, Problem } from "./client";

/** The account in use. `null` is a visitor, and `undefined` is not known yet. */
export function useMe() {
  return useQuery({
    queryKey: ["me"],
    queryFn: (): Promise<Me | null> =>
      data(api.GET("/me")).catch((error) => {
        if (error instanceof Problem && error.status === 401) return null;
        throw error;
      }),
    staleTime: 60_000,
  }).data;
}

/** After entering or leaving, everything that was read can be different. */
export function useSessionChange() {
  const queries = useQueryClient();
  const navigate = useNavigate();
  return async (me: Me | null, to: string) => {
    queries.clear();
    queries.setQueryData(["me"], me);
    await navigate(to, { replace: true });
  };
}
