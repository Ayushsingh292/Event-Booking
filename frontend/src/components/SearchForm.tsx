import { useId, useState, type FormEvent } from "react";

import { CATEGORIES } from "../types";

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
      <label htmlFor={`${id}-${key}`} className="block text-xs font-medium text-slate-600">
        {label}
      </label>
      <input
        id={`${id}-${key}`}
        type={type}
        value={fields[key]}
        onChange={(event) => update(key, event.target.value)}
        aria-invalid={errors[key] ? true : undefined}
        className="mt-1 block w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-sm aria-invalid:border-red-500"
        {...extra}
      />
      {errors[key] && <p className="mt-1 text-xs text-red-600">{errors[key]}</p>}
    </div>
  );

  return (
    <form
      role="search"
      onSubmit={handleSubmit}
      noValidate
      className="mb-8 rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
    >
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {field("name", "Name")}
        {field("venue", "Venue")}
        <div>
          <label htmlFor={`${id}-category`} className="block text-xs font-medium text-slate-600">
            Category
          </label>
          <select
            id={`${id}-category`}
            value={fields.category}
            onChange={(event) => update("category", event.target.value)}
            className="mt-1 block w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm capitalize"
          >
            <option value="">Any category</option>
            {CATEGORIES.map((category) => (
              <option key={category} value={category}>
                {category}
              </option>
            ))}
          </select>
        </div>
        <div className="grid grid-cols-2 gap-2">
          {field("minPrice", "Min price (₹)", "number", { min: 0, step: "any" })}
          {field("maxPrice", "Max price (₹)", "number", { min: 0, step: "any" })}
        </div>
        {field("dateFrom", "From", "date")}
        {field("dateTo", "To", "date")}
        <div className="flex items-end gap-2 sm:col-span-2">
          <button
            type="submit"
            className="rounded-md bg-indigo-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-indigo-700"
          >
            Search
          </button>
          <button
            type="button"
            onClick={handleClear}
            className="rounded-md border border-slate-300 px-4 py-1.5 text-sm hover:bg-slate-100"
          >
            Clear
          </button>
          <p className="ml-auto self-center text-xs text-slate-500">
            A From date in the past also shows events that have already happened.
          </p>
        </div>
      </div>
    </form>
  );
}
