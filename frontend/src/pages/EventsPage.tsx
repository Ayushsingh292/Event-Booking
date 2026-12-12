import { useState } from "react";

import EventCard from "../components/EventCard";
import { FormAlert } from "../components/FormParts";
import SearchForm, { type SearchFilters } from "../components/SearchForm";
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
      <div className="mb-6">
        <h1 className="text-2xl font-semibold">Upcoming events</h1>
        <p className="mt-1 text-sm text-slate-600">Times are shown in India Standard Time.</p>
      </div>

      <SearchForm onSearch={search} />

      <div className="mb-4 empty:hidden">
        <FormAlert>{loadError}</FormAlert>
      </div>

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
