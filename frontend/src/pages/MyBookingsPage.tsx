import { useId, useState } from "react";
import { Link } from "react-router";

import { errorMessage } from "../api";
import { useAuth } from "../auth";
import { EmptyState, FormAlert, Spinner } from "../components/FormParts";
import Icon from "../components/Icon";
import { dayAndMonth, formatDateTime, formatPrice, hasStarted, plural } from "../format";
import type { Booking } from "../types";
import { useApiData } from "../useApiData";

export default function MyBookingsPage() {
  const {
    data: bookings,
    setData,
    error: loadError,
    reload,
  } = useApiData<Booking[]>("/bookings/me");

  function replace(updated: Booking) {
    setData((list) => list?.map((item) => (item.id === updated.id ? updated : item)) ?? null);
  }

  const upcoming =
    bookings?.filter((item) => item.status === "confirmed" && !hasStarted(item.event.starts_at)) ??
    [];
  const ticketsHeld = upcoming.reduce((sum, item) => sum + item.tickets, 0);

  return (
    <section className="pt-10">
      <div className="flex flex-wrap items-end justify-between gap-6">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-zinc-900">My bookings</h1>
          <p className="mt-1.5 text-sm text-zinc-500">
            Your tickets, newest first. You can cancel any booking until its event starts.
          </p>
        </div>
        {bookings && bookings.length > 0 && (
          <dl className="flex gap-3">
            <Stat label="Upcoming" value={upcoming.length} />
            <Stat label="Tickets held" value={ticketsHeld} />
          </dl>
        )}
      </div>

      <div className="mt-8 mb-4 empty:hidden">
        <FormAlert>{loadError}</FormAlert>
      </div>

      {!bookings && !loadError && (
        <p className="flex items-center gap-2 text-sm text-zinc-500">
          <Spinner /> Loading your bookings…
        </p>
      )}

      {bookings && bookings.length === 0 && (
        <div className="mt-8">
          <EmptyState title="You have no bookings yet.">
            <Link to="/" className="btn-primary mt-4">
              Browse events
            </Link>
          </EmptyState>
        </div>
      )}

      {bookings && bookings.length > 0 && (
        <ul className="mt-8 space-y-4">
          {bookings.map((booking) => (
            <li key={booking.id}>
              <BookingCard booking={booking} onCancelled={replace} onRefused={reload} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="card min-w-28 px-4 py-3">
      <dt className="text-xs font-semibold text-zinc-500">{label}</dt>
      <dd className="mt-0.5 text-2xl font-extrabold tracking-tight text-zinc-900">{value}</dd>
    </div>
  );
}

function StatusBadge({ booking }: { booking: Booking }) {
  if (booking.status === "confirmed") {
    return (
      <Badge className="bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200">Confirmed</Badge>
    );
  }
  if (booking.cancellation_reason === "event_cancelled") {
    return <Badge className="bg-rose-50 text-rose-700 ring-1 ring-rose-200">Event cancelled</Badge>;
  }
  return <Badge className="bg-zinc-100 text-zinc-600 ring-1 ring-zinc-200">Cancelled by you</Badge>;
}

function Badge({ className, children }: { className: string; children: string }) {
  return (
    <span className={`badge ${className}`}>
      <span aria-hidden="true" className="size-1.5 rounded-full bg-current" />
      {children}
    </span>
  );
}

type CardProps = {
  booking: Booking;
  onCancelled: (booking: Booking) => void;
  /** The server refused: reload, since the booking or event changed elsewhere. */
  onRefused: () => void;
};

function BookingCard({ booking, onCancelled, onRefused }: CardProps) {
  const { request } = useAuth();
  const headingId = useId();
  const [confirming, setConfirming] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [error, setError] = useState("");

  const started = hasStarted(booking.event.starts_at);
  const cancellable = booking.status === "confirmed" && !started;
  const live = booking.status === "confirmed";
  const unitPrice = formatPrice(booking.unit_price_paise);
  const { day, month } = dayAndMonth(booking.event.starts_at);

  async function cancel() {
    setCancelling(true);
    setError("");
    try {
      onCancelled(await request<Booking>(`/bookings/${booking.id}/cancel`, { method: "POST" }));
    } catch (failure) {
      setError(errorMessage(failure));
      onRefused();
    } finally {
      setCancelling(false);
      setConfirming(false);
    }
  }

  return (
    <article aria-labelledby={headingId} className="card flex overflow-hidden">
      <div
        aria-hidden="true"
        className={`relative hidden w-28 shrink-0 flex-col items-center justify-center border-r-2 border-dashed border-white/40 text-white sm:flex ${
          live && !started
            ? "bg-gradient-to-br from-indigo-500 to-violet-600"
            : "bg-gradient-to-br from-zinc-300 to-zinc-400"
        }`}
      >
        <span className="text-xs font-bold tracking-widest uppercase opacity-90">{month}</span>
        <span className="text-4xl leading-none font-extrabold">{day}</span>
        <span className="mt-2 flex items-center gap-1 text-xs font-semibold opacity-90">
          <Icon name="ticket" className="size-3.5" />× {booking.tickets}
        </span>
        <span className="absolute -top-2.5 -right-2.5 size-5 rounded-full bg-zinc-50" />
        <span className="absolute -right-2.5 -bottom-2.5 size-5 rounded-full bg-zinc-50" />
      </div>

      <div className={`min-w-0 flex-1 p-5 sm:p-6 ${live ? "" : "opacity-75"}`}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 id={headingId} className="text-lg font-bold tracking-tight text-zinc-900">
                {booking.event.name}
              </h2>
              <span className="rounded-md bg-zinc-100 px-1.5 py-0.5 font-mono text-[11px] font-medium text-zinc-500">
                {booking.event.code}
              </span>
            </div>
            <p className="mt-2 flex items-center gap-2 text-sm text-zinc-600">
              <Icon name="pin" className="size-4 text-zinc-400" />
              {booking.event.venue}
            </p>
            <p className="mt-1 flex items-center gap-2 text-sm text-zinc-600">
              <Icon name="clock" className="size-4 text-zinc-400" />
              {formatDateTime(booking.event.starts_at)}
            </p>
          </div>
          <StatusBadge booking={booking} />
        </div>

        <div className="mt-5 flex flex-wrap items-end justify-between gap-4 border-t border-dashed border-zinc-200 pt-4">
          <div>
            <p className="text-sm text-zinc-600">
              {booking.unit_price_paise === 0
                ? plural(booking.tickets, "ticket")
                : `${plural(booking.tickets, "ticket")} × ${unitPrice}`}
            </p>
            <p className="text-xl font-extrabold tracking-tight text-zinc-900">
              {formatPrice(booking.total_price_paise)}
            </p>
            <p className="mt-0.5 text-xs text-zinc-400">Booked {formatDateTime(booking.created_at)}</p>
          </div>

          {booking.status === "confirmed" && started && (
            <span className="badge bg-zinc-100 text-zinc-500">Event started</span>
          )}

          {cancellable && !confirming && (
            <button type="button" onClick={() => setConfirming(true)} className="btn-danger-ghost">
              Cancel
            </button>
          )}

          {cancellable && confirming && (
            <div className="flex flex-wrap items-center gap-2 rounded-xl bg-rose-50 p-2 pl-3 ring-1 ring-rose-100">
              <span className="text-sm font-medium text-rose-800">Cancel this booking?</span>
              <button type="button" onClick={cancel} disabled={cancelling} className="btn-danger btn-sm">
                {cancelling && <Spinner className="size-3" />}
                {cancelling ? "Cancelling…" : "Yes, cancel"}
              </button>
              <button
                type="button"
                onClick={() => setConfirming(false)}
                disabled={cancelling}
                className="btn-secondary btn-sm"
              >
                Keep booking
              </button>
            </div>
          )}
        </div>

        {error && (
          <p role="alert" className="mt-3 flex items-start gap-2 text-sm font-medium text-rose-600">
            <Icon name="alert" className="mt-0.5" />
            {error}
          </p>
        )}
      </div>
    </article>
  );
}
