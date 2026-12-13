import { useState } from "react";

import EventCard from "../components/EventCard";
import { EmptyState, FormAlert } from "../components/FormParts";
import Icon from "../components/Icon";
import Pagination from "../components/Pagination";
import SearchForm, { type SearchFilters } from "../components/SearchForm";
import { plural } from "../format";
import type { EventPage } from "../types";
import { useApiData } from "../useApiData";

const PAGE_SIZE = 12;

export default function EventsPage() {
  const [filters, setFilters] = useState<SearchFilters>({});
  const [page, setPage] = useState(1);
  const searching = Object.keys(filters).length > 0;

  const params = new URLSearchParams({
    ...filters,
    page: String(page),
    page_size: String(PAGE_SIZE),
  });
  const path = `${searching ? "/events/search" : "/events"}?${params}`;
  const { data, error: loadError, reload } = useApiData<EventPage>(path);

  function search(next: SearchFilters) {
    setFilters(next);
    setPage(1);
  }

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <section>
      <div className="relative mt-6 overflow-hidden rounded-3xl bg-zinc-950 px-6 pt-12 pb-24 text-white sm:px-10">
        <div
          aria-hidden="true"
          className="absolute inset-0 bg-[radial-gradient(55%_80%_at_0%_0%,rgb(99_102_241/0.6),transparent),radial-gradient(45%_70%_at_100%_100%,rgb(217_70_239/0.45),transparent)]"
        />
        <div
          aria-hidden="true"
          className="absolute inset-0 bg-[linear-gradient(rgb(255_255_255/0.05)_1px,transparent_1px),linear-gradient(90deg,rgb(255_255_255/0.05)_1px,transparent_1px)] bg-[size:40px_40px] [mask-image:linear-gradient(to_bottom,black,transparent)]"
        />
        <div className="relative max-w-2xl">
          <p className="badge bg-white/10 text-indigo-100 ring-1 ring-white/15">
            <Icon name="sparkles" className="size-3.5" />
            Live events across India
          </p>
          <h1 className="mt-5 text-4xl font-extrabold tracking-tight sm:text-5xl">Upcoming events</h1>
          <p className="mt-3 text-base text-zinc-300">
            Concerts, theatre, sports and conferences. Find something you love and book your seats
            in seconds. Times are shown in India Standard Time.
          </p>
        </div>
      </div>

      <div className="relative z-10 -mt-14 px-2 sm:px-6">
        <SearchForm onSearch={search} />
      </div>

      <div className="mt-10 mb-5 flex items-end justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-zinc-900">
            {searching ? "Search results" : "All events"}
          </h2>
          {data && data.total > 0 && (
            <p className="mt-0.5 text-sm text-zinc-500">
              {searching
                ? `${data.total} ${data.total === 1 ? "match" : "matches"}`
                : plural(data.total, "event")}
              {totalPages > 1 && ` · page ${page} of ${totalPages}`}
            </p>
          )}
        </div>
      </div>

      <div className="mb-4 empty:hidden">
        <FormAlert>{loadError}</FormAlert>
      </div>

      {!data && !loadError && (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          <p className="sr-only">Loading events…</p>
          {Array.from({ length: 6 }, (_, index) => (
            <div key={index} aria-hidden="true" className="card overflow-hidden">
              <div className="h-32 animate-pulse bg-zinc-200" />
              <div className="space-y-3 p-5 pt-9">
                <div className="h-5 w-3/4 animate-pulse rounded bg-zinc-200" />
                <div className="h-4 w-1/2 animate-pulse rounded bg-zinc-100" />
                <div className="h-4 w-2/3 animate-pulse rounded bg-zinc-100" />
                <div className="h-10 animate-pulse rounded-xl bg-zinc-100" />
              </div>
            </div>
          ))}
        </div>
      )}

      {data && data.items.length === 0 && (
        <EmptyState
          title={searching ? "No events match your search." : "No upcoming events right now."}
        >
          {searching ? "Try fewer filters or a wider date range." : "Check back soon for new events."}
        </EmptyState>
      )}

      {data && data.items.length > 0 && (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {data.items.map((event) => (
            <EventCard key={event.id} event={event} onSeatsChanged={reload} />
          ))}
        </div>
      )}

      <Pagination page={page} totalPages={totalPages} onChange={setPage} />
    </section>
  );
}
