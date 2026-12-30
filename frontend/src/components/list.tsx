import { keepPreviousData, useInfiniteQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { ErrorNote } from "./ui";

type Page<T> = { items: T[]; total: number };
const SIZE = 24;

/** A list of the API, page after page. */
export function useList<T>(
  key: unknown[],
  read: (page: { limit: number; offset: number }) => Promise<Page<T>>,
) {
  return useInfiniteQuery({
    queryKey: key,
    queryFn: ({ pageParam }) => read({ limit: SIZE, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: (last, all) => {
      const seen = all.reduce((n, p) => n + p.items.length, 0);
      return last.items.length && seen < last.total ? seen : undefined;
    },
    placeholderData: keepPreviousData,
  });
}

export function List<T extends { id: string }>(props: {
  list: ReturnType<typeof useList<T>>;
  wide?: boolean;
  empty: ReactNode;
  card: (item: T) => ReactNode;
}) {
  const { list } = props;
  if (list.error) return <ErrorNote error={list.error} />;
  if (!list.data)
    return (
      <div className="grid-cards" role="status" aria-label="Loading">
        {[1, 2, 3].map((n) => (
          <div key={n} className="card h-44 animate-pulse" />
        ))}
      </div>
    );
  const items = list.data.pages.flatMap((p) => p.items);
  if (!items.length) return <div className="card text-soft p-8">{props.empty}</div>;
  return (
    <>
      <ul className={props.wide ? "grid-wide" : "grid-cards"}>
        {items.map((i) => (
          <li key={i.id} className="grid min-w-0">
            {props.card(i)}
          </li>
        ))}
      </ul>
      {list.hasNextPage && (
        <div className="mt-7 text-center">
          <button
            type="button"
            className="btn"
            disabled={list.isFetchingNextPage}
            onClick={() => list.fetchNextPage()}
          >
            Show more
          </button>
        </div>
      )}
    </>
  );
}

export const totalOf = (list: { data?: { pages: { total: number }[] } }) => list.data?.pages[0]?.total;
