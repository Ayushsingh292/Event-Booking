import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";

import {
  ADMIN,
  USER,
  apiError,
  jsonResponse,
  makeToken,
  mockFetch,
  renderApp,
  signIn,
} from "./test/utils";

describe("route protection", () => {
  test("a visitor who is not logged in is sent to the login page", () => {
    renderApp("/bookings");

    expect(screen.getByRole("heading", { name: "Log in" })).toBeInTheDocument();
  });

  test("a logged-in user reaches protected pages", () => {
    signIn(USER);

    renderApp("/bookings");

    expect(screen.getByRole("heading", { name: "My bookings" })).toBeInTheDocument();
  });

  test("an expired session counts as logged out", () => {
    signIn(USER, makeToken(-60));

    renderApp("/bookings");

    expect(screen.getByRole("heading", { name: "Log in" })).toBeInTheDocument();
    expect(localStorage.getItem("event-booking.session")).toBeNull();
  });

  test("a user who is not an admin is sent away from admin pages", () => {
    signIn(USER);

    renderApp("/admin");

    expect(screen.getByRole("heading", { name: "Upcoming events" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Admin" })).not.toBeInTheDocument();
  });

  test("an admin reaches admin pages and sees the admin link", () => {
    signIn(ADMIN);

    renderApp("/admin");

    expect(screen.getByRole("heading", { name: "Manage events" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Admin" })).toBeInTheDocument();
  });

  test("a logged-in user visiting the login page goes to events", () => {
    signIn(USER);

    renderApp("/login");

    expect(screen.getByRole("heading", { name: "Upcoming events" })).toBeInTheDocument();
  });
});

describe("logging in", () => {
  test("valid credentials log in and return to the page first requested", async () => {
    const fetchMock = mockFetch();
    const token = makeToken();
    fetchMock.mockResolvedValueOnce(
      jsonResponse(200, { access_token: token, token_type: "bearer", user: USER }),
    );
    renderApp("/bookings");

    await userEvent.type(screen.getByLabelText("Email"), "fan@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "s3cure-pass");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));

    expect(await screen.findByRole("heading", { name: "My bookings" })).toBeInTheDocument();
    expect(screen.getByText("fan@example.com")).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/auth/login");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(init?.body as string)).toEqual({
      email: "fan@example.com",
      password: "s3cure-pass",
    });
    const saved = JSON.parse(localStorage.getItem("event-booking.session")!);
    expect(saved).toEqual({ token, user: USER });
  });

  test("wrong credentials show the server's message and stay on the page", async () => {
    const fetchMock = mockFetch();
    fetchMock.mockResolvedValueOnce(
      apiError(401, "INVALID_CREDENTIALS", "Invalid email or password"),
    );
    renderApp("/login");

    await userEvent.type(screen.getByLabelText("Email"), "fan@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "wrong-pass");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password");
    expect(screen.getByRole("heading", { name: "Log in" })).toBeInTheDocument();
    expect(localStorage.getItem("event-booking.session")).toBeNull();
  });

  test("empty fields are flagged without calling the server", async () => {
    const fetchMock = mockFetch();
    renderApp("/login");

    await userEvent.click(screen.getByRole("button", { name: "Log in" }));

    expect(screen.getByText("Enter your email")).toBeInTheDocument();
    expect(screen.getByText("Enter your password")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  test("the button is disabled while the request is in flight", async () => {
    const fetchMock = mockFetch();
    let respond!: (response: Response) => void;
    fetchMock.mockReturnValueOnce(new Promise((resolve) => (respond = resolve)));
    renderApp("/login");

    await userEvent.type(screen.getByLabelText("Email"), "fan@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "s3cure-pass");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));

    const button = screen.getByRole("button", { name: "Logging in…" });
    expect(button).toBeDisabled();
    await userEvent.click(button);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    respond(apiError(401, "INVALID_CREDENTIALS", "Invalid email or password"));
    await waitFor(() => expect(screen.getByRole("button", { name: "Log in" })).toBeEnabled());
  });

  test("a network failure shows a friendly message", async () => {
    const fetchMock = mockFetch();
    fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    renderApp("/login");

    await userEvent.type(screen.getByLabelText("Email"), "fan@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "s3cure-pass");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Could not reach the server. Check your connection and try again.",
    );
  });
});

describe("logging out", () => {
  test("logging out clears the session and returns to the login page", async () => {
    signIn(USER);
    renderApp("/bookings");

    await userEvent.click(screen.getByRole("button", { name: "Log out" }));

    expect(screen.getByRole("heading", { name: "Log in" })).toBeInTheDocument();
    expect(localStorage.getItem("event-booking.session")).toBeNull();
  });
});
