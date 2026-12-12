import { useId, useState, type FormEvent } from "react";

import { errorMessage } from "../api";
import { useAuth } from "../auth";
import { formatDateTime, formatPrice, hasStarted, plural, seatsLeft } from "../format";
import type { Category, EventItem } from "../types";

const CATEGORY_STYLES: Record<Category, string> = {
  concert: "bg-fuchsia-100 text-fuchsia-800",
  conference: "bg-sky-100 text-sky-800",
  sports: "bg-emerald-100 text-emerald-800",
  theatre: "bg-amber-100 text-amber-800",
  other: "bg-slate-100 text-slate-700",
};

type Props = {
  event: EventItem;
  /** Called after any booking attempt, so the list can show fresh seat counts. */
  onSeatsChanged: () => void;
};

export default function EventCard({ event, onSeatsChanged }: Props) {
  const headingId = useId();
  const started = hasStarted(event.starts_at);
  const soldOut = event.available_seats === 0;

  return (
    <article
      aria-labelledby={headingId}
      className="flex flex-col rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <span
          className={`rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${CATEGORY_STYLES[event.category]}`}
        >
          {event.category}
        </span>
        <span className="font-mono text-xs text-slate-500">{event.code}</span>
      </div>
      <h2 id={headingId} className="text-lg font-semibold leading-snug">
        {event.name}
      </h2>
      <p className="mt-1 text-sm text-slate-600">{event.venue}</p>
      <p className="mt-1 text-sm text-slate-600">{formatDateTime(event.starts_at)}</p>

      <div className="mt-4 flex items-baseline justify-between">
        <span className="text-xl font-semibold">{formatPrice(event.price_paise)}</span>
        {started ? (
          <span className="text-sm font-medium text-slate-500">Started</span>
        ) : soldOut ? (
          <span className="text-sm font-medium text-red-600">Sold out</span>
        ) : (
          <span className="text-sm text-slate-600">{seatsLeft(event.available_seats)}</span>
        )}
      </div>

      <BookingForm
        event={event}
        bookable={!started && !soldOut}
        onSeatsChanged={onSeatsChanged}
      />
    </article>
  );
}

function BookingForm({
  event,
  bookable,
  onSeatsChanged,
}: Props & { bookable: boolean }) {
  const { request } = useAuth();
  const inputId = useId();
  const [tickets, setTickets] = useState("1");
  const [fieldError, setFieldError] = useState("");
  const [serverError, setServerError] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [submitting, setSubmitting] = useState(false);

  function validate(): number | null {
    const count = Number(tickets);
    if (!/^\d+$/.test(tickets.trim()) || count < 1) {
      setFieldError("Choose at least 1 whole ticket");
      return null;
    }
    if (count > event.available_seats) {
      setFieldError(`Only ${seatsLeft(event.available_seats)}`);
      return null;
    }
    return count;
  }

  async function handleSubmit(formEvent: FormEvent) {
    formEvent.preventDefault();
    setFieldError("");
    setServerError("");
    setConfirmation("");
    const count = validate();
    if (count === null) return;

    setSubmitting(true);
    try {
      await request(`/events/${event.id}/book`, { method: "POST", body: { tickets: count } });
      setConfirmation(`Booked ${plural(count, "ticket")}.`);
      setTickets("1");
    } catch (error) {
      setServerError(errorMessage(error));
    } finally {
      setSubmitting(false);
      onSeatsChanged();
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="mt-4 border-t border-slate-100 pt-4">
      <div className="flex items-end gap-2">
        <div className="w-24">
          <label htmlFor={inputId} className="block text-xs font-medium text-slate-600">
            Tickets
          </label>
          <input
            id={inputId}
            type="number"
            inputMode="numeric"
            min={1}
            step={1}
            value={tickets}
            onChange={(changeEvent) => setTickets(changeEvent.target.value)}
            disabled={!bookable}
            aria-invalid={fieldError ? true : undefined}
            className="mt-1 block w-full rounded-md border border-slate-300 px-2 py-1.5 disabled:bg-slate-100 aria-invalid:border-red-500"
          />
        </div>
        <button
          type="submit"
          disabled={!bookable || submitting}
          className="flex-1 rounded-md bg-indigo-600 px-4 py-2 font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          {submitting ? "Booking…" : "Book"}
        </button>
      </div>
      {fieldError && <p className="mt-2 text-sm text-red-600">{fieldError}</p>}
      {serverError && (
        <p role="alert" className="mt-2 text-sm text-red-600">
          {serverError}
        </p>
      )}
      {confirmation && (
        <p role="status" className="mt-2 text-sm text-emerald-700">
          {confirmation}
        </p>
      )}
    </form>
  );
}
