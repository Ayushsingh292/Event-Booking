import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { USER, apiError, jsonResponse, makeToken, mockFetch, renderApp } from "./test/utils";

async function fillIn(email: string, password: string) {
  if (email) await userEvent.type(screen.getByLabelText("Email"), email);
  if (password) await userEvent.type(screen.getByLabelText("Password"), password);
  await userEvent.click(screen.getByRole("button", { name: "Create account" }));
}

test("the login page links to registration", async () => {
  renderApp("/login");

  await userEvent.click(screen.getByRole("link", { name: "Create an account" }));

  expect(screen.getByRole("heading", { name: "Create an account" })).toBeInTheDocument();
});

test("registering logs the new user in and shows the events", async () => {
  const fetchMock = mockFetch();
  fetchMock.mockResolvedValueOnce(
    jsonResponse(201, { access_token: makeToken(), token_type: "bearer", user: USER }),
  );
  renderApp("/register");

  await fillIn("fan@example.com", "s3cure-pass");

  expect(await screen.findByRole("heading", { name: "Upcoming events" })).toBeInTheDocument();
  const [url, init] = fetchMock.mock.calls[0];
  expect(url).toBe("/api/auth/register");
  expect(JSON.parse(init?.body as string)).toEqual({
    email: "fan@example.com",
    password: "s3cure-pass",
  });
});

test("a malformed email and a short password are flagged without calling the server", async () => {
  const fetchMock = mockFetch();
  renderApp("/register");

  await fillIn("not-an-email", "short");

  expect(screen.getByText("Enter a valid email address")).toBeInTheDocument();
  expect(screen.getByText("Password must be at least 8 characters")).toBeInTheDocument();
  expect(fetchMock).not.toHaveBeenCalled();
});

test("a password of exactly 8 characters is accepted", async () => {
  const fetchMock = mockFetch();
  fetchMock.mockResolvedValueOnce(
    jsonResponse(201, { access_token: makeToken(), token_type: "bearer", user: USER }),
  );
  renderApp("/register");

  await fillIn("fan@example.com", "12345678");

  expect(await screen.findByRole("heading", { name: "Upcoming events" })).toBeInTheDocument();
});

test("an email already registered shows the server's message", async () => {
  const fetchMock = mockFetch();
  fetchMock.mockResolvedValueOnce(
    apiError(409, "EMAIL_ALREADY_REGISTERED", "An account with this email already exists"),
  );
  renderApp("/register");

  await fillIn("fan@example.com", "s3cure-pass");

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "An account with this email already exists",
  );
  expect(screen.getByRole("heading", { name: "Create an account" })).toBeInTheDocument();
});

test("field errors from the server appear next to their fields", async () => {
  const fetchMock = mockFetch();
  fetchMock.mockResolvedValueOnce(
    apiError(422, "VALIDATION_ERROR", "Request validation failed", [
      { field: "email", message: "Enter a valid email address" },
    ]),
  );
  renderApp("/register");

  await fillIn("odd@example.com", "s3cure-pass");

  expect(await screen.findByText("Enter a valid email address")).toBeInTheDocument();
  expect(screen.getByLabelText("Email")).toHaveAttribute("aria-invalid", "true");
});
