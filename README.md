# Event Ticket Booking System

A full-stack ticket booking application built test-first for the Incubyte TDD kata.
Admins publish and manage events; users browse, search and filter them, book tickets
and cancel their bookings. Overselling is prevented in the database, and parallel
bookings and cancellations are covered by real concurrency tests.

![Upcoming events](docs/screenshots/02-events.png)

- **Live demo:** <https://event-booking-orpin.vercel.app>
- **Design decisions:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- **Test report:** [docs/test-report/](docs/test-report/)
- **AI session history:** [prompts/](prompts/)

## Contents

- [Features](#features)
- [Tech stack](#tech-stack)
- [How it works](#how-it-works)
- [API](#api)
- [Local setup](#local-setup)
- [Deployment](#deployment)
- [Running the tests](#running-the-tests)
- [Test report](#test-report)
- [Screenshots](#screenshots)
- [My AI Usage](#my-ai-usage)

## Features

**Users**
- Register and log in (JWT, valid for one hour). Logged-out visitors are sent to the
  login page and returned to where they were heading afterwards.
- Browse upcoming events as cards, 12 per page, with times in India Standard Time and
  prices in rupees.
- Search and filter by name, venue, category, date range and price range.
- Book tickets from any event. The Book button is disabled when the event is sold out,
  has started, or a booking is already in flight; the ticket count is checked before
  sending.
- See every booking under **My bookings**, including cancelled ones. A booking can be
  cancelled (after a confirmation step) until its event starts; the page tells "you
  cancelled" apart from "the event was cancelled".

**Admins** (everything a user can do, plus)
- Add, edit and delete events, and add seats, from the **Admin** page.
- Deleting an event is a soft delete: its confirmed bookings are cancelled and its
  code stays reserved.

**Business rules enforced by the API**
- Event codes are unique (case-insensitive), on create and on update.
- Tickets must be a whole number from 1 up to the seats available; invalid requests
  change nothing.
- Events that have started cannot be booked, edited, deleted or given more seats.
- Each booking stores the user, event, tickets, unit and total price (a snapshot taken
  at booking time), booking time and status.
- Only the user who made a booking can cancel it, only before the event starts, and
  only once. Cancelling returns its tickets to the event.

## Tech stack

| Layer | Choice |
| --- | --- |
| Backend | Python 3.13, FastAPI, SQLAlchemy 2, Alembic, Pydantic, PyJWT, Argon2 |
| Database | PostgreSQL (separate development and test databases) |
| Backend tests | Pytest, pytest-cov, against a real PostgreSQL database |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS 4, React Router; Plus Jakarta Sans (Google Fonts) and inline SVG icons, no UI library |
| Frontend tests | Vitest, React Testing Library, user-event, jsdom |

Dependencies were kept to what the problem needs: no ORM repository layer, no HTTP
client library (plain `fetch`), no state-management library, and no Docker.

## How it works

```
frontend/ (React SPA) ──fetch /api/*──▶ backend/ (FastAPI) ──SQL──▶ PostgreSQL
```

- **Backend layers:** routers in `app/api/` handle HTTP only; business rules and their
  SQL live in `app/services/`; `app/schemas.py` validates input with Pydantic;
  `app/errors.py` maps domain errors to one response shape:
  `{"error": {"code", "message", "details"}}`.
- **No overselling:** a booking is a single conditional `UPDATE ... SET available_seats
  = available_seats - :tickets WHERE ... available_seats >= :tickets AND starts_at >
  :now AND deleted_at IS NULL RETURNING price_paise`, with the booking inserted in the
  same transaction. Cancellation is a conditional status update that restores seats
  only if it changed a row, so two simultaneous cancels restore seats once. CHECK
  constraints back this up in the schema.
- **Money and time:** prices are integer paise; times are stored in UTC and shown in IST.
- **Testable time:** services take "now" as a parameter, so tests freeze the clock.
- **Same origin:** the Vite dev server proxies `/api` to FastAPI, so the browser never
  needs CORS.

More detail, including every decision and its reasoning, is in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

```
backend/
  app/            api/ (routers), services/ (rules + SQL), models, schemas, errors, security
  alembic/        database migrations
  tests/          api/ (endpoint tests), concurrency/ (parallel requests), unit/
frontend/
  src/            pages/, components/, auth.tsx, api.ts, format.ts, *.test.tsx
docs/             ARCHITECTURE.md, test-report/, screenshots/
prompts/          AI session exports (.jsonl) and the list of prompts I typed
```

## API

All endpoints are under `/api`; everything except register and login needs a
`Authorization: Bearer <token>` header.

| Method and path | Who | Success |
| --- | --- | --- |
| `POST /api/auth/register` | anyone | 201, returns a token |
| `POST /api/auth/login` | anyone | 200, returns a token |
| `GET /api/events` | user | 200, upcoming events, paginated |
| `GET /api/events/search` | user | 200, filtered by `name`, `venue`, `category`, `date_from`, `date_to`, `min_price`, `max_price` |
| `POST /api/events` | admin | 201 |
| `PUT /api/events/:id` | admin | 200 |
| `DELETE /api/events/:id` | admin | 204 |
| `POST /api/events/:id/book` | user | 201, body `{"tickets": 2}` |
| `POST /api/events/:id/add-seats` | admin | 200, body `{"seats": 50}` |
| `GET /api/bookings/me` | user | 200 |
| `POST /api/bookings/:id/cancel` | booking owner | 200 |

Errors use 401 (not logged in), 403 (not an admin), 404 (missing, deleted, or someone
else's booking), 409 (duplicate code, not enough seats, event started, already
cancelled) and 422 (validation). Interactive docs are served at
`http://localhost:8000/docs` while the backend runs.

## Local setup

### Prerequisites

- Python 3.12 or later (developed on 3.13)
- Node.js 22 (developed on 22.16)
- PostgreSQL 16 or later, running locally (developed on PostgreSQL 19)

### 1. Create the databases

Connect as a PostgreSQL superuser (for example `psql -U postgres`) and run:

```sql
CREATE ROLE event_booking WITH LOGIN PASSWORD 'event_booking';
CREATE DATABASE event_booking OWNER event_booking;
CREATE DATABASE event_booking_test OWNER event_booking;
```

`event_booking` is for development; `event_booking_test` is used by the test suite,
which rebuilds its schema on every run.

### 2. Backend

```bash
cd backend
python -m venv .venv
# Windows:  .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt

cp .env.example .env          # Windows: copy .env.example .env
```

Edit `backend/.env`:

- `DATABASE_URL` already points at the local `event_booking` database.
- Set `JWT_SECRET` to a long random string, e.g. the output of
  `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
- Set `ADMIN_EMAIL` and `ADMIN_PASSWORD` (at least 8 characters) for the first admin.

Then create the schema, the first admin, and start the API:

```bash
alembic upgrade head
python -m app.seed_admin      # creates (or promotes) the admin from .env; safe to re-run
uvicorn app.main:app --reload --port 8000
```

Registration always creates regular users; the seed command is the only way to make
an admin.

### 3. Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The dev server forwards `/api` to the backend on port
8000. `npm run build` type-checks and builds the production bundle into `dist/`.

## Deployment

The live demo runs on Vercel with a Neon Postgres database. [vercel.json](vercel.json)
deploys the repo as one project with two services: the React build serves every
page, and `/api/*` goes to the FastAPI app (`app.main:app`) as a Python function.
The browser talks to a single origin, so CORS isn't needed. Every push to `main`
redeploys.

The project needs three environment variables:

| Variable | Value |
|---|---|
| `DATABASE_URL` | Neon's pooled connection string (`postgresql://` URLs are accepted as they are) |
| `DIRECT_DATABASE_URL` | Neon's direct connection string, used for migrations |
| `JWT_SECRET` | A long random value, different from the local one |

The database engine uses no connection pool of its own (Neon's pooler does that) and
turns off prepared statements, which a transaction-mode pooler doesn't support. The
function runs in Vercel's `cle1` region, close to the database in AWS us-east-2.

## Running the tests

**Backend** (needs the `event_booking_test` database from step 1):

```bash
cd backend
pytest                 # all tests
pytest --cov           # with a coverage report
pytest tests/concurrency -v   # only the parallel booking/cancellation tests
```

Set `TEST_DATABASE_URL` to use a different test database.

**Frontend:**

```bash
cd frontend
npm test               # single run
npm run test:watch     # watch mode
```

## Test report

Full output, test by test: [backend](docs/test-report/backend.txt) ·
[frontend](docs/test-report/frontend.txt).

| Suite | Tests | Result | Coverage |
| --- | --- | --- | --- |
| Backend (Pytest) | 278 | all passed | 97% of statements and branches |
| Frontend (Vitest) | 60 | all passed | key interactions (see below) |

**Backend.** Every endpoint is tested through HTTP against a real PostgreSQL database,
each test inside a rolled-back transaction with the clock frozen. The tests cover
validation boundaries, permissions (401/403/404), every business rule, and the error
format. The concurrency suite commits for real and fires parallel requests:

- 20 buyers for 5 seats: exactly 5 bookings succeed and the seats add up.
- Mixed ticket counts never oversell.
- 10 simultaneous cancels of one booking restore its seats once.
- Bookings and cancellations racing on one event keep every seat accounted for.

These were checked against deliberately broken implementations (a read-then-write
booking and a cancel without its status condition), which they caught.

```
Name                       Stmts   Miss Branch BrPart  Cover   Missing
----------------------------------------------------------------------
app\api\bookings.py           20      0      0      0   100%
app\api\events.py             38      0      0      0   100%
app\schemas.py               119      0      6      0   100%
app\services\auth.py          39      1      8      1    96%   30
app\services\bookings.py      44      0     12      0   100%
app\services\events.py        84      1     26      1    98%   49
...
TOTAL                        622     11     70      7    97%
============================ 278 passed in 59.83s =============================
```

The uncovered lines are `.env` file loading, a re-raise for unexpected database
errors, and command-line output paths of the admin seed command (checked by hand).

**Frontend.** As agreed for the frontend, the tests target the key interactions rather
than coverage: route protection and the login/registration flow, booking validation,
the Book button's disabled states (sold out, started, request in flight), search and
filters, Cancel visibility and the cancel flow, and the admin forms' requests. They
render the whole app with `fetch` mocked.

## Screenshots

| | |
| --- | --- |
| **Log in**<br>![Log in](docs/screenshots/01-login.png) | **Search and filter** (concerts up to ₹2,000)<br>![Search](docs/screenshots/03-search.png) |
| **Booking confirmed**, with a sold-out event beside it<br>![Booked](docs/screenshots/04-booked.png) | **Admin: editing an event**, with inline validation<br>![Edit event](docs/screenshots/07-admin-edit.png) |

**My bookings** — confirmed, cancelled by the user, cancelled with the event, and an
event that has started; one booking is mid-cancel:

![My bookings](docs/screenshots/05-my-bookings.png)

**Admin: manage events**

![Admin](docs/screenshots/06-admin.png)

**Mobile**

<img src="docs/screenshots/08-mobile-events.png" alt="Events on a phone" width="300">

## My AI Usage

### Tools

- **Claude Code** (Anthropic), used through its VS Code extension, running the
  **Claude Opus 5.5** model. It was the only AI tool used on this project.

Every commit made with it carries the trailer
`Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>` after two blank lines, as
the brief requires. The session history is in [prompts/](prompts/), described below.

### Session history (`prompts/`)

| File | What it holds |
| --- | --- |
| [user-prompts.md](prompts/user-prompts.md) | Every prompt I typed in the main session, verbatim and in order (39 prompts) |
| [session-main.jsonl](prompts/session-main.jsonl) | The main Claude Code session as exported: my messages, Claude's replies, and every tool call and its output |
| [session-main-subagent.jsonl](prompts/session-main-subagent.jsonl) | The one helper agent that session started |

The `.jsonl` files are the Claude Code transcripts with three changes, made by a
script rather than by hand:

- **Secrets redacted:** database connection strings and passwords, the JWT secret, the
  admin email and password hash, and my personal email, each replaced with `<REDACTED>`.
- **Local paths redacted:** my home folder is replaced with `<HOME>`.
- **Internal records removed:** the model's hidden reasoning blocks and the tool's
  telemetry records (API request metadata), which are not part of the conversation.

Messages, replies, tool calls and tool outputs are otherwise unchanged.

### How I used it

- **Understanding the brief.** Before any code, I asked Claude to break the PDF down
  into users, flows, business rules and technical requirements, and to list the
  ambiguities as questions rather than assume answers (who creates the first admin,
  what happens to bookings when an event is deleted, how simultaneous bookings are
  handled). I answered each one; those decisions are recorded in
  [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
- **Setting constraints.** I told it not to use Docker and not to add libraries or
  abstraction layers that don't serve the problem. That removed a repository layer,
  pydantic-settings and an email-validation library from its initial plan, and kept
  the frontend to React, React Router and plain `fetch`.
- **Test-driven development.** The backend was built in slices (auth, events, search,
  updates, deletion, seats, booking, cancellation). For each slice Claude wrote the
  failing tests first and committed them, then the implementation, then any refactor,
  which is the red → green → refactor history in `git log`. I reviewed each slice's
  summary and the decisions it made before asking for the next one.
- **Concurrency.** Claude wrote the parallel booking and cancellation tests and then
  proved they could fail, by temporarily swapping in naive implementations that
  oversold (20 tickets for 5 seats) or double-restored seats.
- **Debugging.** Problems it found and fixed along the way included Pydantic checking a
  regex before uppercasing, a hanging concurrency test (an ORM session shared across
  threads), a CHECK constraint that could overflow 32-bit integers, and a file
  truncated by a Windows text encoding.
- **Frontend, screenshots and docs.** It built the React pages test-first for the key
  interactions, verified the frontend's real payloads against the running API, took
  the screenshots with a headless browser against seeded test data, and drafted this
  README.

### Reflection

> **Note to the author: rewrite this section in your own words before submitting.**

Working with an AI agent changed where my time went: less typing, more deciding. The
most valuable step was the first one, making it list the ambiguities in the brief
instead of guessing, because every answer became a test. Strict TDD turned out to suit
AI work well: a failing test is an unambiguous instruction, and the tests caught the
AI's own mistakes, including a recursive call introduced during a refactor.

It still needed supervision. It initially reached for Docker and extra libraries until
I set constraints, and it built the booking endpoint at the wrong path from memory
(`/events/:id/bookings` instead of the brief's `/events/:id/book`). It only caught this
when I asked it what was left according to the PDF, and then fixed it test-first.

The lesson I take away is that AI makes it cheap to produce a lot of plausible code,
so the human's job shifts to setting constraints, checking the work against the actual
requirements, and insisting on evidence such as tests that are shown to fail.
