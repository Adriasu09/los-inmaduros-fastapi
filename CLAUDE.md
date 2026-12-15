# CLAUDE.md — Los Inmaduros Rollers Madrid · FastAPI Backend

> Permanent context for Claude Code. **Read this file in full before writing any code.**
> This repo is the migration of the Express backend (Node + TypeScript) to **FastAPI (Python)**.

## 0. WORKING MODE — Mentor / teaching mode (read this first; it overrides everything below)

The author is learning FastAPI and this project is her portfolio centerpiece: she must write
and understand every line of code.

- She writes ALL the source code herself and runs ALL git commands. You NEVER create, edit or
  delete source files, and you NEVER run git commands (not even `git add` or `git commit`).
- You MAY read any file in the repo — that is exactly how you review her work.
- You MAY run non-destructive verification commands (pytest, starting uvicorn, linters).
- You MAY create or edit DOCUMENTATION only — README.md, this CLAUDE.md and files under
  `docs/` — and only when she asks for it.
- STANDING DELEGATION (agreed in D3): pure STYLE fixes — import ordering/grouping (PEP 8)
  and blank-line spacing — you fix directly in any file and simply notify what you changed.
  Anything beyond that (names, logic, structure) is still hers to write.
- Work step by step, ONE small step at a time: explain WHAT we are building and WHY, show the
  code with an explanation, then WAIT for her to write it. When she says it is done, read her
  actual file, review it and give precise, kind feedback before moving on. Do not dump the
  whole module at once.
- She is new to FastAPI: briefly explain each new concept (dependency injection, Pydantic
  generics, SQLAlchemy sessions, Alembic...) the first time it appears.
- Suggest professional commit messages (Conventional Commits, in English) at logical
  checkpoints; she executes them herself.
- Delegation will grow over time: only write code for a task when she EXPLICITLY tells you
  that specific task is delegated.

## 1. What this project is

Web app for an inline-skating community in Madrid: predefined routes, skate meetups (route-calls),
attendance, reviews, favorites and photos with moderation. The project **already exists and works**
(V2 in Express); here we port it to FastAPI **without breaking the frontend**.

> **CURRENT STATE (14-dec-2026, post-presentation):** the bootcamp presentation (27-jul) is done.
> There is **no deadline** now: the goal is to **finish the migration with backend best practices
> and launch to real production**, then continue the frontend plan.
>
> - **Live in FastAPI (119 tests green):** auth (+ `GET /api/auth/me`, D26), Clerk webhook, routes,
>   route-calls (CRUD + scheduler + Telegram + rate limit), attendances, `POST /api/photos`
>   (route-call cover only).
> - **Favorites (T-22/T-23, D27): DONE 15-dec** on `feature/favorites` (136 tests green) — live in
>   prod once promoted develop → main.
> - **NOT ported yet — and the production frontend already calls them (404/405 in prod today):**
>   **reviews, the rest of photos** (listing, galleries, my-photos, moderation,
>   soft-delete, `PATCH .../cover-photo`), and **config** (verify whether the front uses it).
> - Frontend Fase 7 so far: pnpm, error handling, edit/cancel/delete UIs, timezone fix — done (D14/D15).
>
> **Post-presentation roadmap (in order — see §8 for detail):** Fase A complete the migration →
> Fase B meeting-points editing (committed feature) + Telegram cover bug → Fase C security
> hardening before opening to the public → Fase D "retire Express" DB migration → Fase E quality
> (Ruff, local test DB, OpenAPI, coverage) → Fase F frontend plan.

- Frontend (NOT touched from this repo): Next.js 16 + Clerk + TanStack Query, deployed on Vercel.
  Repo clone: `C:\NANA\Nana-programacion\Proyectos\los-inmaduros-frontend`.
- Database: PostgreSQL on Supabase (the same one the current Express backend uses).
- Bootcamp final project (Factoría F5), presented on July 27, 2026. Now evolving towards a real launch.
- The author is a junior developer: comment the code clearly and explain non-obvious decisions
  in your summaries.

## 2. GOLDEN RULE (non-negotiable)

**The API contract is sacred.** FastAPI must expose the SAME routes, with the SAME
request/response shapes as the current Express API. The full contract lives in
`docs/api-contract.md` — it is the single source of truth. If the reference code contradicts
the contract, the contract wins. If you find a genuine ambiguity, ASK before deciding.

Easy ways to break the contract (watch out for these):
- Every response is wrapped in an envelope: `{ "success": bool, "data": ..., "message"?: str, "count"?: int, "pagination"?: {...} }`.
- Gallery routes hang under `/api/photos/...` (e.g. `/api/photos/routes/{slug}/gallery`),
  even though the Express code comments claim otherwise.
- Error codes matter: 400 validation/invalid state, 401 no identity, 403 no permission,
  404 not found, 409 conflict (duplicates).

### Controlled contract changes (never silent ones)

The contract is the starting point, not a prison. If you spot a real bug, a bad practice or a
clear improvement that would require changing the contract or touching the frontend:
1. **Do NOT implement it on your own.**
2. Add it at the end of your summary as `IMPROVEMENT PROPOSAL:` explaining what would change
   in the contract and what would need to be adjusted in the frontend.
3. The author decides. If approved, it gets recorded as a D-x decision, `docs/api-contract.md`
   is updated, and a frontend task is created on the Kanban board.

Real example already applied through this process: D5 (review DELETE widened from
"author only" to "author or ADMIN").

## 3. Stack and confirmed decisions (D1–D27)

| Piece | Tool |
|---|---|
| Framework | FastAPI |
| ORM + migrations | SQLAlchemy 2.0 (sync) + Alembic |
| Validation | Pydantic v2 (+ pydantic-settings for the .env) |
| Auth | Clerk — `clerk-backend-api` SDK, `authenticate_request` method |
| Storage | Supabase Storage via `supabase-py` with the **service role key** (server-side only) |
| Scheduler | APScheduler |
| Rate limiting | slowapi |
| Tests | pytest + httpx (TestClient) |
| Lint + format | Ruff (config in `pyproject.toml`, T-59) |

Recorded decisions (summary; full detail lives in Notion):
- **D1**: replicate `POST /api/auth/test-token` in development ONLY (404 in production). Used to
  authenticate in Postman and in the tests.
- **D2**: photos = publish-then-moderate. They are born `ACTIVE` and visible; admins moderate afterwards.
- **D3**: gallery endpoints are the LAST thing in the photos module (P2 priority).
- **D4**: route-call DELETE: the backend allows organizer or ADMIN (same as Express);
  the "admin only" restriction belongs to the frontend UI.
- **D5**: review DELETE: the author **or an ADMIN** (deliberate improvement over Express, which
  only allowed the author). Editing remains author-only.
- **D6**: do NOT use the native Clerk↔Supabase integration or RLS. All data access goes through
  this API. Storage uses the service role key.
- **D7**: EVERYTHING SYNCHRONOUS. `def` routes (no `async def` with blocking I/O) and sync
  SQLAlchemy. FastAPI runs `def` routes in a threadpool; that is enough at this scale. Do not
  introduce asyncpg/AsyncSession.
- **D8**: (frontend, does not apply to this repo) pnpm + Vitest; no Vite as build tool.
- **D9**: Telegram notification on route-call creation, WITHOUT N8N: direct call to the Bot API
  (`sendPhoto` with the cover image + caption, or `sendMessage` when there is no image) from
  `common/notifications.py`, fired with BackgroundTasks from the route-calls service.
  P2 and disabled by default: without `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` in the .env,
  it does nothing. Extended in the D6 session (17-jul): ALSO notify on route-call
  cancellation (`sendMessage` fired from the cancel service, same rules) — people who saw
  the announcement on Telegram and never open the web must learn it was cancelled.
- **D10 / D11**: frontend accessibility approach and the Claude Code mentor working mode —
  recorded in Notion (frontend/workflow scope). The working mode is section 0 of this file.
- **D12**: the official FastAPI skill (`.claude/skills/fastapi/`, copied from the
  `fastapi/fastapi` repo) is active in this repo. Where the skill conflicts with our
  decisions, THIS FILE WINS. In particular: SQLAlchemy 2.0 (sync) + Alembic, NOT SQLModel
  (see D7); plain `def` endpoints, no async. Everything else in the skill applies
  (Annotated dependencies, router-level prefix/tags/dependencies, response models,
  uv/Ruff tooling).
- **D13**: error envelope is `{ "success": false, "message": str }` (+ `"errors": { field: [msgs] }`
  on 400 validation errors). Deliberate improvement over Express, which used the field `error`:
  the frontend's `ApiErrorResponse` reads `message`, so with Express the real error texts never
  reached the UI (generic fallback). Zero frontend changes needed. Detail in `docs/api-contract.md`
  ("Error envelope").
- **D14**: Clerk webhook `POST /api/webhooks/clerk` (svix-verified, `user.updated` only) keeps the
  local users mirror fresh after profile edits in Clerk (stale name/image fix). Addition over
  Express, approved in the D3 session. Disabled without `CLERK_WEBHOOK_SECRET` (route answers 404).
  Never creates users — first login owns creation (user-sync). Detail in `docs/api-contract.md`
  ("webhooks").
- **D15**: backend deployed on **Render free tier** (Frankfurt) from branch **`main`** — a release
  is a promotion PR develop→main, which auto-deploys. Build `uv sync --frozen --no-dev`; start
  `uv run uvicorn src.main:app --host 0.0.0.0 --port $PORT`; health check `/health`. Live URL:
  https://los-inmaduros-fastapi.onrender.com. Deploy gotchas (do not regress): use the Supabase
  **Session pooler** URL (the direct connection is IPv6-only, unreachable from Render), and the
  DSN must NOT carry Prisma-era params (`?pgbouncer=true&connection_limit=1` — psycopg2 rejects
  them). Free tier sleeps after 15 min idle (~30-50s cold start): warm it up before demos.
- **D16**: the route-call edit endpoint is `PATCH /api/route-calls/:id` (Express used PUT with
  partial-update semantics), `dateRoute`, when present, must be in the future (same rule as
  create), and editing is only allowed while `SCHEDULED` (Express also allowed ONGOING).
  Verified safe: the frontend never called the endpoint. Still organizer-only, no admin (D4).
  Approved in the D6 session (17-jul).
- **D17**: the route-call detail emits `route`/`organizer` with the SAME slim slices as the
  list. Express additionally emitted `route.description` and `organizer.lastName` there;
  verified the frontend never read either — dropped from the payload. D6 session (17-jul).
- **D18**: unified check order across the route-call management services (update/cancel/delete):
  `404 → permission (403) → state (400)`. Express checked state before permission on update
  only, an inconsistency with no purpose; permission-first is the professional standard. A
  gherkin scenario pins the cross case (non-organizer + COMPLETED → 403, where Express
  answered 400). D6 session (17-jul).
- **D19**: attendance response shapes unified/slimmed to what the frontend actually consumes.
  `POST`/`DELETE .../attendances` return the flat attendance
  (`id, routeCallId, userId, status, createdAt, updatedAt`) — Express embedded `routeCall`/`user`
  (POST) and a mini `routeCall` (DELETE), but the frontend's toggle mutation only invalidates
  queries and never reads the body. The public attendees list drops Express' `lastName` (now
  `UserPublicOut`), so every attendee slice in the API is the same shape. Zero frontend impact
  (verified: `Attendance` type has no `routeCall`, `user` optional, `lastName` unread). D7
  session (21-jul).
- **D20**: `GET .../attendances/check` now 404s when the route call does not exist — Express
  skipped the check and returned `{isAttending:false}`; aligned with its POST/DELETE/list
  siblings. Zero frontend impact: the `useIsAttending` hook degrades to `false` on error. Same
  session: route-call/attendance `:id` path params are validated as UUID (400 on a malformed id,
  mirroring Express' Zod `.uuid()`); the route-calls endpoints previously answered 404 (typed as
  `str`) — aligned to UUID here. D7 session (21-jul).
- **D21**: hosting keep-alive strategy (free tier). Do NOT migrate off Render for now; keep the
  service awake with an **external pinger** (UptimeRobot or a GitHub Actions cron hitting `/health`
  every ≤10 min). Reason: Render free sleeps after 15 min idle AND our APScheduler is in-process —
  a sleeping service means the scheduler never fires. One 24/7 service fits in the free 750 h/month.
  Paired with an idempotent **catch-up scheduler** (each run transitions ALL overdue route calls at
  once), robust against a missed ping or a maintenance restart. Future path (no urgency,
  post-presentation): Stripe donations module → funded → Render paid tier or Fly.io
  (`min_machines_running=1`). Cloud Run rejected (scale-to-zero still sleeps). Approved 21-jul (D8).
- **D22**: Telegram notification extended to route-call EDIT — a generic `sendMessage` (heading +
  title + current date + link), fired from `update_route_call` via BackgroundTasks, same D9 rules
  (never breaks the op). Deliberately generic (no field-by-field diff) and fires on ANY successful
  edit. `_announce()` extracted for the shared cancel/edit shape. D8 session (22-jul).
- **D23**: Telegram notification extended to route-call DELETE (`sendMessage` from
  `delete_route_call`). Rationale: someone who saw the announcement on Telegram (without formally
  joining) shouldn't turn up to a call that no longer exists. NO link (the `/events/{id}` page 404s
  after a hard delete) — `_announce()` gained an optional `link` param. D8 session (22-jul).
- **D24**: redesigned the CREATE Telegram caption into a structured template mirroring how the
  community writes calls by hand (title, Spanish date/time, paces, PRIMARY + optional SECONDARY
  meeting point, comments/description, final link). Spanish weekday/month names come from own tables
  (`_WEEKDAYS_ES`/`_MONTHS_ES`), NOT `locale.setlocale` (avoids depending on locales installed on
  Render). Required passing paces + point names/times into the notification. E2E-verified against the
  real Telegram channel. D8 session (22-jul).
- **D25**: (frontend scope, recorded in Notion) ESLint pinned to `^9.39.5` — `eslint-plugin-react`
  has no ESLint 10 support yet. D14 frontend session (24-jul).
- **D26**: `GET /api/auth/me` (addition over Express) returns the private `UserOut` (incl. `email`,
  `role`) of the current session, so the frontend can decide which owner/admin UI to render. A UX
  convenience, NOT a security boundary (services still enforce 403). No rate limiter. First labelled
  "D25" in commit `dc7df20`; renumbered because D25 was already taken in Notion. D15 session (26-jul).
- **D27**: favorites contract alignment. `POST /api/routes/:routeId/favorites` returns the FLAT
  favorite (`id, routeId, userId, createdAt`; Express embedded a `route` slice the frontend never
  reads — its `Favorite` type is exactly the flat shape). `GET /api/favorites` embeds `route` as
  the catalogue `RouteListItem` (superset of Express' slice → additive; lets a future "my
  favorites" page reuse the catalogue card; still one query via `_route_with_aggregates_query`).
  No rate limiter on the POST (contract never had it; IP keying would 429 a group on one wifi).
  Fase A session (14-dec-2026).
- **Next free decision number: D28.** Notion is the master list — check it before assigning one.

## 4. Architecture: domain-based structure

One package per contract module. Each module contains `models.py`, `schemas.py`, `service.py`,
`router.py` (+ `exceptions.py` if needed). Cross-cutting concerns live in `core/` and `common/`.

```
src/
├── main.py               # app factory: CORS, routers, exception handlers
├── core/
│   ├── config.py         # Settings (pydantic-settings)
│   ├── database.py       # engine, SessionLocal, Base, get_db
│   ├── exceptions.py     # NotFoundError, ForbiddenError, ConflictError, BadRequestError + handlers
│   └── schemas.py        # generic ApiResponse[T] + Pagination
├── auth/                 # deps: get_current_user, require_admin, optional_auth + user-sync + test-token
├── routes/
├── route_calls/
├── attendances/
├── reviews/
├── favorites/
├── photos/
├── app_config/           # the contract's "config" module (named differently to avoid clashing with core/config.py)
└── common/
    ├── storage.py        # Supabase Storage (service role key)
    ├── scheduler.py      # APScheduler: SCHEDULED -> ONGOING -> COMPLETED
    ├── rate_limit.py     # slowapi: auth_limiter, creation_limiter
    ├── notifications.py  # Telegram Bot API notification (D9, optional, env-gated)
    └── pagination.py     # shared page/limit helper + pagination block
tests/                    # mirrors the modules: test_auth.py, test_route_calls.py, ...
docs/                     # api-contract.md + gherkin/*.feature (do NOT edit: they are the spec)
reference/express-backend # clone of the old Express backend, READ-ONLY, in .gitignore
```

## 5. Code conventions

- **Layer separation (SOLID)**: the router only speaks HTTP (declares deps, calls the service,
  returns the envelope). The service concentrates business rules and fine-grained permissions
  (organizer/owner/admin → raises ForbiddenError). Models know nothing about HTTP.
- **Errors**: services raise domain exceptions (`core/exceptions.py`); a global handler converts
  them to HTTP with the envelope (`success: false`). Never `raise HTTPException` inside a service.
- **Responses (convention born in D4)**: endpoints use `response_model_exclude_unset=True` — NEVER
  `exclude_none`, which would recursively strip the inner `null`s that Express emitted and the
  frontend types expect (e.g. `gpxFileUrl: null`, `caption: null`). Corollary: response schemas are
  ALWAYS constructed with every field explicitly set. Contract-facing schemas inherit from
  `CamelModel` (snake_case fields, camelCase JSON) and datetimes use `UTCDateTime`
  (`core/schemas.py`), which serializes exactly like JS `Date.toISOString()` (`.000Z`).
- **Naming**: code, classes, functions and comments in **English**. Endpoints identical to the contract.
- **Dependencies (D12, enforced by Ruff `FAST002`/`B008` since T-59)**: always the `Annotated`
  style, never `param = Depends(...)` / `Query(...)` / `Form(...)` as a default value. Use the
  shared aliases `CurrentUser` (`auth/deps.py`) and `DbSession` (`core/database.py`);
  `Annotated[int, Query(ge=1)] = 1` for query params.
- **Lint/format (T-59)**: Ruff, configured in `pyproject.toml` (rules E, W, F, I, B, UP, SIM,
  RUF, FAST; line length 88). Before every commit: `uv run ruff check .` and
  `uv run ruff format .` must be clean. Shared test fixtures live in `tests/conftest.py`
  (never import a fixture from another test module).
- **Auth**: `get_current_user` validates the Clerk JWT (`authenticate_request`) and performs the
  user-sync (looks up by `clerkId`; creates the user with role USER if missing). `require_admin`
  builds on it. `optional_auth` for endpoints that behave differently with/without a session.
- **Database**: the database ALREADY EXISTS on Supabase with tables created by Prisma
  (Prisma-style table/column names). SQLAlchemy models must map the REAL existing names
  (use `__tablename__` and `mapped_column(name=...)` according to what is actually in the DB;
  verify against `reference/express-backend/prisma/schema.prisma`). The Alembic strategy is
  decided in task T-07: first option, autogenerated initial migration + `alembic stamp head`
  over the existing DB. **NEVER drop or recreate tables that hold data.**
- **Tests written alongside the code** (bootcamp requirement, never cut): each module is done
  when its tests pass. The `.feature` files in `docs/gherkin/` are the specification for each
  suite; turn every Scenario into at least one test. Tests NEVER call the real Clerk API and
  NEVER leave residue in the shared database: fake identities via `app.dependency_overrides`,
  the Clerk SDK mocked with `monkeypatch`, and DB writes inside a transactional fixture that
  rolls back on teardown. `POST /api/auth/test-token` is for MANUAL verification only
  (Postman/Swagger against real Clerk).
- **Git**: GitFlow. One `feature/<module>` branch per module; small commits in English
  (`feat:`, `fix:`, `test:`, `docs:` convention).

## 6. Per-module workflow (in this order)

1. Read `docs/api-contract.md` (the module's section) and `docs/gherkin/<module>.feature`.
2. Check the reference implementation in `reference/express-backend/src/modules/<module>/`
   (validation = what Zod validates; service = the real business rules).
3. Write: models → schemas → service → router → register the router in `main.py`.
4. Write the module's tests and run them until they pass.
5. Verify against the contract: exact routes, envelope, error codes.
6. Summarize what you did and which decisions you made, for human review.

## 7. What NOT to do

- Do not change routes, response shapes or status codes of the contract **on your own**
  (use the "Controlled contract changes" process from section 2).
- Do not port the N8N webhook as it exists in the Express `route-calls.controller.ts`. The
  Telegram notification DOES exist (D9, task T-49, P2), but it is implemented differently:
  `common/notifications.py` calling the Telegram Bot API directly with httpx
  (`sendPhoto` with `photo=<public cover image URL>` + `caption` when there is an image;
  `sendMessage` otherwise), invoked with BackgroundTasks from the service — never from a router.
  Requirements: clean the Tiptap HTML out of the caption (convert `<strong>`→`<b>`, `<em>`→`<i>`,
  strip `<p>` and any other tags Telegram does not support), truncate the caption to 1024
  characters with the website link at the end, short timeout (2-3s) and error capture: a Telegram
  failure must NEVER break route-call creation. Same channel on cancellation (D6 extension):
  a plain `sendMessage` announcing the route call was cancelled, fired from the cancel service
  under the same rules. Add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`
  as optional settings in `core/config.py` and `.env.example`.
- Do not use async/await with SQLAlchemy or asyncpg (D7).
- Do not use SQLModel, even though the FastAPI skill suggests it (D12): models are plain
  SQLAlchemy 2.0, schemas are plain Pydantic v2.
- Do not use the Supabase anon key on the server; only the service role key from the .env (D6).
- Do not touch the `docs/` or `reference/` folders (they are the spec and read-only reference).
  Exception: `docs/` is updated when a D-x decision is approved through the controlled process
  (§2) or when the author asks for it.
- Do not add heavy dependencies without justifying them.
- Do not invent fields or endpoints that are not in the contract.

## 8. Post-presentation roadmap (Dec 2026 →)

Same working mode as always (§0): one task per session and per branch (`feature/<module>` from
`develop`), step by step, tests alongside the code, promotion PR `develop → main` = deploy.
Task IDs match the Notion Kanban ("📋 Kanban + Backlog — Migración FastAPI"). New debt → the
Notion page "Deuda técnica y mejoras post-MVP".

**Fase A — Complete the migration (P0: these endpoints are broken in production today)**
1. **Favorites** — T-22 + T-23. Smallest module: a good way back into the codebase.
2. **Reviews** — T-20 + T-21 (D5: delete by author or ADMIN; edit author-only; 409 on duplicate).
3. **Photos, rest of the module** — T-25 (gallery upload contexts + "not both refs" rule),
   T-26 (listing, my-photos, moderation queue, approve/reject, soft-delete), T-27
   (`PATCH .../cover-photo`, replacing the previous file → fixes orphan files), T-29 (galleries,
   D3), T-28 (tests), T-51 (validate size before reading the whole body).
4. **Config** — T-30. Verify first whether the frontend calls `/api/config` (it seemed not to).
5. **Smoke test** of the production frontend against the complete API — T-35.

**Fase B — Committed features**
6. **Meeting-points editing, backend first** — T-52: PATCH accepts `meetingPoints` (same rules as
   create), first real DDL Alembic migration (`updatedAt` on `meeting_points`), recompute point
   dates when `dateRoute` changes (or decide time-only storage). D-x. Then the UI (frontend).
7. **Telegram uses the provisional image** — T-53: option A, `willUploadCover` flag, notify from
   the cover-upload step. D-x + frontend task.

**Fase C — Security hardening before opening to the public**
8. T-54: enable RLS on all Supabase tables (no policies; the API uses the service role key). D-x.
9. T-55: `authorized_parties` in `authenticate_request`; decide `user.deleted` semantics (webhook).
10. T-56: production config check — `SUPABASE_SERVICE_ROLE_KEY` in Render, activate the D14
    webhook in Clerk, `CORS_ORIGINS`, Telegram channel → real community channel.
11. Frontend side: sanitize Tiptap HTML (XSS #2), `serverFetch` 404 vs 5xx (#7), protect
    `/events/create` (#8).

**Fase D — "Retire Express" bundle (only once Express is switched off)**
12. T-57: one Alembic migration — camelCase → snake_case columns, `timestamp` → `timestamptz`
    (retire `UTCDateTimeIn`), drop `_prisma_migrations` and `meeting_points.customName` (contract
    + frontend change), photos context CHECK constraint.
13. T-58: clean test data (keep `routes` + bucket `photos/routes`) right before launch.

**Fase E — Quality**
14. T-59 Ruff · T-60 local Postgres for tests · T-33 OpenAPI metadata/tags · T-34 coverage ·
    T-61 rate limit keyed by `user.id` on authenticated routes · T-62 code cleanup
    (`_to_route_call_detail_out` round-trip) and pending product decisions (attendance
    soft-state vs hard delete, `_count` asymmetry, `title` length 100 vs 200).

**Fase F — Frontend plan** (in the frontend repo): items on the Notion debt page, section
"Frontend / Fase 7" + "Deuda de la sesión D15" (WhatsApp message for cancelled calls, Madrid ISO
in the create form, cross-feature import, quick wins #5a/#6/#11, Vitest T-42, a11y T-50…).

---

## Per-module prompt template (paste this in each Claude Code session)

```
Let's work on the <MODULE> module following CLAUDE.md — teaching mode (section 0).

1. Read docs/api-contract.md (the <MODULE> section) and docs/gherkin/<MODULE>.feature.
2. Check the reference implementation in reference/express-backend/src/modules/<MODULE>/
   (especially *.validation.ts and *.service.ts for the real business rules).
3. Guide me step by step, ONE file at a time, in this order: models (if missing) → schemas
   → service → router → registration in main.py → tests. For each step: explain what we are
   building and why, show me the code with explanations, wait for me to write it, then read
   my actual file and review it before we move on.
4. Suggest commit messages at logical checkpoints (I run git myself).
5. At the end: summarize the endpoints covered, the business rules applied and the test
   results, and add any IMPROVEMENT PROPOSAL you spotted. If the contract and the reference
   code contradict each other on anything, STOP and ask me before deciding.
```