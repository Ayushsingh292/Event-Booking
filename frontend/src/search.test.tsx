import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test } from "vitest";

import {
  USER,
  eventPage,
  jsonResponse,
  makeEvent,
  mockApi,
  renderApp,
  requestsTo,
  signIn,
} from "./test/utils";

beforeEach(() => signIn(USER));

function api(searchResults = [makeEvent({ name: "Found Show" })]) {
  return mockApi({
    "GET /api/events": (url) => {
      const page = Number(url.searchParams.get("page"));
      return jsonResponse(
        200,
        eventPage([makeEvent({ name: `Listed Show p${page}` })], { total: 30, page }),
      );
    },
    "GET /api/events/search": () => jsonResponse(200, eventPage(searchResults)),
  });
}

async function openSearch() {
  renderApp("/");
  await screen.findByRole("heading", { name: "Listed Show p1" });
}

test("searching sends every filter, with rupees converted to paise", async () => {
  const fetchMock = api();
  await openSearch();

  await userEvent.type(screen.getByLabelText("Name"), "rock");
  await userEvent.type(screen.getByLabelText("Venue"), "mumbai");
  await userEvent.selectOptions(screen.getByLabelText("Category"), "concert");
  await userEvent.type(screen.getByLabelText("From"), "2030-06-01");
  await userEvent.type(screen.getByLabelText("To"), "2030-06-30");
  await userEvent.type(screen.getByLabelText("Min price (₹)"), "100");
  await userEvent.type(screen.getByLabelText("Max price (₹)"), "1499.50");
  await userEvent.click(screen.getByRole("button", { name: "Search" }));

  expect(await screen.findByRole("heading", { name: "Found Show" })).toBeInTheDocument();
  const [search] = requestsTo(fetchMock, "GET", "/api/events/search");
  expect(Object.fromEntries(search.url.searchParams)).toEqual({
    name: "rock",
    venue: "mumbai",
    category: "concert",
    date_from: "2030-06-01",
    date_to: "2030-06-30",
    min_price: "10000",
    max_price: "149950",
    page: "1",
    page_size: "12",
  });
});

test("only the filters that are filled in are sent", async () => {
  const fetchMock = api();
  await openSearch();

  await userEvent.type(screen.getByLabelText("Name"), "  jazz  ");
  await userEvent.click(screen.getByRole("button", { name: "Search" }));

  await screen.findByRole("heading", { name: "Found Show" });
  const [search] = requestsTo(fetchMock, "GET", "/api/events/search");
  expect(Object.fromEntries(search.url.searchParams)).toEqual({
    name: "jazz",
    page: "1",
    page_size: "12",
  });
});

test("a new search starts from the first page", async () => {
  const fetchMock = api();
  await openSearch();
  await userEvent.click(screen.getByRole("button", { name: "Next" }));
  await screen.findByRole("heading", { name: "Listed Show p2" });

  await userEvent.type(screen.getByLabelText("Name"), "rock");
  await userEvent.click(screen.getByRole("button", { name: "Search" }));

  await screen.findByRole("heading", { name: "Found Show" });
  const [search] = requestsTo(fetchMock, "GET", "/api/events/search");
  expect(search.url.searchParams.get("page")).toBe("1");
});

test("no results gets its own message", async () => {
  api([]);
  await openSearch();

  await userEvent.type(screen.getByLabelText("Name"), "nothing");
  await userEvent.click(screen.getByRole("button", { name: "Search" }));

  expect(await screen.findByText("No events match your search.")).toBeInTheDocument();
});

test("clearing the filters returns to the full list", async () => {
  const fetchMock = api();
  await openSearch();
  await userEvent.type(screen.getByLabelText("Name"), "rock");
  await userEvent.click(screen.getByRole("button", { name: "Search" }));
  await screen.findByRole("heading", { name: "Found Show" });

  await userEvent.click(screen.getByRole("button", { name: "Clear" }));

  expect(await screen.findByRole("heading", { name: "Listed Show p1" })).toBeInTheDocument();
  expect(screen.getByLabelText("Name")).toHaveValue("");
  expect(requestsTo(fetchMock, "GET", "/api/events/search")).toHaveLength(1);
});

test.each([
  [
    { "Min price (₹)": "500", "Max price (₹)": "100" },
    "Max price must not be less than min price",
  ],
  [{ From: "2030-06-10", To: "2030-06-01" }, "End date must not be before start date"],
  [{ "Min price (₹)": "-5" }, "Prices cannot be negative"],
])("invalid filters %j are explained without searching", async (fields, message) => {
  const fetchMock = api();
  await openSearch();

  for (const [label, value] of Object.entries(fields)) {
    await userEvent.type(screen.getByLabelText(label), value);
  }
  await userEvent.click(screen.getByRole("button", { name: "Search" }));

  expect(screen.getByText(message)).toBeInTheDocument();
  await waitFor(() => expect(requestsTo(fetchMock, "GET", "/api/events/search")).toHaveLength(0));
});
