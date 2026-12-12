import { useId, useState, type FormEvent } from "react";

import { ApiError, errorMessage } from "../api";
import { useAuth } from "../auth";
import { fromIstInput, toIstInput } from "../format";
import { CATEGORIES, type EventItem } from "../types";
import { FormAlert } from "./FormParts";
import TextField from "./TextField";

// The same limits the API enforces, checked first to save a round trip.
const CODE_PATTERN = /^[A-Za-z0-9_-]{1,32}$/;
const MAX_TEXT = 200;
const MAX_PRICE_RUPEES = 10_000_000;
const MAX_SEATS = 1_000_000;

type Fields = {
  code: string;
  name: string;
  venue: string;
  category: string;
  startsAt: string;
  price: string;
  totalSeats: string;
};
type Errors = Partial<Record<keyof Fields, string>>;

/** API field names (from 422 details) mapped to this form's fields. */
const API_FIELDS: Record<string, keyof Fields> = {
  code: "code",
  name: "name",
  venue: "venue",
  category: "category",
  starts_at: "startsAt",
  price_paise: "price",
  total_seats: "totalSeats",
};

function initialFields(event?: EventItem): Fields {
  if (!event) {
    return {
      code: "",
      name: "",
      venue: "",
      category: "concert",
      startsAt: "",
      price: "",
      totalSeats: "",
    };
  }
  return {
    code: event.code,
    name: event.name,
    venue: event.venue,
    category: event.category,
    startsAt: toIstInput(event.starts_at),
    price: String(event.price_paise / 100),
    totalSeats: String(event.total_seats),
  };
}

function validate(fields: Fields, creating: boolean): Errors {
  const errors: Errors = {};
  if (!CODE_PATTERN.test(fields.code.trim())) errors.code = "Use 1–32 letters, digits, - or _";
  for (const [key, label] of [
    ["name", "name"],
    ["venue", "venue"],
  ] as const) {
    const value = fields[key].trim();
    if (!value) errors[key] = `Enter a ${label}`;
    else if (value.length > MAX_TEXT) {
      errors[key] = `Keep the ${label} under ${MAX_TEXT} characters`;
    }
  }
  if (!fields.startsAt) errors.startsAt = "Choose a start time";
  else if (new Date(fromIstInput(fields.startsAt)).getTime() <= Date.now()) {
    errors.startsAt = "The start time must be in the future";
  }
  const price = Number(fields.price);
  if (fields.price.trim() === "") errors.price = "Enter a price (0 for a free event)";
  else if (!(price >= 0) || price > MAX_PRICE_RUPEES) {
    errors.price = "Enter a price from ₹0 to ₹1,00,00,000";
  }
  if (creating) {
    const seats = Number(fields.totalSeats);
    if (!/^\d+$/.test(fields.totalSeats.trim()) || seats < 1 || seats > MAX_SEATS) {
      errors.totalSeats = "Seats must be a whole number from 1 to 1,000,000";
    }
  }
  return errors;
}

function toPayload(fields: Fields, creating: boolean) {
  return {
    code: fields.code.trim(),
    name: fields.name.trim(),
    venue: fields.venue.trim(),
    category: fields.category,
    starts_at: fromIstInput(fields.startsAt),
    price_paise: Math.round(Number(fields.price) * 100),
    ...(creating ? { total_seats: Number(fields.totalSeats) } : {}),
  };
}

/** Where a server error belongs: next to one field, or above the form. */
function placeServerError(error: unknown): { fields: Errors; form: string } {
  const fields: Errors = {};
  if (error instanceof ApiError) {
    if (error.code === "EVENT_CODE_TAKEN") return { fields: { code: error.message }, form: "" };
    if (error.code === "START_TIME_NOT_IN_FUTURE") {
      return { fields: { startsAt: error.message }, form: "" };
    }
    for (const { field, message } of error.details) {
      const key = API_FIELDS[field];
      if (key) fields[key] = message;
    }
  }
  if (Object.keys(fields).length > 0) return { fields, form: "" };
  return { fields, form: errorMessage(error) };
}

type Props = {
  /** The event to edit; omitted to create a new one. */
  event?: EventItem;
  onSaved: (event: EventItem) => void;
  onCancel: () => void;
};

export default function EventForm({ event, onSaved, onCancel }: Props) {
  const { request } = useAuth();
  const creating = !event;
  const categoryId = useId();
  const [fields, setFields] = useState<Fields>(() => initialFields(event));
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  function input(key: keyof Fields) {
    return {
      value: fields[key],
      error: errors[key],
      onChange: (changeEvent: { target: { value: string } }) =>
        setFields((current) => ({ ...current, [key]: changeEvent.target.value })),
    };
  }

  async function handleSubmit(submitEvent: FormEvent) {
    submitEvent.preventDefault();
    const found = validate(fields, creating);
    setErrors(found);
    setFormError("");
    if (Object.keys(found).length > 0) return;

    setSubmitting(true);
    try {
      const saved = await request<EventItem>(creating ? "/events" : `/events/${event.id}`, {
        method: creating ? "POST" : "PUT",
        body: toPayload(fields, creating),
      });
      onSaved(saved);
    } catch (error) {
      const placed = placeServerError(error);
      setErrors(placed.fields);
      setFormError(placed.form);
      setSubmitting(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      noValidate
      aria-label={creating ? "New event" : `Edit ${event.name}`}
      className="mb-8 space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
    >
      <h2 className="text-lg font-semibold">{creating ? "New event" : `Edit ${event.name}`}</h2>
      <FormAlert>{formError}</FormAlert>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Code" {...input("code")} />
        <TextField label="Name" {...input("name")} />
        <TextField label="Venue" {...input("venue")} />
        <div className="space-y-1">
          <label htmlFor={categoryId} className="block text-sm font-medium">
            Category
          </label>
          <select
            id={categoryId}
            value={fields.category}
            onChange={input("category").onChange}
            className="block w-full rounded-md border border-slate-300 bg-white px-3 py-2 capitalize"
          >
            {CATEGORIES.map((category) => (
              <option key={category} value={category}>
                {category}
              </option>
            ))}
          </select>
        </div>
        <TextField label="Starts at (IST)" type="datetime-local" {...input("startsAt")} />
        <TextField label="Price (₹)" type="number" min={0} step="any" {...input("price")} />
        {creating && (
          <TextField label="Total seats" type="number" min={1} step={1} {...input("totalSeats")} />
        )}
      </div>
      {!creating && (
        <p className="text-sm text-slate-500">
          Seats can't be edited here; use Add seats in the table.
        </p>
      )}
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={submitting}
          className="rounded-md bg-indigo-600 px-4 py-2 font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {submitting ? "Saving…" : creating ? "Create event" : "Save changes"}
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="rounded-md border border-slate-300 px-4 py-2 hover:bg-slate-100"
        >
          Cancel
        </button>
      </div>
    </form>
  );
}
