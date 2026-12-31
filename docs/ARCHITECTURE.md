# LOOPIN: architecture and plan

## 1. System architecture

```
Browser (HTML, CSS, vanilla JS modules)
   |  same origin: pages and /api/v1/*
   |  Local: FastAPI serves both.  Production: Vercel serves pages and
   |  forwards /api/* to Render, so the browser still sees one origin.
   v
FastAPI
   api/routes   HTTP only: read the request, call a service, return a response
   api/deps     who is signed in
   schemas      input validation and response shapes (Pydantic)
   services     business rules and transactions
   models       tables (SQLAlchemy)
   core         settings, security, errors, logging, rate limits
   v
PostgreSQL 15+   (schema changes only through Alembic migrations)
```

A request flows: page -> `api.js` -> route -> dependency (auth) -> schema (validate) ->
service (rules, filtered by `user_id`) -> database -> response schema -> page.

## 2. Database

```
users 1--* refresh_tokens
users 1--* categories 1--* items
users 1--* contacts   1--* items
                      1--* transactions 1--* repayments
items 1--0..1 follow_up_details
items 1--* reminders *--1 transactions
reminders 1--* notifications
users 1--* activity_history
```

Every private table has `user_id`. Primary keys are UUIDs.

| Table | Main columns | Purpose |
|---|---|---|
| users | name, email (unique, any case), password_hash, timezone, currency | Accounts |
| refresh_tokens | family_id, token_hash, expires_at, revoked_at | Sessions that can be revoked |
| categories | name (unique per user), color | Grouping |
| contacts | name, email, phone, notes | A person, stored once |
| items | kind, title, description, notes, category_id, contact_id, priority, status, due_date, amount, completed_at | Commitments, tasks, promises, payments, renewals, documents, follow-ups |
| follow_up_details | item_id (PK), last_contacted_on | Extra follow-up field; next follow-up date is `items.due_date` |
| transactions | contact_id, direction, asset_type, amount, currency, item_description, transaction_date, due_date, settled_at | Borrow & Lend |
| repayments | transaction_id, amount, paid_on, note | Partial repayments |
| reminders | title, remind_at, recurrence, recurrence_until, completed_at, item_id or transaction_id | Reminders |
| notifications | reminder_id, scheduled_for, read_at | In-app alerts |
| activity_history | action, entity_type, entity_id, summary | History that survives deletion |

Rules the database enforces itself:

- **Isolation:** links use composite keys such as `(contact_id, user_id)`, so one user's row cannot point at another's.
- **Money:** a transaction is money (amount and currency) or an item (description), never both. Repayments cannot exceed the loan.
- **Consistency:** status, priority and kind have CHECK constraints; `completed_at` exists exactly when status is completed.
- **Nothing derived is stored:** "overdue" is `due_date < today` and not finished. The balance is `amount - SUM(repayments)`.
  The one exception is `transactions.settled_at`, which records when a loan was closed (and is the only way to mark an item returned).
- **Indexes** follow the real queries: by user with status and due date, contact, category, and pending reminders.

## 3. Folder structure

```
loopin/
  backend/
    app/
      main.py                 app setup
      core/                   config, security, errors, logging, rate_limit
      db/                     base, session
      models/                 user, item, money, reminder, activity
      schemas/                auth, records
      services/               auth, activity, common, items, money, reminders, insights
      api/deps.py
      api/routes/             auth, users, meta, records, insights
    migrations/versions/      0001, 0002
    tests/
    requirements.txt, requirements-dev.txt, alembic.ini, .env.example
  frontend/
    *.html                    one file per page
    assets/css/               tokens, base, components, auth, app
    assets/js/                api, ui, forms, records, shell, pages/
    assets/fonts/
  docs/
```

## 4. Frontend pages

| Page | Contents |
|---|---|
| login, register | Sign in and sign up |
| home | Dashboard |
| commitments, follow-ups | Lists with filters; create, edit, complete, delete |
| borrow-lend | Loans and repayments |
| reminders, calendar | Upcoming and recurring; month view |
| search, activity | Global search; history |
| people, account | Contacts and categories; profile and password |

Quick capture is a dialog on every signed-in page.

## 5. API endpoints (all under `/api/v1`)

All need a signed-in user except register, login, refresh, logout, health and currencies.

| Area | Endpoints |
|---|---|
| Account | POST `/auth/register`, `/login`, `/refresh`, `/logout`, `/logout-all`, `/change-password`; GET, PATCH `/users/me` |
| Items and follow-ups | GET, POST `/items`; PUT, DELETE `/items/{id}`; POST `/items/{id}/complete`, `/reopen`, `/log-contact` |
| People, categories | GET, POST `/contacts`, `/categories`; PUT, DELETE by id |
| Borrow and lend | GET, POST `/transactions`; PUT, DELETE `/transactions/{id}`; POST `/settle`, `/reopen`, `/repayments`; DELETE `/repayments/{id}` |
| Reminders | GET, POST `/reminders`; PUT, DELETE by id; POST `/reminders/{id}/complete`; GET `/notifications`; POST `/notifications/read-all` |
| Views | GET `/dashboard`, `/calendar`, `/activity`, `/health`, `/meta/currencies` |

Lists take `page`, `page_size` (max 100) and filters: `category`, `priority`, `status`, `from`, `to`, `contact`, `overdue`, `q`.

Errors always look like `{"error": {"code", "message", "fields"}}` with 400, 401, 404, 409, 422, 429 or 500.
Another user's record returns 404, so its existence is not revealed.

## 6. Phases

Phases 1 to 8 (foundation through search) are built. Still to do in phase 9: permanent hosting,
backups, an accessibility and security review, password reset, account deletion and data export.

## 7. Technical decisions

| Decision | Why |
|---|---|
| Synchronous SQLAlchemy with psycopg 3 | Easier to read and debug; FastAPI runs these routes in a thread pool |
| Argon2id password hashing | Current recommended choice for new applications |
| 15-minute access token in memory, 30-day refresh token in an HttpOnly cookie | A script injected into the page cannot read the long-lived token |
| Refresh tokens rotate; reuse revokes the login | Limits the damage of a stolen token |
| Each request checks the session is still active | Sign out takes effect immediately, for one extra query |
| One origin for pages and API | No CORS, and no third-party cookie problems between Vercel and Render |
| No frontend framework or build step | Matches the vanilla JS requirement |
| Fonts served from the app | No third-party requests |
| Dates as `date`, moments as `timestamptz`, user time zone stored | "Due today" is correct wherever the user lives |
| Recurring reminders advance when completed; notifications are created when the app asks | No background worker needed. Limit: no alerts while the app is closed |

## Gaps to decide before real public use

- **Password reset and email verification** need an email service. Without one, a forgotten password locks the account.
- **Push or email alerts** are not in scope (see the last row above).
- **Account deletion and data export** are expected by real users; they fit in Phase 9.
- Registration reveals whether an email is already registered. Fixing that also needs email.
- The rate limiter lives in one process's memory; several servers would need a shared store.
