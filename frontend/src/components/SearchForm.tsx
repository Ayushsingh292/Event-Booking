import { useId, useState, type FormEvent } from "react";

import { CATEGORIES } from "../types";
import Icon from "./Icon";

/** Filters ready for the search API: only filled-in fields, prices in paise. */
export type SearchFilters = Record<string, string>;

type Fields = {
  name: string;
  venue: string;
  category: string;
  dateFrom: string;
  dateTo: string;
  minPrice: string;
  maxPrice: string;
};

type Errors = Partial<Record<keyof Fields, string>>;

const EMPTY: Fields = {
  name: "",
  venue: "",
  category: "",
  dateFrom: "",
  dateTo: "",
  minPrice: "",
  maxPrice: "",
};

function validate(fields: Fields): Errors {
  const errors: Errors = {};
  for (const key of ["minPrice", "maxPrice"] as const) {
    const value = fields[key].trim();
    if (value && !(Number(value) >= 0)) errors[key] = "Prices cannot be negative";
  }
  const min = Number(fields.minPrice);
  const max = Number(fields.maxPrice);
  if (!errors.minPrice && !errors.maxPrice && fields.minPrice && fields.maxPrice && max < min) {
    errors.maxPrice = "Max price must not be less than min price";
  }
  // ISO dates (YYYY-MM-DD) compare correctly as strings.
  if (fields.dateFrom && fields.dateTo && fields.dateTo < fields.dateFrom) {
    errors.dateTo = "End date must not be before start date";
  }
  return errors;
}

function toFilters(fields: Fields): SearchFilters {
  const rupeesToPaise = (rupees: string) => String(Math.round(Number(rupees) * 100));
  const filters: SearchFilters = {};
  if (fields.name.trim()) filters.name = fields.name.trim();
  if (fields.venue.trim()) filters.venue = fields.venue.trim();
  if (fields.category) filters.category = fields.category;
  if (fields.dateFrom) filters.date_from = fields.dateFrom;
  if (fields.dateTo) filters.date_to = fields.dateTo;
  if (fields.minPrice.trim()) filters.min_price = rupeesToPaise(fields.minPrice);
  if (fields.maxPrice.trim()) filters.max_price = rupeesToPaise(fields.maxPrice);
  return filters;
}

type Props = { onSearch: (filters: SearchFilters) => void };

export default function SearchForm({ onSearch }: Props) {
  const id = useId();
  const [fields, setFields] = useState<Fields>(EMPTY);
  const [errors, setErrors] = useState<Errors>({});

  function update(key: keyof Fields, value: string) {
    setFields((current) => ({ ...current, [key]: value }));
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const found = validate(fields);
    setErrors(found);
    if (Object.keys(found).length === 0) onSearch(toFilters(fields));
  }

  function handleClear() {
    setFields(EMPTY);
    setErrors({});
    onSearch({});
  }

  const field = (key: keyof Fields, label: string, type = "text", extra = {}) => (
    <div>
      <label htmlFor={`${id}-${key}`} className="label mb-1.5">
        {label}
      </label>
      <input
        id={`${id}-${key}`}
        type={type}
        value={fields[key]}
        onChange={(event) => update(key, event.target.value)}
        aria-invalid={errors[key] ? true : undefined}
        className="input"
        {...extra}
      />
      {errors[key] && <p className="field-error">{errors[key]}</p>}
    </div>
  );

  return (
    <form
      role="search"
      onSubmit={handleSubmit}
      noValidate
      className="card p-5 shadow-[0_24px_48px_-24px_rgb(24_24_27/0.25)] sm:p-6"
    >
      <div className="grid gap-4 md:grid-cols-[1.4fr_1.2fr_1fr]">
        <div>
          <label htmlFor={`${id}-name`} className="label mb-1.5">
            Name
          </label>
          <div className="relative">
            <Icon
              name="search"
              className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-zinc-400"
            />
            <input
              id={`${id}-name`}
              value={fields.name}
              onChange={(event) => update("name", event.target.value)}
              placeholder="Artist, show or conference"
              className="input pl-10"
            />
          </div>
        </div>
        {field("venue", "Venue", "text", { placeholder: "City or venue" })}
        <div>
          <label htmlFor={`${id}-category`} className="label mb-1.5">
            Category
          </label>
          <select
            id={`${id}-category`}
            value={fields.category}
            onChange={(event) => update("category", event.target.value)}
            className="input capitalize"
          >
            <option value="">Any category</option>
            {CATEGORIES.map((category) => (
              <option key={category} value={category}>
                {category}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-4 lg:grid-cols-[1fr_1fr_1fr_1fr_auto]">
        {field("minPrice", "Min price (₹)", "number", { min: 0, step: "any", placeholder: "0" })}
        {field("maxPrice", "Max price (₹)", "number", { min: 0, step: "any", placeholder: "Any" })}
        {field("dateFrom", "From", "date")}
        {field("dateTo", "To", "date")}
        <div className="col-span-2 flex items-end gap-2 lg:col-span-1">
          <button type="submit" className="btn-primary flex-1 lg:flex-none">
            <Icon name="search" />
            Search
          </button>
          <button type="button" onClick={handleClear} className="btn-secondary">
            Clear
          </button>
        </div>
      </div>
      <p className="mt-4 flex items-center gap-1.5 text-xs text-zinc-500">
        <Icon name="calendar" className="size-3.5" />A From date in the past also shows events that
        have already happened.
      </p>
    </form>
  );
}
