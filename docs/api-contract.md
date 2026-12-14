# Los Inmaduros Rollers Madrid — API Contract

> **Single source of truth** for the Express → FastAPI migration. The FastAPI backend must honor
> this contract (routes and shapes) so the frontend keeps working without changes.
> Obtained by reverse-engineering the Express V2 backend and verified against the frontend.
> Version: post-presentation (Dec 2026) · decisions D1–D27 (master list in Notion) · goal: complete
> the migration and go to production. Modules NOT yet ported (they answer 404/405 in FastAPI today):
> reviews, favorites, config and the rest of photos (everything except `POST /api/photos` cover).

## Contract conventions

- **Base URL:** everything hangs under `/api` (the frontend uses `NEXT_PUBLIC_API_URL`, e.g. `http://localhost:4000/api`).
- **Envelope:** every response has the shape `{ "success": bool, "data": ..., "message"?: str, "count"?: int, "pagination"?: {...} }`. The frontend depends on it (`ApiResponse<T>`). **Do not change.**
- **Error envelope** (D13, approved 2026-07-08, deliberate improvement over Express): error responses are
  `{ "success": false, "message": str }`, plus `"errors": { "<field>": ["<msg>", ...] }` on validation
  errors (400). Express used the field `error`, but the frontend's `ApiErrorResponse` reads `message`
  — so with Express the real error texts never reached the UI (it always fell back to a generic
  "An error occurred"). Emitting `message` fixes that latent bug with ZERO frontend changes.
- **Auth:** Clerk. JWT in `Authorization: Bearer <token>`. In FastAPI: `get_current_user` dependency.
- **Protection levels:** *Public* (no token) · *Auth* (logged in) · *Auth + ADMIN* (admin role) ·
  *(in service)* = the fine-grained permission (organizer / owner / organizer-or-admin) is checked
  in the service layer returning 403, not in the route.
- **Status codes:** 400 validation/invalid state · 401 no identity · 403 no permission · 404 not found · 409 conflict/duplicate.

## Infrastructure / global

| Method | Route | What it does | Auth |
|---|---|---|---|
| GET | `/health` | Healthcheck + DB ping | Public |
| GET | `/api-docs` | API docs (in FastAPI: automatic OpenAPI) | Public |
| GET | `/api-docs.json` | OpenAPI spec as JSON | Public |

## auth — `/api/auth`

| Method | Route | What it does | Auth |
|---|---|---|---|
| GET | `/api/auth/me` | **D26, addition over Express** (Fase 7; first labelled D25 in commit `dc7df20`, renumbered because D25 was already taken in Notion by the frontend ESLint fix): returns the local `User` row of the current session (`UserOut`: `id`, `clerkId`, `email`, `name`, `lastName`, `imageUrl`, `role`, `createdAt`, `updatedAt`). **No rate limiter** — unlike its neighbor below, this is a plain read the frontend calls on every page load (React Query dedupes/caches it) | Auth |
| POST | `/api/auth/test-token` (with `authLimiter`) | **DEV ONLY** (D1): generates a Clerk JWT from an email (404 in production; 400 without email or with an invalid email format — EmailStr, deliberate improvement approved in D3 session; 404 if the email does not exist in Clerk) | Public |

**Why `/me` exists:** the browser cannot query the database, only this API. `routeCall.organizerId`
is our internal UUID, but the browser only has the Clerk identity (`clerkId`, e.g. `user_2abc...`)
handed to it locally by the Clerk SDK — the two never match. And `role` never appeared in any
response schema (every embedded user across the API uses the public slice below). `/me` closes
both gaps so the frontend can decide, client-side, whether to render "Edit"/"Delete"/admin-only UI
— **it is a UX convenience, not a security boundary**: the service layer still enforces
organizer/admin permissions server-side (403) regardless of what the UI shows.

`UserOut` is a **PRIVATE** shape (carries `email` and `role`): it is returned ONLY here, never for
a user embedded in a public response. Every other endpoint that embeds a user (review author,
route-call organizer, attendee) uses `UserPublicOut` = `{id, name, imageUrl}`.

## webhooks — `/api/webhooks` (D14, addition over Express)

| Method | Route | What it does | Auth |
|---|---|---|---|
| POST | `/api/webhooks/clerk` | Clerk server-to-server notification. On `user.updated`, refreshes the local mirror of the user (email/name/lastName/imageUrl); other event types are acknowledged and ignored. 200 processed/ignored; 401 invalid svix signature; 404 if `CLERK_WEBHOOK_SECRET` is not configured (feature disabled). Never creates users (first login owns creation). | svix signature |

The frontend never calls this route; it exists for Clerk only. Activation requires configuring
the endpoint URL + `user.updated` subscription in the Clerk dashboard and setting
`CLERK_WEBHOOK_SECRET` in the deployment environment.

## routes — `/api/routes`

| Method | Route | What it does | Auth |
|---|---|---|---|
| GET | `/api/routes` | Lists all predefined routes, ordered by name, with average rating and counts (_count) | Public |
| GET | `/api/routes/:slug` | Detail by slug (+ paginated reviews via `reviewsPage`/`reviewsLimit`, limited ACTIVE-only photos, average rating) | Public |

**Read-only** module: routes are seed data; there is no CRUD through the API in the MVP.

## route-calls — `/api/route-calls`

| Method | Route | What it does | Auth |
|---|---|---|---|
| POST | `/api/route-calls` | Creates a route call (predefined or custom route); born `SCHEDULED` | Auth (+ `creationLimiter`) |
| GET | `/api/route-calls` | List with filters (`status`, `upcoming`, `pace`, `routeId`, `organizerId`, `month` YYYY-MM) + pagination | Public |
| GET | `/api/route-calls/:id` | Detail (organizer, meeting points, paces, CONFIRMED attendees with user, total attendance `_count`). **D17**: the nested `route`/`organizer` use the same slices as the list — Express additionally emitted `route.description` and `organizer.lastName` there, but the frontend never read them | Public |
| PATCH | `/api/route-calls/:id` | Edits `title`/`description`/`image`/`dateRoute`/`paces` (partial update). Organizer only; **editable only while `SCHEDULED`**. **D16**: was `PUT` in Express; renamed to PATCH (true partial-update semantics), `dateRoute`, when present, must be in the future (same rule as create; Express skipped it on update), and `ONGOING` is no longer editable (Express allowed it) — safe because the frontend never called it. Explicit `null`: `title`/`dateRoute`/`paces` reject it (400, NOT NULL); `image` also rejects it (a route call always has a cover — invariant from create); `description` accepts it to clear the field | Auth (organizer, in service) |
| PATCH | `/api/route-calls/:id/cancel` | Cancels → `CANCELLED` (record is kept). Not if already cancelled or completed | Auth (organizer or ADMIN, in service) |
| DELETE | `/api/route-calls/:id` | Hard delete. **Only if it has no attendances** (otherwise → 400 "cancel it instead"). Cascades over meeting points | Auth (organizer or ADMIN, in service; UI shows it to ADMIN only, D4) |

Creation rules: future `dateRoute` required; without `routeId` → `title` required; `paces` 1–7
from the enum (ROCA, CARACOL, GUSANO, MARIPOSA, EXPERIMENTADO, LOCURA_TOTAL, MIAUCORNIA);
`meetingPoints` 1–2 with exactly one PRIMARY (location, when present, must be a Google Maps URL).

Check order on update/cancel/delete (**D18**): `404 → permission (403) → state (400)`, uniform
across the three endpoints (Express checked state before permission on update only; unified
because permission-before-business-rules is the standard and the frontend never called these).

## attendances

Nested under `/api/route-calls/:routeCallId/attendances`:

| Method | Route | What it does | Auth |
|---|---|---|---|
| GET | `.../attendances/check` | Am I attending? → `isAttending` (true only if CONFIRMED). **D20**: 404 if the route call does not exist — Express skipped this check and answered `{isAttending:false}`; aligned with its POST/DELETE/list siblings (deliberate improvement, verified zero frontend impact: the hook degrades to `false` on error) | Auth |
| POST | `.../attendances` | Join → CONFIRMED. 400 if the route call is CANCELLED/COMPLETED; 409 if already joined; reactivates a previously CANCELLED one. **D19**: returns the flat attendance (`id, routeCallId, userId, status, createdAt, updatedAt`) — Express embedded `routeCall`+`user`, but the frontend's toggle mutation never reads this body | Auth (+ `creationLimiter`) |
| DELETE | `.../attendances` | Cancels my attendance → CANCELLED (record kept). 404 if I have none; 400 if already cancelled. **D19**: same flat attendance body as POST (Express emitted a mini `routeCall`; also unread) | Auth |
| GET | `.../attendances` | Lists attendees (CONFIRMED only), oldest join first, each with its `user`. **D19**: the user slice is `UserPublicOut` (id, name, imageUrl) — Express also emitted `lastName` here, dropped (unread by the frontend, and unifies with the route-call detail's embedded attendees) | Public |

Flat under `/api/attendances`:

| Method | Route | What it does | Auth |
|---|---|---|---|
| GET | `/api/attendances/my-attendances` | My CONFIRMED attendances, soonest `dateRoute` first, each with the full route call embedded (`RouteCallOut`: route, organizer, meeting points, `_count`). Currently unused by the frontend (kept for the future profile page) | Auth |

Uniqueness per (routeCallId, userId); re-joining reuses the same record (an UPDATE of the
CANCELLED row to CONFIRMED, never a second INSERT).

`:routeCallId` — and route-calls' `:id` — is validated as a UUID: a malformed id is a 400,
not a 404 (mirrors Express' Zod `.uuid()`). The route-calls endpoints previously answered 404
on a non-UUID (typed as `str`); aligned to UUID in the attendances session.

## reviews

Nested under `/api/routes/:routeId/reviews` (by the route's **UUID id**, not its slug):

| Method | Route | What it does | Auth |
|---|---|---|---|
| GET | `/api/routes/:routeId/reviews` | Route's reviews, paginated, newest first. 404 if the route does not exist | Public |
| POST | `/api/routes/:routeId/reviews` | Creates a review: integer `rating` 1–5 required, optional `comment` ≤500. One per user and route (repeat → 409). Attendance NOT required | Auth (+ `creationLimiter`) |

Flat under `/api/reviews`:

| Method | Route | What it does | Auth |
|---|---|---|---|
| GET | `/api/reviews/my-reviews` | My reviews (with their route), newest first | Auth |
| PUT | `/api/reviews/:reviewId` | Edits rating/comment. **Author only** | Auth (author, in service) |
| DELETE | `/api/reviews/:reviewId` | Deletes. **The author or an ADMIN** (D5: improvement over Express, which only allowed the author) | Auth (author or ADMIN, in service) |

## favorites

Nested under `/api/routes/:routeId/favorites`:

| Method | Route | What it does | Auth |
|---|---|---|---|
| POST | `/api/routes/:routeId/favorites` | Adds to favorites (201, message "Route added to favorites successfully"). 404 "Route not found"; 409 "Route is already in your favorites" (also when two concurrent requests race on the unique index). **D27**: returns the flat favorite (`id, routeId, userId, createdAt`) — Express embedded a `route` slice the frontend never reads. **D27**: no rate limiter (Express had `creationLimiter`; the contract never listed it, and IP keying would 429 a group sharing a wifi — see T-61) | Auth |
| DELETE | `/api/routes/:routeId/favorites` | Removes from favorites (200, message "Route removed from favorites successfully", no `data`). 404 "Favorite not found" if it was not favorited (the route itself is not checked, as in Express) | Auth |

Flat under `/api/favorites`:

| Method | Route | What it does | Auth |
|---|---|---|---|
| GET | `/api/favorites` | My favorites, newest first, with `count`. **D27**: each item embeds `route` with the SAME shape as a catalogue item (`RouteListItem`: every route column + `averageRating` + `_count` of 4) — a superset of Express' slice (additive, nothing removed), so a future "my favorites" page can reuse the catalogue card. Currently unused by the frontend | Auth |
| GET | `/api/favorites/check/:routeId` | `{ isFavorite: bool }`. 404 "Route not found" if the route does not exist | Auth |

Uniqueness per (routeId, userId). `:routeId` is validated as a UUID (400 on a malformed id, mirroring
Express' Zod `.uuid()` — same as D20).

## photos — `/api/photos`

| Method | Route | What it does | Auth |
|---|---|---|---|
| POST | `/api/photos` | Uploads a photo (multipart, field `image`; optional `caption` ≤500; required `context`). Born `ACTIVE` (D2) | Auth (+ `creationLimiter`) |
| GET | `/api/photos` | Listing with filters (`context`, `routeId`, `routeCallId`, `status`, pagination); ACTIVE only by default | Public |
| GET | `/api/photos/my-photos` | My photos (every status except DELETED, with their moderation status) | Auth |
| GET | `/api/photos/pending-review` | Moderation queue (ACTIVE not yet reviewed) | Auth + ADMIN |
| PATCH | `/api/photos/:id/approve` | Marks as reviewed (stays visible) | Auth + ADMIN |
| PATCH | `/api/photos/:id/reject` | → REJECTED (hidden), accepts a moderation note. 400 if already DELETED | Auth + ADMIN |
| DELETE | `/api/photos/:id` | Soft-delete → DELETED (record kept) | Auth (author or ADMIN, in service) |
| GET | `/api/photos/routes/:slug/gallery` | A route's gallery (ACTIVE only). **Note: hangs under /api/photos** (P2, D3) | Public |
| GET | `/api/photos/route-calls/:id/gallery` | A route call's gallery (ACTIVE only) (P2, D3) | Public |
| PATCH | `/api/photos/route-calls/:id/cover-photo` | Route call cover photo (multipart). Organizer only | Auth (organizer, in service) |

**Upload permissions by `context`:**
- `ROUTE_GALLERY` (requires `routeId`): any registered user; the route must exist.
- `ROUTE_CALL_GALLERY` (requires `routeCallId`): only attendees with a CONFIRMED attendance.
- `ROUTE_CALL_COVER` (requires `routeCallId`): the organizer only.
- Never `routeId` and `routeCallId` at the same time (400).

Statuses: ACTIVE, FLAGGED (reserved, unused), REJECTED, DELETED.

## config — `/api/config`

| Method | Route | What it does | Auth |
|---|---|---|---|
| GET | `/api/config` | Constants: predefined `meetingPoints`, `routePaces` (emoji+label+description), `routeLevels` (BEGINNER, INTERMEDIATE, ADVANCED, EXPERT) | Public |

## Cross-cutting business rules

- **route-calls:** born SCHEDULED; `SCHEDULED → ONGOING → COMPLETED` is driven by a scheduler
  (APScheduler). The only human transition is cancelling. There is no way out of COMPLETED/CANCELLED.
- **Cancel ≠ delete:** cancelling changes the status and keeps the record; deleting is destructive
  and blocked when there are attendees.
- **Photo moderation (D2):** publish-then-moderate. Public galleries show ACTIVE only.
- **Route average rating:** computed from the reviews, not stored.
- **Telegram notification (D9):** on route-call creation, optional and env-gated; fired in the
  background and never allowed to break the creation itself.

## Decision log

| ID | Decision |
|---|---|
| D1 | Replicate `POST /api/auth/test-token` (dev-only) for Postman/pytest testing |
| D2 | Photo moderation = publish-then-moderate for the MVP |
| D3 | Gallery endpoints: migrated last within the photos module (P2) |
| D4 | Route-call delete: ADMIN-only in the UI; the backend keeps organizer-or-admin |
| D5 | Review delete: author or ADMIN (improvement over Express); editing stays author-only |
| D6 | No native Clerk↔Supabase integration, no RLS; Storage uses the service role key server-side |
| D7 | Synchronous backend: `def` routes + sync SQLAlchemy (no asyncpg/AsyncSession) |
| D8 | Frontend: pnpm yes; Vite as build no (Next ships Turbopack); Vitest + Testing Library (P2) |
| D9 | Telegram notification without N8N: direct Bot API (`sendPhoto`/`sendMessage`) in `shared/notifications.py` with BackgroundTasks; P2, disabled by default; cleans Tiptap HTML and truncates the caption to 1024 chars |
| D13 | Error envelope uses `message` (+ `errors` on 400 validation) instead of the Express `error` field — see "Error envelope" above |
| D14 | Clerk webhook `POST /api/webhooks/clerk` (`user.updated`, svix-verified) keeps the local users mirror fresh; approved in the D3 session (fixes stale name/image after profile edits in Clerk) |
| D15 | Backend deployed on Render free tier (Frankfurt) from `main`; Supabase Session pooler DSN |
| D16 | Route-call edit is `PATCH /api/route-calls/:id` (was PUT); future `dateRoute`; only `SCHEDULED` editable |
| D17 | Route-call detail uses the same `route`/`organizer` slices as the list |
| D18 | Route-call management check order: 404 → permission (403) → state (400) |
| D19 | Attendance POST/DELETE return the flat attendance; attendee list uses `UserPublicOut` |
| D20 | `GET .../attendances/check` 404s on a missing route call; route-call ids validated as UUID |
| D21 | Keep-alive: external pinger on `/health` + idempotent catch-up scheduler |
| D22 | Telegram notification also on route-call edit |
| D23 | Telegram notification also on route-call delete (no link) |
| D24 | Structured Spanish template for the create Telegram caption |
| D26 | `GET /api/auth/me` returns the private `UserOut` of the current session (see auth section) |
| D27 | Favorites: POST returns the flat favorite; the list embeds `route` as a catalogue `RouteListItem`; no rate limiter on POST |

(D10–D12 and D25 are workflow/frontend-scope decisions, recorded in Notion. D25 = frontend ESLint
downgrade to `^9.39.5`.)

## Target stack

| Piece | Express V2 (current) | FastAPI (target) |
|---|---|---|
| Framework | Express 5 + TypeScript | FastAPI (Python) |
| ORM + migrations | Prisma | SQLAlchemy 2.0 (sync) + Alembic |
| Validation | Zod | Pydantic v2 |
| Auth | Clerk (`@clerk/express`) | Clerk (`clerk-backend-api`, `authenticate_request`) |
| Storage | Supabase Storage + multer (anon key) | supabase-py + `UploadFile` (service role key) |
| Scheduler | node-cron | APScheduler |
| Rate limiting | express-rate-limit | slowapi |
| Docs | Swagger | Automatic OpenAPI |
| Tests | Jest (~40% coverage, some broken) | pytest + httpx (broad coverage, a requirement) |
| DB | PostgreSQL (Supabase) | PostgreSQL (Supabase) — same one, unchanged |
