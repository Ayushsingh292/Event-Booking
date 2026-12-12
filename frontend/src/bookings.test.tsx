import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test } from "vitest";

import {
  USER,
  apiError,
  cancelled,
  jsonResponse,
  makeBooking,
  mockApi,
  renderApp,
  requestsTo,
  signIn,
} from "./test/utils";

beforeEach(() => signIn(USER));

async function findBooking(eventName: string) {
  return within(await screen.findByRole("article", { name: eventName }));
}

describe("listing my bookings", () => {
  test("shows each booking with its event, tickets and total", async () => {
    const booking = makeBooking(
      { tickets: 3, unit_price_paise: 149_900, total_price_paise: 449_700 },
      {
        name: "Rock Night",
        code: "ROCK-2030",
        venue: "NSCI Dome",
        starts_at: "2030-06-08T14:00:00Z",
      },
    );
    const fetchMock = mockApi({ "GET /api/bookings/me": () => jsonResponse(200, [booking]) });

    renderApp("/bookings");

    const rock = await findBooking("Rock Night");
    expect(rock.getByText("ROCK-2030")).toBeInTheDocument();
    expect(rock.getByText("NSCI Dome")).toBeInTheDocument();
    expect(rock.getByText(/Sat, 8 Jun 2030 · 7:30 pm IST/)).toBeInTheDocument();
    expect(rock.getByText("3 tickets × ₹1,499")).toBeInTheDocument();
    expect(rock.getByText("₹4,497")).toBeInTheDocument();
    expect(rock.getByText("Confirmed")).toBeInTheDocument();
    expect(requestsTo(fetchMock, "GET", "/api/bookings/me")).toHaveLength(1);
  });

  test("tells the two kinds of cancellation apart", async () => {
    mockApi({
      "GET /api/bookings/me": () =>
        jsonResponse(200, [
          cancelled(makeBooking({}, { name: "Changed My Mind" }), "user"),
          cancelled(makeBooking({}, { name: "Called Off" }), "event_cancelled"),
        ]),
    });

    renderApp("/bookings");

    const changed = await findBooking("Changed My Mind");
    expect(changed.getByText("Cancelled by you")).toBeInTheDocument();
    expect((await findBooking("Called Off")).getByText("Event cancelled")).toBeInTheDocument();
  });

  test("no bookings points the user to the events", async () => {
    mockApi({ "GET /api/bookings/me": () => jsonResponse(200, []) });

    renderApp("/bookings");

    expect(await screen.findByText("You have no bookings yet.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Browse events" })).toHaveAttribute("href", "/");
  });

  test("a failed load shows the error", async () => {
    mockApi({ "GET /api/bookings/me": () => apiError(500, "SERVER_ERROR", "Something broke") });

    renderApp("/bookings");

    expect(await screen.findByRole("alert")).toHaveTextContent("Something broke");
  });
});

describe("which bookings can be cancelled", () => {
  test("only a confirmed booking for an event that has not started shows Cancel", async () => {
    mockApi({
      "GET /api/bookings/me": () =>
        jsonResponse(200, [
          makeBooking({}, { name: "Upcoming" }),
          makeBooking({}, { name: "Already Started" }, -0.01),
          cancelled(makeBooking({}, { name: "Cancelled Earlier" }), "user"),
          cancelled(makeBooking({}, { name: "Event Gone" }), "event_cancelled"),
        ]),
    });

    renderApp("/bookings");

    expect((await findBooking("Upcoming")).getByRole("button", { name: "Cancel" })).toBeEnabled();
    for (const name of ["Already Started", "Cancelled Earlier", "Event Gone"]) {
      expect((await findBooking(name)).queryByRole("button", { name: "Cancel" })).toBeNull();
    }
    expect((await findBooking("Already Started")).getByText("Event started")).toBeInTheDocument();
  });
});

describe("cancelling a booking", () => {
  function setup() {
    const booking = makeBooking({ id: "b-rock" }, { name: "Rock Night" });
    const fetchMock = mockApi({
      "GET /api/bookings/me": () => jsonResponse(200, [booking]),
      "POST /api/bookings/b-rock/cancel": () => jsonResponse(200, cancelled(booking, "user")),
    });
    return fetchMock;
  }

  test("asks for confirmation, then cancels and shows the booking as cancelled", async () => {
    const fetchMock = setup();
    renderApp("/bookings");
    const rock = await findBooking("Rock Night");

    await userEvent.click(rock.getByRole("button", { name: "Cancel" }));
    expect(requestsTo(fetchMock, "POST", "/api/bookings/b-rock/cancel")).toHaveLength(0);
    await userEvent.click(rock.getByRole("button", { name: "Yes, cancel" }));

    expect(await rock.findByText("Cancelled by you")).toBeInTheDocument();
    expect(rock.queryByRole("button", { name: "Cancel" })).toBeNull();
    expect(requestsTo(fetchMock, "POST", "/api/bookings/b-rock/cancel")).toHaveLength(1);
  });

  test("keeping the booking sends nothing", async () => {
    const fetchMock = setup();
    renderApp("/bookings");
    const rock = await findBooking("Rock Night");

    await userEvent.click(rock.getByRole("button", { name: "Cancel" }));
    await userEvent.click(rock.getByRole("button", { name: "Keep booking" }));

    expect(rock.getByRole("button", { name: "Cancel" })).toBeEnabled();
    expect(requestsTo(fetchMock, "POST", "/api/bookings/b-rock/cancel")).toHaveLength(0);
  });

  test("the button is disabled while the cancellation is in flight", async () => {
    const booking = makeBooking({ id: "b-rock" }, { name: "Rock Night" });
    let respond!: (response: Response) => void;
    const fetchMock = mockApi({
      "GET /api/bookings/me": () => jsonResponse(200, [booking]),
      "POST /api/bookings/b-rock/cancel": () => new Promise((resolve) => (respond = resolve)),
    });
    renderApp("/bookings");
    const rock = await findBooking("Rock Night");

    await userEvent.click(rock.getByRole("button", { name: "Cancel" }));
    await userEvent.click(rock.getByRole("button", { name: "Yes, cancel" }));

    const busy = rock.getByRole("button", { name: "Cancelling…" });
    expect(busy).toBeDisabled();
    await userEvent.click(busy);
    expect(requestsTo(fetchMock, "POST", "/api/bookings/b-rock/cancel")).toHaveLength(1);
    respond(jsonResponse(200, cancelled(booking, "user")));
    expect(await rock.findByText("Cancelled by you")).toBeInTheDocument();
  });

  test("a refused cancellation shows the reason and reloads the list", async () => {
    const booking = makeBooking({ id: "b-rock" }, { name: "Rock Night" });
    let loads = 0;
    mockApi({
      "GET /api/bookings/me": () => {
        loads += 1;
        // Meanwhile the admin cancelled the event.
        return jsonResponse(200, [loads > 1 ? cancelled(booking, "event_cancelled") : booking]);
      },
      "POST /api/bookings/b-rock/cancel": () =>
        apiError(409, "BOOKING_ALREADY_CANCELLED", "This booking is already cancelled"),
    });
    renderApp("/bookings");
    const rock = await findBooking("Rock Night");

    await userEvent.click(rock.getByRole("button", { name: "Cancel" }));
    await userEvent.click(rock.getByRole("button", { name: "Yes, cancel" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This booking is already cancelled",
    );
    expect(await rock.findByText("Event cancelled")).toBeInTheDocument();
  });
});
