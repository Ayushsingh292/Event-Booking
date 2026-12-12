import { useState, type FormEvent } from "react";

import { errorMessage } from "../api";
import { useAuth } from "../auth";
import EventForm from "../components/EventForm";
import { FormAlert } from "../components/FormParts";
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
    <section>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Manage events</h1>
          <p className="mt-1 text-sm text-slate-600">
            Upcoming events. Events that have started can no longer be changed.
          </p>
        </div>
        {editing === null && (
          <button
            type="button"
            onClick={() => {
              setNotice("");
              setEditing("new");
            }}
            className="rounded-md bg-indigo-600 px-4 py-2 font-medium text-white hover:bg-indigo-700"
          >
            Add event
          </button>
        )}
      </div>

      {notice && (
        <p role="status" className="mb-4 rounded-md bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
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

      {data && data.items.length === 0 && (
        <p className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-slate-600">
          No upcoming events. Add one to get started.
        </p>
      )}

      {data && data.items.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Event</th>
                <th className="px-4 py-3">Starts</th>
                <th className="px-4 py-3">Price</th>
                <th className="px-4 py-3">Seats left</th>
                <th className="px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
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

      {data && totalPages > 1 && (
        <nav aria-label="Pages" className="mt-6 flex items-center justify-center gap-4 text-sm">
          <button
            type="button"
            onClick={() => setPage((current) => current - 1)}
            disabled={page <= 1}
            className="rounded-md border border-slate-300 px-3 py-1.5 hover:bg-slate-100 disabled:opacity-50"
          >
            Previous
          </button>
          <span className="text-slate-600">
            Page {page} of {totalPages}
          </span>
          <button
            type="button"
            onClick={() => setPage((current) => current + 1)}
            disabled={page >= totalPages}
            className="rounded-md border border-slate-300 px-3 py-1.5 hover:bg-slate-100 disabled:opacity-50"
          >
            Next
          </button>
        </nav>
      )}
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

  return (
    <tr className="align-top">
      <td className="px-4 py-3">
        <p className="font-medium">{event.name}</p>
        <p className="font-mono text-xs text-slate-500">{event.code}</p>
        <p className="text-xs capitalize text-slate-500">
          {event.category} · {event.venue}
        </p>
      </td>
      <td className="px-4 py-3 text-slate-600">{formatDateTime(event.starts_at)}</td>
      <td className="px-4 py-3">{formatPrice(event.price_paise)}</td>
      <td className="px-4 py-3">
        {event.available_seats} / {event.total_seats}
      </td>
      <td className="space-y-2 px-4 py-3">
        {confirmingDelete ? (
          <div className="space-y-2">
            <p className="text-xs text-red-700">
              Delete this event? Its confirmed bookings will be cancelled.
            </p>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={remove}
                disabled={busy}
                className="rounded-md bg-red-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-red-700 disabled:opacity-60"
              >
                {busy ? "Deleting…" : "Yes, delete"}
              </button>
              <button
                type="button"
                onClick={() => setConfirmingDelete(false)}
                disabled={busy}
                className="rounded-md border border-slate-300 px-2.5 py-1 text-xs hover:bg-slate-100"
              >
                Keep
              </button>
            </div>
          </div>
        ) : (
          <div className="flex gap-2">
            <button
              type="button"
              onClick={onEdit}
              className="rounded-md border border-slate-300 px-2.5 py-1 text-xs hover:bg-slate-100"
            >
              Edit
            </button>
            <button
              type="button"
              onClick={() => setConfirmingDelete(true)}
              className="rounded-md border border-red-300 px-2.5 py-1 text-xs text-red-700 hover:bg-red-50"
            >
              Delete
            </button>
          </div>
        )}
        <form onSubmit={addSeats} noValidate className="flex gap-2">
          <input
            type="number"
            min={1}
            step={1}
            aria-label="Seats to add"
            placeholder="Seats"
            value={seats}
            onChange={(changeEvent) => setSeats(changeEvent.target.value)}
            className="w-20 rounded-md border border-slate-300 px-2 py-1 text-xs"
          />
          <button
            type="submit"
            disabled={busy}
            className="rounded-md border border-indigo-300 px-2.5 py-1 text-xs text-indigo-700 hover:bg-indigo-50 disabled:opacity-60"
          >
            Add seats
          </button>
        </form>
        {seatsError && <p className="text-xs text-red-600">{seatsError}</p>}
        {error && (
          <p role="alert" className="text-xs text-red-600">
            {error}
          </p>
        )}
      </td>
    </tr>
  );
}
