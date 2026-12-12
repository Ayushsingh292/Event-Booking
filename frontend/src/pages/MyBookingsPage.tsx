import { useCallback, useEffect, useId, useState } from "react";
import { Link } from "react-router";

import { errorMessage } from "../api";
import { useAuth } from "../auth";
import { formatDateTime, formatPrice, hasStarted, plural } from "../format";
import type { Booking } from "../types";

export default function MyBookingsPage() {
  const { request } = useAuth();
  const [bookings, setBookings] = useState<Booking[] | null>(null);
  const [loadError, setLoadError] = useState("");
  const [reloads, setReloads] = useState(0);

  const reload = useCallback(() => setReloads((count) => count + 1), []);

  useEffect(() => {
    let current = true;
    request<Booking[]>("/bookings/me")
      .then((result) => {
        if (!current) return;
        setBookings(result);
        setLoadError("");
      })
      .catch((error) => {
        if (current) setLoadError(errorMessage(error));
      });
    return () => {
      current = false;
    };
  }, [reloads, request]);

  function replace(updated: Booking) {
    setBookings((list) => list?.map((item) => (item.id === updated.id ? updated : item)) ?? null);
  }

  return (
    <section>
      <h1 className="mb-6 text-2xl font-semibold">My bookings</h1>

      {loadError && (
        <p role="alert" className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
          {loadError}
        </p>
      )}

      {!bookings && !loadError && <p className="text-slate-600">Loading your bookings…</p>}

      {bookings && bookings.length === 0 && (
        <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center">
          <p className="text-slate-600">You have no bookings yet.</p>
          <Link to="/" className="mt-2 inline-block font-medium text-indigo-700 hover:underline">
            Browse events
          </Link>
        </div>
      )}

      {bookings && bookings.length > 0 && (
        <ul className="space-y-4">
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

function StatusBadge({ booking }: { booking: Booking }) {
  if (booking.status === "confirmed") {
    return <Badge className="bg-emerald-100 text-emerald-800">Confirmed</Badge>;
  }
  if (booking.cancellation_reason === "event_cancelled") {
    return <Badge className="bg-red-100 text-red-800">Event cancelled</Badge>;
  }
  return <Badge className="bg-slate-200 text-slate-700">Cancelled by you</Badge>;
}

function Badge({ className, children }: { className: string; children: string }) {
  return (
    <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${className}`}>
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
  const unitPrice = formatPrice(booking.unit_price_paise);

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
    <article
      aria-labelledby={headingId}
      className={`rounded-xl border border-slate-200 bg-white p-5 shadow-sm ${
        booking.status === "cancelled" ? "opacity-80" : ""
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 id={headingId} className="text-lg font-semibold">
              {booking.event.name}
            </h2>
            <span className="font-mono text-xs text-slate-500">{booking.event.code}</span>
          </div>
          <p className="mt-1 text-sm text-slate-600">{booking.event.venue}</p>
          <p className="text-sm text-slate-600">{formatDateTime(booking.event.starts_at)}</p>
        </div>
        <StatusBadge booking={booking} />
      </div>

      <div className="mt-4 flex flex-wrap items-end justify-between gap-3 border-t border-slate-100 pt-4">
        <div className="text-sm text-slate-600">
          <p>
            {booking.unit_price_paise === 0
              ? `${plural(booking.tickets, "ticket")} · Free`
              : `${plural(booking.tickets, "ticket")} × ${unitPrice}`}
          </p>
          <p className="text-base font-semibold text-slate-900">
            {formatPrice(booking.total_price_paise)}
          </p>
          <p className="text-xs text-slate-500">Booked {formatDateTime(booking.created_at)}</p>
        </div>

        {booking.status === "confirmed" && started && (
          <span className="text-sm text-slate-500">Event started</span>
        )}

        {cancellable && !confirming && (
          <button
            type="button"
            onClick={() => setConfirming(true)}
            className="rounded-md border border-red-300 px-3 py-1.5 text-sm font-medium text-red-700 hover:bg-red-50"
          >
            Cancel
          </button>
        )}

        {cancellable && confirming && (
          <div className="flex items-center gap-2">
            <span className="text-sm text-slate-700">Cancel this booking?</span>
            <button
              type="button"
              onClick={cancel}
              disabled={cancelling}
              className="rounded-md bg-red-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {cancelling ? "Cancelling…" : "Yes, cancel"}
            </button>
            <button
              type="button"
              onClick={() => setConfirming(false)}
              disabled={cancelling}
              className="rounded-md border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-100 disabled:opacity-60"
            >
              Keep booking
            </button>
          </div>
        )}
      </div>

      {error && (
        <p role="alert" className="mt-3 text-sm text-red-600">
          {error}
        </p>
      )}
    </article>
  );
}
