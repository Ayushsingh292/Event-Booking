import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test } from "vitest";

import {
  ADMIN,
  apiError,
  eventPage,
  jsonResponse,
  makeEvent,
  mockApi,
  renderApp,
  requestsTo,
  signIn,
} from "./test/utils";

beforeEach(() => signIn(ADMIN));

const rock = makeEvent({
  id: "e-rock",
  code: "ROCK-2030",
  name: "Rock Night",
  venue: "NSCI Dome",
  category: "concert",
  starts_at: "2030-06-08T14:00:00Z",
  price_paise: 149_950,
  total_seats: 500,
  available_seats: 420,
});

function api(extra = {}) {
  return mockApi({
    "GET /api/events": () => jsonResponse(200, eventPage([rock])),
    ...extra,
  });
}

async function row(name: string) {
  return within(await screen.findByRole("row", { name: new RegExp(name) }));
}

async function fillEventForm(values: Record<string, string>) {
  for (const [label, value] of Object.entries(values)) {
    const input = screen.getByLabelText(label);
    if (input.tagName === "SELECT") await userEvent.selectOptions(input, value);
    else {
      await userEvent.clear(input);
      await userEvent.type(input, value);
    }
  }
}

describe("adding an event", () => {
  test("sends the event with the time in IST and the price in paise", async () => {
    const fetchMock = api({
      "POST /api/events": (_url: URL, init?: RequestInit) =>
        jsonResponse(201, { ...rock, ...JSON.parse(init?.body as string), id: "e-new" }),
    });
    renderApp("/admin");
    await row("Rock Night");

    await userEvent.click(screen.getByRole("button", { name: "Add event" }));
    await fillEventForm({
      Code: "jazz-2030",
      Name: "Jazz Evening",
      Venue: "Blue Frog",
      Category: "conference",
      "Starts at (IST)": "2030-07-01T19:30",
      "Price (₹)": "999.50",
      "Total seats": "120",
    });
    await userEvent.click(screen.getByRole("button", { name: "Create event" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Created Jazz Evening.");
    const [created] = requestsTo(fetchMock, "POST", "/api/events");
    expect(JSON.parse(created.init?.body as string)).toEqual({
      code: "jazz-2030",
      name: "Jazz Evening",
      venue: "Blue Frog",
      category: "conference",
      starts_at: "2030-07-01T19:30:00+05:30",
      price_paise: 99_950,
      total_seats: 120,
    });
    expect(requestsTo(fetchMock, "GET", "/api/events").length).toBeGreaterThan(1);
  });

  test("missing or invalid fields are flagged without calling the server", async () => {
    const fetchMock = api();
    renderApp("/admin");
    await row("Rock Night");

    await userEvent.click(screen.getByRole("button", { name: "Add event" }));
    await fillEventForm({ Code: "has space", "Total seats": "0" });
    await userEvent.click(screen.getByRole("button", { name: "Create event" }));

    expect(screen.getByText("Use 1–32 letters, digits, - or _")).toBeInTheDocument();
    expect(screen.getByText("Enter a name")).toBeInTheDocument();
    expect(screen.getByText("Choose a start time")).toBeInTheDocument();
    expect(
      screen.getByText("Seats must be a whole number from 1 to 1,000,000"),
    ).toBeInTheDocument();
    expect(requestsTo(fetchMock, "POST", "/api/events")).toHaveLength(0);
  });

  test("a code already in use is shown next to the code field", async () => {
    api({
      "POST /api/events": () =>
        apiError(409, "EVENT_CODE_TAKEN", "Event code ROCK-2030 is already in use"),
    });
    renderApp("/admin");
    await row("Rock Night");

    await userEvent.click(screen.getByRole("button", { name: "Add event" }));
    await fillEventForm({
      Code: "ROCK-2030",
      Name: "Another Rock Night",
      Venue: "Arena",
      "Starts at (IST)": "2030-07-01T19:30",
      "Price (₹)": "500",
      "Total seats": "50",
    });
    await userEvent.click(screen.getByRole("button", { name: "Create event" }));

    expect(await screen.findByText("Event code ROCK-2030 is already in use")).toBeInTheDocument();
    expect(screen.getByLabelText("Code")).toHaveAttribute("aria-invalid", "true");
  });
});

describe("editing an event", () => {
  test("the form starts with the event's details, and saving sends no seat fields", async () => {
    const fetchMock = api({
      "PUT /api/events/e-rock": (_url: URL, init?: RequestInit) =>
        jsonResponse(200, { ...rock, ...JSON.parse(init?.body as string) }),
    });
    renderApp("/admin");

    await userEvent.click((await row("Rock Night")).getByRole("button", { name: "Edit" }));

    expect(screen.getByLabelText("Code")).toHaveValue("ROCK-2030");
    expect(screen.getByLabelText("Starts at (IST)")).toHaveValue("2030-06-08T19:30");
    expect(screen.getByLabelText("Price (₹)")).toHaveValue(1499.5);
    expect(screen.queryByLabelText("Total seats")).toBeNull();

    await fillEventForm({ Name: "Rock Night Reloaded" });
    await userEvent.click(screen.getByRole("button", { name: "Save changes" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Saved Rock Night Reloaded.");
    const [saved] = requestsTo(fetchMock, "PUT", "/api/events/e-rock");
    expect(JSON.parse(saved.init?.body as string)).toEqual({
      code: "ROCK-2030",
      name: "Rock Night Reloaded",
      venue: "NSCI Dome",
      category: "concert",
      starts_at: "2030-06-08T19:30:00+05:30",
      price_paise: 149_950,
    });
  });
});

describe("deleting an event", () => {
  test("asks for confirmation, warning that bookings will be cancelled", async () => {
    const fetchMock = api({ "DELETE /api/events/e-rock": () => jsonResponse(204, null) });
    renderApp("/admin");
    const rockRow = await row("Rock Night");

    await userEvent.click(rockRow.getByRole("button", { name: "Delete" }));
    expect(rockRow.getByText(/confirmed bookings will be cancelled/i)).toBeInTheDocument();
    expect(requestsTo(fetchMock, "DELETE", "/api/events/e-rock")).toHaveLength(0);
    await userEvent.click(rockRow.getByRole("button", { name: "Yes, delete" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Deleted Rock Night.");
    expect(requestsTo(fetchMock, "DELETE", "/api/events/e-rock")).toHaveLength(1);
  });
});

describe("adding seats", () => {
  test("sends the number of seats to add", async () => {
    const fetchMock = api({
      "POST /api/events/e-rock/add-seats": () =>
        jsonResponse(200, { ...rock, total_seats: 550, available_seats: 470 }),
    });
    renderApp("/admin");
    const rockRow = await row("Rock Night");

    await userEvent.type(rockRow.getByLabelText("Seats to add"), "50");
    await userEvent.click(rockRow.getByRole("button", { name: "Add seats" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Added 50 seats to Rock Night.");
    const [added] = requestsTo(fetchMock, "POST", "/api/events/e-rock/add-seats");
    expect(JSON.parse(added.init?.body as string)).toEqual({ seats: 50 });
  });

  test("a non-positive amount is flagged without calling the server", async () => {
    const fetchMock = api();
    renderApp("/admin");
    const rockRow = await row("Rock Night");

    await userEvent.type(rockRow.getByLabelText("Seats to add"), "0");
    await userEvent.click(rockRow.getByRole("button", { name: "Add seats" }));

    expect(rockRow.getByText("Enter at least 1 seat")).toBeInTheDocument();
    expect(requestsTo(fetchMock, "POST", "/api/events/e-rock/add-seats")).toHaveLength(0);
  });
});
