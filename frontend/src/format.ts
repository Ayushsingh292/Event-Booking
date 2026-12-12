/** Display helpers. The app shows every time in India Standard Time. */

const dateTimeFormat = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  weekday: "short",
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "numeric",
  minute: "2-digit",
});

/** e.g. "Sat, 8 Jun 2030 · 7:30 pm IST", assembled from parts so ICU punctuation can't vary. */
export function formatDateTime(iso: string): string {
  const part: Record<string, string> = {};
  for (const { type, value } of dateTimeFormat.formatToParts(new Date(iso))) part[type] = value;
  const time = `${part.hour}:${part.minute} ${part.dayPeriod.toLowerCase()}`;
  return `${part.weekday}, ${part.day} ${part.month} ${part.year} · ${time} IST`;
}

/** Prices are integer paise; whole rupees are shown without decimals. */
export function formatPrice(paise: number): string {
  if (paise === 0) return "Free";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: paise % 100 === 0 ? 0 : 2,
    maximumFractionDigits: 2,
  }).format(paise / 100);
}

export function plural(count: number, noun: string): string {
  return `${count} ${noun}${count === 1 ? "" : "s"}`;
}

export function seatsLeft(count: number): string {
  return `${plural(count, "seat")} left`;
}

export function hasStarted(iso: string, now = Date.now()): boolean {
  return new Date(iso).getTime() <= now;
}
