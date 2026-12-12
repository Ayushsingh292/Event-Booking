import { useCallback, useEffect, useState } from "react";

import { errorMessage } from "../api";
import { useAuth } from "../auth";
import EventCard from "../components/EventCard";
import SearchForm, { type SearchFilters } from "../components/SearchForm";
import type { EventPage } from "../types";

const PAGE_SIZE = 12;

export default function EventsPage() {
  const { request } = useAuth();
  const [filters, setFilters] = useState<SearchFilters>({});
  const [page, setPage] = useState(1);
  const [data, setData] = useState<EventPage | null>(null);
  const [loadError, setLoadError] = useState("");
  const [reloads, setReloads] = useState(0);

  const reload = useCallback(() => setReloads((count) => count + 1), []);
  const searching = Object.keys(filters).length > 0;

  function search(next: SearchFilters) {
    setFilters(next);
    setPage(1);
  }

  useEffect(() => {
    let current = true;
    const params = new URLSearchParams({
      ...filters,
      page: String(page),
      page_size: String(PAGE_SIZE),
    });
    const path = Object.keys(filters).length > 0 ? "/events/search" : "/events";
    request<EventPage>(`${path}?${params}`)
      .then((result) => {
        if (!current) return;
        setData(result);
        setLoadError("");
      })
      .catch((error) => {
        if (current) setLoadError(errorMessage(error));
      });
    // Ignore a response that arrives after a newer request was made.
    return () => {
      current = false;
    };
  }, [filters, page, reloads, request]);

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <section>
      <div className="mb-6">
        <h1 className="text-2xl font-semibold">Upcoming events</h1>
        <p className="mt-1 text-sm text-slate-600">Times are shown in India Standard Time.</p>
      </div>

      <SearchForm onSearch={search} />

      {loadError && (
        <p role="alert" className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
          {loadError}
        </p>
      )}

      {!data && !loadError && <p className="text-slate-600">Loading events…</p>}

      {data && data.items.length === 0 && (
        <p className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-slate-600">
          {searching ? "No events match your search." : "No upcoming events right now."}
        </p>
      )}

      {data && data.items.length > 0 && (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {data.items.map((event) => (
            <EventCard key={event.id} event={event} onSeatsChanged={reload} />
          ))}
        </div>
      )}

      {data && totalPages > 1 && (
        <nav aria-label="Pages" className="mt-8 flex items-center justify-center gap-4">
          <button
            type="button"
            onClick={() => setPage((current) => current - 1)}
            disabled={page <= 1}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-100 disabled:opacity-50"
          >
            Previous
          </button>
          <span className="text-sm text-slate-600">
            Page {page} of {totalPages}
          </span>
          <button
            type="button"
            onClick={() => setPage((current) => current + 1)}
            disabled={page >= totalPages}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-100 disabled:opacity-50"
          >
            Next
          </button>
        </nav>
      )}
    </section>
  );
}
