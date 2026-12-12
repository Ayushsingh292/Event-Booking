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

export type TestEvent = {
  id: string;
  code: string;
  name: string;
  venue: string;
  category: string;
  starts_at: string;
  price_paise: number;
  total_seats: number;
  available_seats: number;
};

let eventCounter = 0;

/** An event starting `daysFromNow` days from the real clock (negative = started). */
export function makeEvent(overrides: Partial<TestEvent> = {}, daysFromNow = 7): TestEvent {
  eventCounter += 1;
  return {
    id: `e-${eventCounter}`,
    code: `EVT-${eventCounter}`,
    name: `Event ${eventCounter}`,
    venue: "Town Hall, Pune",
    category: "concert",
    starts_at: new Date(Date.now() + daysFromNow * 86_400_000).toISOString(),
    price_paise: 50_000,
    total_seats: 100,
    available_seats: 100,
    ...overrides,
  };
}

export function eventPage(items: TestEvent[], extra: { total?: number; page?: number } = {}) {
  return { items, total: extra.total ?? items.length, page: extra.page ?? 1, page_size: 12 };
}

type Handler = (url: URL, init: RequestInit | undefined) => Response | Promise<Response>;

/**
 * Routes mocked fetch calls by "METHOD /path" (query string ignored); the
 * handler gets the full URL. Unexpected calls fail the test loudly.
 */
export function mockApi(routes: Record<string, Handler>) {
  const fetchMock = mockFetch();
  fetchMock.mockImplementation(async (input, init) => {
    const url = new URL(String(input), "http://localhost");
    const key = `${init?.method ?? "GET"} ${url.pathname}`;
    const handler = routes[key];
    if (!handler) throw new Error(`Unexpected request: ${key}`);
    return handler(url, init);
  });
  return fetchMock;
}

export function requestsTo(fetchMock: ReturnType<typeof mockFetch>, method: string, path: string) {
  return fetchMock.mock.calls
    .map(([input, init]) => ({ url: new URL(String(input), "http://localhost"), init }))
    .filter(({ url, init }) => (init?.method ?? "GET") === method && url.pathname === path);
}
