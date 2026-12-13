import { useId, useState, type FormEvent } from "react";

import { errorMessage } from "../api";
import { useAuth } from "../auth";
import { dayAndMonth, formatDateTime, formatPrice, hasStarted, plural, seatsLeft } from "../format";
import type { Category, EventItem } from "../types";
import { Spinner } from "./FormParts";
import Icon from "./Icon";

/** Poster gradient for each category. */
export const CATEGORY_POSTERS: Record<Category, string> = {
  concert: "from-fuchsia-500 via-purple-600 to-indigo-700",
  conference: "from-sky-400 via-blue-600 to-indigo-700",
  sports: "from-emerald-400 via-teal-600 to-cyan-700",
  theatre: "from-amber-400 via-orange-500 to-rose-600",
  other: "from-zinc-500 via-zinc-700 to-zinc-900",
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
  const { day, month } = dayAndMonth(event.starts_at);

  return (
    <article
      aria-labelledby={headingId}
      className="group card flex flex-col overflow-hidden transition duration-300 hover:-translate-y-1 hover:shadow-[0_20px_40px_-20px_rgb(79_70_229/0.35)]"
    >
      <div className={`relative h-32 bg-gradient-to-br ${CATEGORY_POSTERS[event.category]}`}>
        <div
          aria-hidden="true"
          className="absolute inset-0 bg-[radial-gradient(circle_at_85%_15%,rgb(255_255_255/0.35),transparent_45%),radial-gradient(circle_at_10%_110%,rgb(0_0_0/0.25),transparent_50%)]"
        />
        <div
          aria-hidden="true"
          className="absolute -right-6 -bottom-10 size-36 rounded-full border-[18px] border-white/10 transition duration-500 group-hover:scale-110"
        />
        <div className="relative flex items-start justify-between p-4">
          <span className="badge bg-white/20 text-white capitalize ring-1 ring-white/30 backdrop-blur-sm">
            {event.category}
          </span>
          <span className="rounded-md bg-black/20 px-2 py-1 font-mono text-[11px] font-medium tracking-wider text-white/90 backdrop-blur-sm">
            {event.code}
          </span>
        </div>
        <div
          aria-hidden="true"
          className="absolute -bottom-6 left-4 flex w-14 flex-col items-center rounded-xl bg-white py-1.5 shadow-lg ring-1 ring-zinc-900/5"
        >
          <span className="text-[10px] font-bold tracking-widest text-rose-500 uppercase">{month}</span>
          <span className="text-xl leading-none font-extrabold text-zinc-900">{day}</span>
        </div>
      </div>

      <div className="flex flex-1 flex-col px-5 pt-9 pb-5">
        <h2 id={headingId} className="text-lg leading-snug font-bold tracking-tight text-zinc-900">
          {event.name}
        </h2>
        <p className="mt-2 flex items-center gap-2 text-sm text-zinc-600">
          <Icon name="pin" className="size-4 text-zinc-400" />
          <span className="truncate">{event.venue}</span>
        </p>
        <p className="mt-1 flex items-center gap-2 text-sm text-zinc-600">
          <Icon name="clock" className="size-4 text-zinc-400" />
          <span>{formatDateTime(event.starts_at)}</span>
        </p>

        <div className="mt-4">
          <Availability event={event} started={started} soldOut={soldOut} />
        </div>

        <BookingForm event={event} bookable={!started && !soldOut} onSeatsChanged={onSeatsChanged} />
      </div>
    </article>
  );
}

function Availability({
  event,
  started,
  soldOut,
}: {
  event: EventItem;
  started: boolean;
  soldOut: boolean;
}) {
  if (started) {
    return <span className="badge bg-zinc-100 text-zinc-600">Started</span>;
  }
  if (soldOut) {
    return <span className="badge bg-rose-50 text-rose-600 ring-1 ring-rose-200">Sold out</span>;
  }
  const left = event.available_seats / Math.max(event.total_seats, 1);
  const low = left <= 0.2;
  return (
    <div>
      <div className="flex items-center justify-between text-xs font-medium">
        <span className={low ? "text-amber-700" : "text-zinc-600"}>{seatsLeft(event.available_seats)}</span>
        {low && (
          <span aria-hidden="true" className="flex items-center gap-1 text-amber-600">
            <Icon name="bolt" className="size-3.5" />
            Selling fast
          </span>
        )}
      </div>
      <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-zinc-100">
        <div
          className={`h-full rounded-full ${low ? "bg-amber-500" : "bg-gradient-to-r from-indigo-500 to-violet-500"}`}
          style={{ width: `${Math.max(left * 100, 3)}%` }}
        />
      </div>
    </div>
  );
}

function BookingForm({ event, bookable, onSeatsChanged }: Props & { bookable: boolean }) {
  const { request } = useAuth();
  const inputId = useId();
  const [tickets, setTickets] = useState("1");
  const [fieldError, setFieldError] = useState("");
  const [serverError, setServerError] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const count = Number(tickets);
  const wholeCount = /^\d+$/.test(tickets.trim()) ? count : null;

  function validate(): number | null {
    if (wholeCount === null || wholeCount < 1) {
      setFieldError("Choose at least 1 whole ticket");
      return null;
    }
    if (wholeCount > event.available_seats) {
      setFieldError(`Only ${seatsLeft(event.available_seats)}`);
      return null;
    }
    return wholeCount;
  }

  function step(by: number) {
    const next = Math.min(Math.max((wholeCount ?? 0) + by, 1), Math.max(event.available_seats, 1));
    setTickets(String(next));
    setFieldError("");
  }

  async function handleSubmit(formEvent: FormEvent) {
    formEvent.preventDefault();
    setFieldError("");
    setServerError("");
    setConfirmation("");
    const valid = validate();
    if (valid === null) return;

    setSubmitting(true);
    try {
      await request(`/events/${event.id}/book`, { method: "POST", body: { tickets: valid } });
      setConfirmation(`Booked ${plural(valid, "ticket")}.`);
      setTickets("1");
    } catch (error) {
      setServerError(errorMessage(error));
    } finally {
      setSubmitting(false);
      onSeatsChanged();
    }
  }

  const showTotal = event.price_paise > 0 && wholeCount !== null && wholeCount > 1;

  return (
    <form onSubmit={handleSubmit} noValidate className="mt-auto pt-5">
      <div className="flex items-end justify-between gap-3 border-t border-dashed border-zinc-200 pt-4">
        <div>
          <p className="text-2xl font-extrabold tracking-tight text-zinc-900">
            {formatPrice(event.price_paise)}
          </p>
          <p className="text-xs text-zinc-500">
            {showTotal
              ? `Total ${formatPrice(wholeCount * event.price_paise)}`
              : event.price_paise > 0
                ? "per ticket"
                : "no charge"}
          </p>
        </div>
        <div>
          <label htmlFor={inputId} className="label mb-1 text-right text-[11px] text-zinc-500">
            Tickets
          </label>
          <div className="flex items-center rounded-xl border border-zinc-200 bg-white shadow-xs focus-within:border-indigo-500 focus-within:ring-4 focus-within:ring-indigo-500/15">
            <button
              type="button"
              aria-label="One ticket fewer"
              onClick={() => step(-1)}
              disabled={!bookable || (wholeCount ?? 0) <= 1}
              className="grid size-9 place-items-center rounded-l-xl text-zinc-500 transition hover:bg-zinc-50 hover:text-zinc-900 disabled:opacity-30"
            >
              <Icon name="minus" />
            </button>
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
              className="w-10 [appearance:textfield] bg-transparent text-center text-sm font-bold text-zinc-900 focus:outline-none disabled:text-zinc-400 [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none"
            />
            <button
              type="button"
              aria-label="One ticket more"
              onClick={() => step(1)}
              disabled={!bookable || (wholeCount ?? 0) >= event.available_seats}
              className="grid size-9 place-items-center rounded-r-xl text-zinc-500 transition hover:bg-zinc-50 hover:text-zinc-900 disabled:opacity-30"
            >
              <Icon name="plus" />
            </button>
          </div>
        </div>
      </div>

      <button type="submit" disabled={!bookable || submitting} className="btn-primary mt-4 w-full">
        {submitting && <Spinner />}
        {submitting ? "Booking…" : "Book"}
      </button>

      {fieldError && <p className="field-error">{fieldError}</p>}
      {serverError && (
        <p role="alert" className="mt-3 flex items-start gap-2 text-sm font-medium text-rose-600">
          <Icon name="alert" className="mt-0.5" />
          {serverError}
        </p>
      )}
      {confirmation && (
        <p
          role="status"
          className="mt-3 flex items-center gap-2 rounded-xl bg-emerald-50 px-3 py-2 text-sm font-semibold text-emerald-700"
        >
          <Icon name="check" />
          {confirmation}
        </p>
      )}
    </form>
  );
}
