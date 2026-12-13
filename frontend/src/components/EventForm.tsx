import { useId, useState, type FormEvent } from "react";

import { ApiError, errorMessage } from "../api";
import { useAuth } from "../auth";
import { fromIstInput, toIstInput } from "../format";
import { CATEGORIES, type EventItem } from "../types";
import { FormAlert, Spinner } from "./FormParts";
import Icon from "./Icon";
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
      className="card mb-8 overflow-hidden"
    >
      <div className="flex items-center gap-3 border-b border-zinc-100 bg-gradient-to-r from-indigo-50 via-white to-white px-6 py-4">
        <span className="grid size-9 place-items-center rounded-xl bg-indigo-600 text-white shadow-sm shadow-indigo-600/30">
          <Icon name={creating ? "plus" : "edit"} />
        </span>
        <div>
          <h2 className="font-bold tracking-tight text-zinc-900">
            {creating ? "New event" : `Edit ${event.name}`}
          </h2>
          <p className="text-xs text-zinc-500">
            {creating ? "Publish a new event for people to book." : "Update the event's details."}
          </p>
        </div>
      </div>
      <div className="space-y-5 p-6">
        <FormAlert>{formError}</FormAlert>
        <div className="grid gap-5 sm:grid-cols-2">
          <TextField label="Code" {...input("code")} />
          <TextField label="Name" {...input("name")} />
          <TextField label="Venue" {...input("venue")} />
          <div>
            <label htmlFor={categoryId} className="label mb-1.5">
              Category
            </label>
            <select
              id={categoryId}
              value={fields.category}
              onChange={input("category").onChange}
              className="input capitalize"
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
          <p className="flex items-center gap-2 text-xs text-zinc-500">
            <Icon name="seat" className="size-3.5" />
            Seats can't be edited here; use Add seats in the table.
          </p>
        )}
      </div>
      <div className="flex justify-end gap-2 border-t border-zinc-100 bg-zinc-50/70 px-6 py-4">
        <button type="button" onClick={onCancel} className="btn-secondary">
          Cancel
        </button>
        <button type="submit" disabled={submitting} className="btn-primary">
          {submitting && <Spinner />}
          {submitting ? "Saving…" : creating ? "Create event" : "Save changes"}
        </button>
      </div>
    </form>
  );
}
