import { useState, type FormEvent } from "react";

import { errorMessage } from "../api";
import { useAuth } from "../auth";
import EventForm from "../components/EventForm";
import { EmptyState, FormAlert, Spinner } from "../components/FormParts";
import Icon from "../components/Icon";
import Pagination from "../components/Pagination";
import { CATEGORY_POSTERS } from "../components/EventCard";
import { formatDateTime, formatPrice, plural } from "../format";
import type { EventItem, EventPage } from "../types";
import { useApiData } from "../useApiData";

const PAGE_SIZE = 20;

export default function AdminPage() {
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<EventItem | "new" | null>(null);
  const [notice, setNotice] = useState("");
  const { data, error, reload } = useApiData<EventPage>(
    `/events?page=${page}&page_size=${PAGE_SIZE}`,
  );
  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  function done(message: string) {
    setNotice(message);
    setEditing(null);
    reload();
  }

  return (
    <section className="pt-10">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="badge bg-indigo-50 text-indigo-700 ring-1 ring-indigo-100">
            <Icon name="shield" className="size-3.5" />
            Admin
          </p>
          <h1 className="mt-3 text-3xl font-extrabold tracking-tight text-zinc-900">Manage events</h1>
          <p className="mt-1.5 text-sm text-zinc-500">
            {data ? `${plural(data.total, "upcoming event")}. ` : "Upcoming events. "}
            Events that have started can no longer be changed.
          </p>
        </div>
        {editing === null && (
          <button
            type="button"
            onClick={() => {
              setNotice("");
              setEditing("new");
            }}
            className="btn-primary"
          >
            <Icon name="plus" />
            Add event
          </button>
        )}
      </div>

      {notice && (
        <p
          role="status"
          className="mb-6 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-700"
        >
          <Icon name="check" />
          {notice}
        </p>
      )}
      <div className="mb-4 empty:hidden">
        <FormAlert>{error}</FormAlert>
      </div>

      {editing !== null && (
        <EventForm
          key={editing === "new" ? "new" : editing.id}
          event={editing === "new" ? undefined : editing}
          onSaved={(saved) =>
            done(editing === "new" ? `Created ${saved.name}.` : `Saved ${saved.name}.`)
          }
          onCancel={() => setEditing(null)}
        />
      )}

      {!data && !error && (
        <p className="flex items-center gap-2 text-sm text-zinc-500">
          <Spinner /> Loading events…
        </p>
      )}

      {data && data.items.length === 0 && (
        <EmptyState title="No upcoming events.">Add one to get started.</EmptyState>
      )}

      {data && data.items.length > 0 && (
        <div className="card overflow-x-auto">
          <table className="w-full min-w-[56rem] text-left text-sm">
            <thead className="border-b border-zinc-100 bg-zinc-50/70 text-[11px] font-bold tracking-wider text-zinc-500 uppercase">
              <tr>
                <th className="px-5 py-3.5">Event</th>
                <th className="px-5 py-3.5">Starts</th>
                <th className="px-5 py-3.5">Price</th>
                <th className="px-5 py-3.5">Seats left</th>
                <th className="px-5 py-3.5">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100">
              {data.items.map((event) => (
                <EventRow
                  key={event.id}
                  event={event}
                  onEdit={() => {
                    setNotice("");
                    setEditing(event);
                  }}
                  onChanged={done}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Pagination page={page} totalPages={totalPages} onChange={setPage} />
    </section>
  );
}

type RowProps = {
  event: EventItem;
  onEdit: () => void;
  /** Called with a message after a change, so the page can reload. */
  onChanged: (message: string) => void;
};

function EventRow({ event, onEdit, onChanged }: RowProps) {
  const { request } = useAuth();
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [seats, setSeats] = useState("");
  const [seatsError, setSeatsError] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<string>) {
    setBusy(true);
    setError("");
    try {
      onChanged(await action());
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  function remove() {
    run(async () => {
      await request(`/events/${event.id}`, { method: "DELETE" });
      return `Deleted ${event.name}.`;
    });
  }

  function addSeats(formEvent: FormEvent) {
    formEvent.preventDefault();
    const count = Number(seats);
    if (!/^\d+$/.test(seats.trim()) || count < 1) {
      setSeatsError("Enter at least 1 seat");
      return;
    }
    setSeatsError("");
    run(async () => {
      await request(`/events/${event.id}/add-seats`, { method: "POST", body: { seats: count } });
      setSeats("");
      return `Added ${plural(count, "seat")} to ${event.name}.`;
    });
  }

  const left = event.available_seats / Math.max(event.total_seats, 1);

  return (
    <tr className="align-top transition hover:bg-zinc-50/60">
      <td className="px-5 py-4">
        <div className="flex gap-3">
          <span
            aria-hidden="true"
            className={`mt-0.5 size-9 shrink-0 rounded-lg bg-gradient-to-br ${CATEGORY_POSTERS[event.category]}`}
          />
          <div className="min-w-0">
            <p className="font-semibold text-zinc-900">{event.name}</p>
            <p className="font-mono text-[11px] text-zinc-500">{event.code}</p>
            <p className="mt-0.5 text-xs text-zinc-500 capitalize">
              {event.category} · {event.venue}
            </p>
          </div>
        </div>
      </td>
      <td className="px-5 py-4 whitespace-nowrap text-zinc-600">{formatDateTime(event.starts_at)}</td>
      <td className="px-5 py-4 font-semibold text-zinc-900">{formatPrice(event.price_paise)}</td>
      <td className="px-5 py-4">
        <p className="font-semibold text-zinc-900">
          {event.available_seats} / {event.total_seats}
        </p>
        <div className="mt-1.5 h-1.5 w-24 overflow-hidden rounded-full bg-zinc-100">
          <div
            className={`h-full rounded-full ${left <= 0.2 ? "bg-amber-500" : "bg-indigo-500"}`}
            style={{ width: `${Math.max(left * 100, 3)}%` }}
          />
        </div>
      </td>
      <td className="space-y-2.5 px-5 py-4">
        {confirmingDelete ? (
          <div className="space-y-2 rounded-xl bg-rose-50 p-3 ring-1 ring-rose-100">
            <p className="text-xs font-medium text-rose-800">
              Delete this event? Its confirmed bookings will be cancelled.
            </p>
            <div className="flex gap-2">
              <button type="button" onClick={remove} disabled={busy} className="btn-danger btn-sm">
                {busy ? "Deleting…" : "Yes, delete"}
              </button>
              <button
                type="button"
                onClick={() => setConfirmingDelete(false)}
                disabled={busy}
                className="btn-secondary btn-sm"
              >
                Keep
              </button>
            </div>
          </div>
        ) : (
          <div className="flex gap-1.5">
            <button type="button" onClick={onEdit} className="btn-secondary btn-sm">
              <Icon name="edit" className="size-3.5" />
              Edit
            </button>
            <button
              type="button"
              onClick={() => setConfirmingDelete(true)}
              className="btn-danger-ghost btn-sm"
            >
              <Icon name="trash" className="size-3.5" />
              Delete
            </button>
          </div>
        )}
        <form onSubmit={addSeats} noValidate className="flex gap-1.5">
          <input
            type="number"
            min={1}
            step={1}
            aria-label="Seats to add"
            placeholder="Seats"
            value={seats}
            onChange={(changeEvent) => setSeats(changeEvent.target.value)}
            aria-invalid={seatsError ? true : undefined}
            className="input w-20 rounded-lg px-2.5 py-1.5 text-xs"
          />
          <button type="submit" disabled={busy} className="btn-secondary btn-sm">
            <Icon name="seat" className="size-3.5" />
            Add seats
          </button>
        </form>
        {seatsError && <p className="text-xs font-medium text-rose-600">{seatsError}</p>}
        {error && (
          <p role="alert" className="text-xs font-medium text-rose-600">
            {error}
          </p>
        )}
      </td>
    </tr>
  );
}
