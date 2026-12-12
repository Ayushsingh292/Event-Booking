# Architecture and Design Decisions

This document records how the Event Ticket Booking System is built and why.
It covers the decisions the assessment brief leaves open, so the code and
tests can be checked against them.

## Stack

Dependencies are kept to what the problem needs. Configuration is read with
`os.environ`, and input validation uses Pydantic, which ships with FastAPI.

| Layer | Choice |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy 2.0 (sync), Alembic, psycopg 3 |
| Database | PostgreSQL (a native local install in development, with separate dev and test databases; hosted Postgres in production) |
| Auth | JWT (HS256, PyJWT), passwords hashed with Argon2 (argon2-cffi) |
| Backend tests | Pytest, pytest-cov, run against a real PostgreSQL test database |
| Frontend | React, TypeScript, Vite, Tailwind CSS, React Router |
| Frontend tests | Vitest, React Testing Library |
| Deployment | Vercel (static SPA + Python serverless function), hosted PostgreSQL |

## Repository layout

```
backend/app/
  config.py      settings read from environment variables
  db.py          engine and session (serverless-aware)
  models.py      SQLAlchemy ORM models
  schemas.py     Pydantic request/response models
  security.py    password hashing and tokens
  errors.py      domain errors and their HTTP mapping
  services/      business rules and their SQL (auth, events, bookings)
  api/           thin HTTP routers and dependencies
  seed_admin.py  command that creates the first admin
backend/tests/   unit/, api/, concurrency/
frontend/        React SPA
api/index.py     Vercel entry point for the FastAPI app
```

There are two layers: routers handle HTTP, and services hold the business rules
together with the SQL they need. Services raise domain errors (e.g.
`InsufficientSeats`) and know nothing about HTTP; a single error handler maps
them to status codes.

## Users and roles

- Email is the unique identifier, stored lowercase.
- Passwords: minimum 8 characters, hashed with Argon2.
- Registration always creates a `user`. Any `role` field in the request is ignored.
- The first admin is created by a seed command using `ADMIN_EMAIL` and
  `ADMIN_PASSWORD`. Later role changes are made manually in the database.
- Admins can do everything a user can, including booking tickets.

## Authentication

- A single access token, valid for 1 hour, with no refresh token.
- Register and login both return a token.
- Logout clears the token on the client.
- The token carries the user id. The user and role are loaded from the database
  on every request, so a role change takes effect immediately.
- A failed login returns a generic 401 that does not reveal whether the email exists.

## Events

Fields: id, code, name, venue, category, start time (`starts_at`), price,
`total_seats`, `available_seats`, `deleted_at`.

- **Code:** entered by the admin, trimmed and stored uppercase, so uniqueness is
  case-insensitive. It can be edited, but must stay unique. Codes of deleted
  events stay reserved.
- **Category:** fixed list: `concert`, `conference`, `sports`, `theatre`, `other`.
- **Price:** INR, stored as integer paise. Zero (free) is allowed; negative is not.
  The API exchanges paise; the frontend formats rupees.
- **Time:** stored in UTC, displayed in IST (Asia/Kolkata) on the frontend.
- An event cannot be created with, or updated to, a start time in the past.
- **Seats:** `available_seats` changes only through booking, cancellation and
  `add-seats`. The update endpoint cannot change seat counts. `add-seats` takes a
  positive whole number and raises both `total_seats` and `available_seats`.
- **Started events** cannot be edited, deleted, or given more seats (409). They
  remain as historical records.
- **Deletion is soft** (`deleted_at` is set). A deleted event disappears from
  listings and cannot be booked. In the same transaction its confirmed bookings
  become `cancelled` with reason `event_cancelled`. Seats are not restored.

## Listing and search

- `GET /api/events` returns events that are not deleted and have not started.
- `GET /api/events/search` filters by `name` and `venue` (partial,
  case-insensitive), `category`, `date_from`/`date_to`, and
  `min_price`/`max_price` (paise). Filters combine with AND, and ranges include
  their end values. Without `date_from`, only upcoming events are returned. With
  it, past events in the range are included.
- `date_from`/`date_to` are calendar dates (`YYYY-MM-DD`) in IST, the zone the
  UI shows: `date_to=2027-06-05` covers events up to 23:59:59 IST that day.
- Search terms are trimmed (blank means no filter), and `%`, `_` and `\`
  match literally. A reversed price or date range is a 422 on the upper bound.
- Both endpoints share one query builder, sort by `starts_at` ascending, and
  paginate (`page`, `page_size`; default 20, maximum 100). Responses have the
  shape `{ items, total, page, page_size }`.

## Bookings

- Tickets: a whole number of at least 1 and at most the seats available.
  Non-integers (including `"2"`, `2.5`, `true`) are rejected with 422.
- An event that has started, or has been deleted, cannot be booked.
- A booking stores the user, event, tickets, unit price and total price
  (snapshots taken at booking time), booking time, status and cancellation reason.
- A user may book the same event more than once. There is no per-user limit.
- Only the user who made a booking can cancel it, any time before the event
  starts. Another user's booking returns 404, so its existence is not revealed.
  A booking cannot be cancelled twice (409).
- `GET /api/bookings/me` returns all of the user's bookings, including cancelled
  ones and those for past events.
- `cancellation_reason` is `user` or `event_cancelled`, so the UI can tell the two apart.

## Concurrency

Overselling is prevented in the database, not in application code.

**Booking.** One transaction:

```sql
UPDATE events
SET available_seats = available_seats - :tickets
WHERE id = :event_id
  AND deleted_at IS NULL
  AND starts_at > :now
  AND available_seats >= :tickets
RETURNING price_paise;
```

If no row is returned, the transaction rolls back and the reason is diagnosed
(not found → 404; started or not enough seats → 409). Otherwise the booking is
inserted using the returned price, and the transaction commits.

**Cancellation.** One transaction: a conditional update moves the booking from
`confirmed` to `cancelled`, but only for its owner and only if the event has not
started. Seats are restored only if that update changed a row. Two simultaneous
cancellations therefore restore seats once.

**Backstop.** Database CHECK constraints keep `0 <= available_seats <= total_seats`,
`tickets > 0` and `price_paise >= 0`.

**Time.** Services take the current time as a parameter, which is passed into SQL
rather than using `NOW()`, so tests can control time.

On the frontend, the Book button is disabled while a request is in flight.
Idempotency keys are out of scope.

## API

All paths are under `/api`. "User" means any logged-in user, admins included.

| Method and path | Who | Success | Notes |
| --- | --- | --- | --- |
| `GET /health` | anyone | 200 | |
| `POST /auth/register` | anyone | 201 | returns a token; always creates a `user` |
| `POST /auth/login` | anyone | 200 | returns a token |
| `GET /events` | user | 200 | upcoming events, paginated |
| `GET /events/search` | user | 200 | filters as above, paginated |
| `POST /events` | admin | 201 | |
| `PUT /events/{id}` | admin | 200 | editable details only; seat fields are rejected |
| `DELETE /events/{id}` | admin | 204 | soft delete; cancels confirmed bookings |
| `POST /events/{id}/add-seats` | admin | 200 | body `{"seats": n}`; total capped at 1,000,000 |
| `POST /events/{id}/bookings` | user | 201 | body `{"tickets": n}` |
| `GET /bookings/me` | user | 200 | list, newest first, cancelled included |
| `POST /bookings/{id}/cancel` | owner | 200 | |

Booking responses include a summary of the event (`id`, `code`, `name`,
`venue`, `starts_at`). The UI shows Cancel when a booking is `confirmed` and its
event's `starts_at` is in the future. All times are returned in UTC.

## Errors

Every error uses the same body:

```json
{ "error": { "code": "INSUFFICIENT_SEATS", "message": "Only 3 seats left", "details": [] } }
```

| Status | Meaning |
|---|---|
| 401 | Missing, invalid or expired token; bad credentials |
| 403 | Authenticated but not allowed (non-admin on admin routes) |
| 404 | Resource missing, deleted, or another user's booking |
| 409 | Conflict: duplicate code or email, insufficient seats, started event, already cancelled |
| 422 | Validation error |

## Deployment (serverless)

- One Vercel project serves the built SPA as static files and the FastAPI app as
  a Python function at `/api/*`. Sharing an origin means no CORS in production;
  locally, the Vite dev server proxies `/api`.
- The database connection comes only from environment variables, so moving from
  local Postgres to a hosted provider needs no code change.
- At runtime the app connects through the provider's pooled (PgBouncer,
  transaction mode) URL. It uses SQLAlchemy `NullPool`, so no connection outlives
  an invocation, and disables psycopg prepared statements, which transaction-mode
  pooling does not support.
- Migrations and the admin seed run as explicit commands against the direct
  (unpooled) URL, never at cold start.

Environment variables: `DATABASE_URL`, `DIRECT_DATABASE_URL`, `JWT_SECRET`,
`ADMIN_EMAIL`, `ADMIN_PASSWORD`.

## Testing approach

- Backend: strict TDD, with test-first red → green → refactor commits.
- Tests run against real PostgreSQL. SQLite would not reproduce the locking,
  `ILIKE` and constraint behaviour the business rules depend on.
- Each test runs inside a transaction that is rolled back. The concurrency suite
  commits for real and truncates tables between tests.
- The concurrency tests fire parallel booking and cancellation requests and
  assert that seats never go negative and every seat is accounted for.
- Frontend: tests cover booking validation, Book button disabled states, the
  auth flow, route protection and Cancel visibility.
