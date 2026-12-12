import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { vi } from "vitest";

import App from "../App";

export type TestUser = { id: string; email: string; role: "user" | "admin" };

export const USER: TestUser = { id: "u-1", email: "fan@example.com", role: "user" };
export const ADMIN: TestUser = { id: "a-1", email: "boss@example.com", role: "admin" };

/** An unsigned JWT-shaped token; the frontend only reads its expiry. */
export function makeToken(secondsFromNow = 3600): string {
  const encode = (value: object) =>
    btoa(JSON.stringify(value)).replace(/=+$/, "").replace(/\+/g, "-").replace(/\//g, "_");
  const exp = Math.floor(Date.now() / 1000) + secondsFromNow;
  return `${encode({ alg: "HS256", typ: "JWT" })}.${encode({ sub: "x", exp })}.signature`;
}

export function signIn(user: TestUser, token = makeToken()) {
  localStorage.setItem("event-booking.session", JSON.stringify({ token, user }));
}

export function jsonResponse(status: number, body: unknown): Response {
  return new Response(status === 204 ? null : JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

export function apiError(status: number, code: string, message: string, details: unknown[] = []) {
  return jsonResponse(status, { error: { code, message, details } });
}

/** Replaces fetch with a mock; queue responses with mockResolvedValueOnce. */
export function mockFetch() {
  const fetchMock = vi.fn<typeof fetch>();
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

export function renderApp(path = "/") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}
