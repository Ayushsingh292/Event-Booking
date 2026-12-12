import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test } from "vitest";

import {
  USER,
  apiError,
  eventPage,
  jsonResponse,
  makeEvent,
  mockApi,
  renderApp,
  requestsTo,
  signIn,
} from "./test/utils";

beforeEach(() => signIn(USER));

function card(name: string) {
  return within(screen.getByRole("article", { name }));
}

async function findCard(name: string) {
  return within(await screen.findByRole("article", { name }));
}

describe("listing upcoming events", () => {
  test("shows each event's details, with times in IST and prices in rupees", async () => {
    const event = makeEvent({
      name: "Rock Night",
      code: "ROCK-2030",
      venue: "Phoenix Arena, Mumbai",
      category: "concert",
      starts_at: "2030-06-08T14:00:00Z",
      price_paise: 149_900,
      available_seats: 42,
    });
    const fetchMock = mockApi({ "GET /api/events": () => jsonResponse(200, eventPage([event])) });

    renderApp("/");

    const rock = await findCard("Rock Night");
    expect(rock.getByText("ROCK-2030")).toBeInTheDocument();
    expect(rock.getByText("Phoenix Arena, Mumbai")).toBeInTheDocument();
    expect(rock.getByText(/concert/i)).toBeInTheDocument();
    expect(rock.getByText(/8 Jun 2030/)).toBeInTheDocument();
    expect(rock.getByText(/7:30\s?pm/i)).toBeInTheDocument();
    expect(rock.getByText("₹1,499")).toBeInTheDocument();
    expect(rock.getByText("42 seats left")).toBeInTheDocument();
    const [request] = requestsTo(fetchMock, "GET", "/api/events");
    expect(request.url.searchParams.get("page")).toBe("1");
    expect(request.url.searchParams.get("page_size")).toBe("12");
    expect(new Headers(request.init?.headers).get("Authorization")).toMatch(/^Bearer /);
  });

  test("a free event says so", async () => {
    mockApi({
      "GET /api/events": () =>
        jsonResponse(200, eventPage([makeEvent({ name: "Open Mic", price_paise: 0 })])),
    });

    renderApp("/");

    expect((await findCard("Open Mic")).getByText("Free")).toBeInTheDocument();
  });

  test("an empty list explains that nothing is on", async () => {
    mockApi({ "GET /api/events": () => jsonResponse(200, eventPage([])) });

    renderApp("/");

    expect(await screen.findByText("No upcoming events right now.")).toBeInTheDocument();
  });

  test("a failed load shows the error", async () => {
    mockApi({ "GET /api/events": () => apiError(500, "SERVER_ERROR", "Something broke") });

    renderApp("/");

    expect(await screen.findByRole("alert")).toHaveTextContent("Something broke");
  });

  test("moving between pages asks for the next page", async () => {
    const pageOne = eventPage([makeEvent({ name: "Page One Show" })], { total: 13 });
    const pageTwo = eventPage([makeEvent({ name: "Page Two Show" })], { total: 13, page: 2 });
    const fetchMock = mockApi({
      "GET /api/events": (url) =>
        jsonResponse(200, url.searchParams.get("page") === "2" ? pageTwo : pageOne),
    });
    renderApp("/");
    await findCard("Page One Show");
    expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();

    await userEvent.click(screen.getByRole("button", { name: "Next" }));

    await findCard("Page Two Show");
    expect(screen.getByText("Page 2 of 2")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
    const lastLoad = requestsTo(fetchMock, "GET", "/api/events").at(-1);
    expect(lastLoad?.url.searchParams.get("page")).toBe("2");
  });

  test("an expired session during use returns to the login page", async () => {
    mockApi({
      "GET /api/events": () => apiError(401, "NOT_AUTHENTICATED", "Not authenticated"),
    });

    renderApp("/");

    expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument();
    expect(localStorage.getItem("event-booking.session")).toBeNull();
  });
});

describe("the Book button", () => {
  test("is disabled for a sold-out event", async () => {
    mockApi({
      "GET /api/events": () =>
        jsonResponse(200, eventPage([makeEvent({ name: "Sold Show", available_seats: 0 })])),
    });

    renderApp("/");

    const sold = await findCard("Sold Show");
    expect(sold.getByText("Sold out")).toBeInTheDocument();
    expect(sold.getByRole("button", { name: "Book" })).toBeDisabled();
  });

  test("is disabled for an event that has started", async () => {
    mockApi({
      "GET /api/events": () =>
        jsonResponse(200, eventPage([makeEvent({ name: "Running Show" }, -0.01)])),
    });

    renderApp("/");

    const running = await findCard("Running Show");
    expect(running.getByText("Started")).toBeInTheDocument();
    expect(running.getByRole("button", { name: "Book" })).toBeDisabled();
  });

  test("is enabled for an upcoming event with seats", async () => {
    mockApi({
      "GET /api/events": () => jsonResponse(200, eventPage([makeEvent({ name: "Open Show" })])),
    });

    renderApp("/");

    expect((await findCard("Open Show")).getByRole("button", { name: "Book" })).toBeEnabled();
  });
});

describe("booking tickets", () => {
  function setup(available = 5) {
    const event = makeEvent({ id: "e-rock", name: "Rock Night", available_seats: available });
    let seatsLeft = available;
    const fetchMock = mockApi({
      "GET /api/events": () =>
        jsonResponse(200, eventPage([{ ...event, available_seats: seatsLeft }])),
      "POST /api/events/e-rock/book": async (_url, init) => {
        const { tickets } = JSON.parse(init?.body as string);
        seatsLeft -= tickets;
        return jsonResponse(201, { id: "b-1", tickets, status: "confirmed" });
      },
    });
    return fetchMock;
  }

  async function chooseTickets(value: string) {
    const rock = await findCard("Rock Night");
    const input = rock.getByLabelText("Tickets");
    await userEvent.clear(input);
    if (value) await userEvent.type(input, value);
    await userEvent.click(rock.getByRole("button", { name: "Book" }));
    return rock;
  }

  test("books the chosen number of tickets and shows the new seat count", async () => {
    const fetchMock = setup(5);
    renderApp("/");

    const rock = await chooseTickets("2");

    expect(await rock.findByRole("status")).toHaveTextContent("Booked 2 tickets.");
    expect(await rock.findByText("3 seats left")).toBeInTheDocument();
    const [booking] = requestsTo(fetchMock, "POST", "/api/events/e-rock/book");
    expect(JSON.parse(booking.init?.body as string)).toEqual({ tickets: 2 });
  });

  test.each([
    ["0", "Choose at least 1 whole ticket"],
    ["", "Choose at least 1 whole ticket"],
    ["1.5", "Choose at least 1 whole ticket"],
    ["6", "Only 5 seats left"],
  ])("rejects %j tickets without calling the server", async (value, message) => {
    const fetchMock = setup(5);
    renderApp("/");

    const rock = await chooseTickets(value);

    expect(rock.getByText(message)).toBeInTheDocument();
    expect(requestsTo(fetchMock, "POST", "/api/events/e-rock/book")).toHaveLength(0);
  });

  test("allows booking every seat left", async () => {
    const fetchMock = setup(5);
    renderApp("/");

    await chooseTickets("5");

    await waitFor(() =>
      expect(requestsTo(fetchMock, "POST", "/api/events/e-rock/book")).toHaveLength(1),
    );
  });

  test("disables Book while the booking is in flight", async () => {
    const event = makeEvent({ id: "e-rock", name: "Rock Night", available_seats: 5 });
    let respond!: (response: Response) => void;
    const fetchMock = mockApi({
      "GET /api/events": () => jsonResponse(200, eventPage([event])),
      "POST /api/events/e-rock/book": () => new Promise((resolve) => (respond = resolve)),
    });
    renderApp("/");

    const rock = await chooseTickets("1");

    const busy = rock.getByRole("button", { name: "Booking…" });
    expect(busy).toBeDisabled();
    await userEvent.click(busy);
    expect(requestsTo(fetchMock, "POST", "/api/events/e-rock/book")).toHaveLength(1);
    respond(jsonResponse(201, { id: "b-1", tickets: 1, status: "confirmed" }));
    expect(await rock.findByRole("status")).toHaveTextContent("Booked 1 ticket.");
  });

  test("shows the server's reason when a booking is refused and refreshes the seats", async () => {
    const event = makeEvent({ id: "e-rock", name: "Rock Night", available_seats: 5 });
    let loads = 0;
    mockApi({
      "GET /api/events": () => {
        loads += 1;
        // Someone else bought most seats in the meantime.
        return jsonResponse(200, eventPage([{ ...event, available_seats: loads > 1 ? 1 : 5 }]));
      },
      "POST /api/events/e-rock/book": () =>
        apiError(409, "NOT_ENOUGH_SEATS", "Only 1 seat left"),
    });
    renderApp("/");

    const rock = await chooseTickets("3");

    expect(await rock.findByRole("alert")).toHaveTextContent("Only 1 seat left");
    expect(await rock.findByText("1 seat left")).toBeInTheDocument();
  });
});

test("cards are labelled by event name for assistive technology", async () => {
  mockApi({
    "GET /api/events": () => jsonResponse(200, eventPage([makeEvent({ name: "Jazz Evening" })])),
  });

  renderApp("/");

  await findCard("Jazz Evening");
  expect(card("Jazz Evening").getByRole("heading", { name: "Jazz Evening" })).toBeInTheDocument();
});
