# Developer guide: run it, test it, understand it

## Run it

You need Python 3.11+, PostgreSQL 15+ (the schema uses a PostgreSQL 15 feature) and Git.

**1. Create the databases** (in `psql` as the postgres superuser, or pgAdmin's Query Tool):

```sql
CREATE ROLE loopin LOGIN PASSWORD 'loopin';
CREATE DATABASE loopin OWNER loopin;
CREATE DATABASE loopin_test OWNER loopin;
```

**2. Install** (from the `loopin/backend` folder):

```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
cp .env.example .env               # Windows: copy .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste the printed value into `.env` as `SECRET_KEY`.

**3. Build the tables and start:**

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

Open http://localhost:8000. API documentation: http://localhost:8000/api/docs.
Use this address, not VS Code Live Server: the pages and API must share one origin.

**4. Save it in Git** (from the `loopin` folder):

```bash
git init
git add .
git status        # .env must NOT be listed
git commit -m "LOOPIN"
```

## Test it

```bash
pytest            # from backend/, with the virtual environment active
```

The tests wipe `loopin_test`; they refuse any database whose name does not end in `_test`.

By hand:

| Do this | Expect |
|---|---|
| Open `/home.html` while signed out | Sent to login |
| Register, then refresh the page | Still signed in |
| Register the same email in capitals | "An account with this email already exists" |
| Enter a wrong password 9 times | Asked to wait |
| Change your password | Sent to login; old password fails |
| Two browsers: "Sign out of all devices" in one | The other must log in on its next load |

In the database: `SELECT email, password_hash FROM users;` shows a hash, never the password.

## What each file does

| File (under `backend/`) | Purpose |
|---|---|
| `app/main.py` | Creates the app, adds routes and security headers, serves the frontend |
| `app/core/config.py` | Reads environment variables and fails early if the secret is weak |
| `app/core/security.py` | Password hashing and tokens |
| `app/core/errors.py` | One error format; logs crashes without leaking details |
| `app/core/rate_limit.py` | Slows password guessing |
| `app/db/session.py` | One database session per request |
| `app/models/` | Tables, constraints and indexes |
| `app/schemas/auth.py` | Validates what comes in and controls what goes out |
| `app/services/auth.py` | Register, log in, rotate and end sessions |
| `app/api/deps.py` | `CurrentUser`: add it to a route to protect it |
| `app/api/routes/` | The HTTP endpoints |
| `app/services/items.py` | Commitments and follow-ups |
| `app/services/money.py` | Loans, repayments, balances |
| `app/services/reminders.py` | Repeating reminders and in-app alerts |
| `app/services/insights.py` | Dashboard and calendar |
| `migrations/versions/` | `0001` creates the schema and money triggers; `0002` adds monthly-repeat support |
| `tests/` | API behaviour and database rules |

| File (under `frontend/`) | Purpose |
|---|---|
| `assets/css/tokens.css` | Colors, fonts, spacing: the design in one place |
| `assets/js/api.js` | All server calls and token renewal |
| `assets/js/ui.js` | Form handling, errors, toasts, confirmation dialog |
| `assets/js/shell.js` | Guards signed-in pages |
| `assets/js/forms.js` | Builds every dialog form |
| `assets/js/records.js` | How items, loans and reminders look and behave |
| `assets/js/pages/` | Page scripts |

## Follow one request to learn the structure

Open these in order and trace "Create account": `register.html` -> `pages/register.js` ->
`api.js` -> `routes/auth.py` -> `schemas/auth.py` -> `services/auth.py` -> `models/user.py`.

A new module follows the same path: model, schema, service, route, then page.

Three questions to check your understanding:

1. Why is the refresh token stored hashed?
2. What stops two people registering the same email at the same moment? (Look at `db.flush()`.)
3. Why does login verify a dummy hash when the email does not exist?

## Good to know

- `.html` page markup is plain and editable by hand.
- Never edit `0001` once a real database has used it. Change a model, then run
  `alembic revision --autogenerate -m "what changed"`, read the file, and `alembic upgrade head`.

## Try every module

| Module | Test |
|---|---|
| Quick capture | Add an item dated yesterday: it shows as overdue on Home |
| Commitments | Edit it, close its loop (the circle), then filter by Completed |
| Follow-ups | Add one, then Log contact with a next date |
| Borrow & Lend | Lend 1000, repay 400: 600 outstanding. Try repaying 2000: refused |
| Reminders | Set one a minute ahead and keep LOOPIN open: an alert appears |
| Calendar | Dated items, loans and reminders appear on their days |
| Search | Filter by person, category, priority, status or dates |
| Activity | Everything above is listed |
