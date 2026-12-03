# Food Aid Connect

Web platform connecting food donors, charities, and volunteers to redistribute surplus food.

## Get the source

```bash
git clone https://github.com/food-aid-connect/food-aid-connect.git
cd food-aid-connect
```

Run the following commands from the repository root. Replace `YOUR_DB_USER`
and `YOUR_URL_ENCODED_PASSWORD` with your PostgreSQL connection details.
Never commit database credentials.

## Setup: macOS and Windows

Install Python and PostgreSQL 17. On macOS, use `brew install postgresql@17`
and `brew services start postgresql@17`. On Windows, use the installers and
start PostgreSQL through Windows Services. Add PostgreSQL's CLI tools to PATH.
Run these commands from the repository root:

| Step | macOS (Terminal) | Windows (PowerShell) |
|---|---|---|
| Create database (once) | `createdb --username=YOUR_DB_USER foodaid` | `createdb --username=YOUR_DB_USER foodaid` |
| Create virtual environment | `python3 -m venv .venv` | `py -3 -m venv .venv` |
| Activate environment | `source .venv/bin/activate` | `.\.venv\Scripts\Activate.ps1` |
| Install dependencies | `python -m pip install -r backend/requirements.txt` | `python -m pip install -r backend/requirements.txt` |
| Select database | `export DATABASE_URL='postgresql+psycopg://YOUR_DB_USER:YOUR_URL_ENCODED_PASSWORD@localhost:5432/foodaid'` | `$env:DATABASE_URL = 'postgresql+psycopg://YOUR_DB_USER:YOUR_URL_ENCODED_PASSWORD@localhost:5432/foodaid'` |
| Start application | `python backend/app.py` | `python backend/app.py` |

After activation, use `python` for all commands below. Set environment variables
in the shell; no `.env` loading is required.

## Application and API

Open http://127.0.0.1:5000/ for the application.
API documentation (Swagger): http://127.0.0.1:5000/docs

The application reads `DATABASE_URL` from the environment and creates missing
tables on startup. If the variable is unset, it falls back to a local SQLite
file. In the legacy Flask application, browse available batches at `/batches`; logged-in charities can reserve
them. `GET /api/batches` supports `status=available` (the default) and
`status=reserved`. With `status=available`, batches whose use-by date is before
today are not returned. A batch that expires today is still listed, and a batch
without a use-by date is never hidden. `POST /api/batches/<batch_id>/reserve`
atomically reserves an available batch for one charity.
`POST /api/batches/<batch_id>/collect` lets the charity that reserved a batch confirm the collection (see "Confirm collection" below).

## Full batch descriptions (FAC-67)

`POST /batches/new` accepts form-encoded data. `title`, `pickup_date`,
`quantity_kg`, and `use_by_date` are required. The weight must
be between 0.001 and 9999999.999 kg. Use-by must be today or later; pickup
must be a real date no later than use-by. Invalid submissions return HTTP 400
with HTML error messages. Dates use the application server's local calendar.

Category is an optional dropdown, validated on the server: Bread and bakery,
Fruit and vegetables, Canned and dry goods, Dairy, Prepared meals, or Other.
Collection address and local pickup start/end times are optional. If both
times are supplied, end must be after start; timezone offsets are rejected.

The six detail columns remain nullable for legacy records and demo seed data.
`GET /api/batches` returns those fields, including nulls for older records,
ISO date/time strings, and numeric `quantity_kg`. Available/reserved filtering
and reservation behavior are preserved. `/docs` and `/openapi.json` describe
the required creation fields and allowed category values.

### Recreate tables for local development

`db.create_all()` creates missing tables but does not update existing columns.
For an outdated local development database, stop the app, back up any data you
need, and verify that `DATABASE_URL` points to your disposable local database.
**Resetting tables deletes all existing users, batches, and reservations.**
Never run this against a shared or production database. There is no automatic
schema upgrade or data-preserving migration command.

With the environment activated, use the setup table above to explicitly select
the intended local database, then run from the repository root:

| Step | macOS (Terminal) | Windows (PowerShell) |
|---|---|---|
| Enter backend | `cd backend` | `cd backend` |
| Recreate application tables (deletes data) | `python -c "from app import app, db; ctx = app.app_context(); ctx.push(); db.drop_all(); db.create_all(); ctx.pop()"` | `python -c "from app import app, db; ctx = app.app_context(); ctx.push(); db.drop_all(); db.create_all(); ctx.pop()"` |
| Return to repository root | `cd ..` | `cd ..` |
| Start application | `python backend/app.py` | `python backend/app.py` |

A fresh empty database needs no reset: startup creates the tables automatically.

### Personal impact statistics (FAC-88)

`GET /api/me/stats` uses the existing login session and returns HTTP 401 when
there is no authenticated user. Swagger at `/docs` shows both response shapes.

- Donor: `{"role":"donor","batches_posted":3,"batches_reserved_or_collected":2,"total_kg":0.75}`.
  All of the donor's batches count toward `batches_posted`. Only reserved or
  collected batches contribute to the impact count and weight.
- Charity: `{"role":"charity","reservations":1,"total_kg":0.5}`. The count and
  weight include reserved or collected batches assigned to that charity.

Counts and weights come from the current batch records. Batches with an unknown
weight still count, and totals without known weights return zero.
The statistics count reserved and collected batches (see "Confirm collection" below).

### Confirm collection (FAC-87)

`POST /api/batches/<batch_id>/collect` lets the charity that reserved a batch
confirm that it collected it. The batch status changes from `reserved` to
`collected` and `charity_id` is kept. Like the reservation, the change is made
by one atomic database update. It uses the existing login session:

- 200: `{"message":"Batch collected successfully","batch_id":1,"status":"collected","charity_id":2}`
- 401: nobody is logged in.
- 403: the user is not a charity, or is not the charity that reserved the batch.
- 404: the batch does not exist.
- 409: the batch is not `reserved` (still available, or already collected).

`GET /api/me/reservations` now returns the charity's reserved **and** collected
batches; use the `status` field to tell them apart. Collected batches still count
in the personal impact statistics, but `GET /api/batches` does not return them:
its `status` filter only accepts `available` and `reserved`.

## Frontend Setup

The frontend is built with Vue 3, TypeScript, Vite, and Vue Router.

To install dependencies and start the frontend:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173/ in your browser.

The Vite development server proxies `/api` requests to the Flask backend at `http://127.0.0.1:5000`. Make sure the Flask backend is running when accessing API endpoints.

## Tests

The project has tests at three levels: unit tests (fast, no database),
integration tests (routes with a real database) and end-to-end tests (a real
browser).

| Level | Tool | Location | What it checks | Tests |
|---|---|---|---|---|
| Unit (backend) | pytest | `backend/tests` (`-m unit`) | Validation rules and database URL checks, without Flask or a database | 74 |
| Unit (frontend) | Vitest | `frontend/src/**/__tests__` | Form errors, session, impact statistics component | 29 |
| Integration | pytest, Flask test client, SQLite or PostgreSQL | `backend/tests` (`-m integration`) | API routes and workflows with a real database | 126 |
| End-to-end | Playwright (Chromium) | `frontend/e2e` | Home page, and a charity that logs in, reserves a batch and collects it | 2 |

pytest markers (`unit` and `integration`) are declared in `backend/pytest.ini`.
Every backend test has exactly one of them.

### Mocking

We use as few mocks as possible. Integration and end-to-end tests mock nothing.
Backend unit tests use pytest's `monkeypatch` only to fix today's date and to set
environment variables. Frontend unit tests mock only the generated API client,
so that they run without Flask or a database.

### How to run the tests

Use Python 3.12 (the version used by the CI). Other versions, such as 3.14,
can make some unit tests fail. Run the backend commands from the `backend/`
folder, where `pytest.ini` is located.

| Level | Where | Command |
|---|---|---|
| Backend unit | `backend/` | `python -m pytest -q -m unit` |
| Backend integration | `backend/` | `python -m pytest -q -m integration` |
| All backend tests | `backend/` | `python -m pytest -q` |
| Frontend unit | `frontend/` | `npm run test:unit` |
| End-to-end | `frontend/` | `npx playwright test` |

For the end-to-end tests, install the browser once with
`npx playwright install chromium`. Playwright starts Flask and the frontend
itself. The test reserves and collects a batch, so reset the demo database
before each run (see [Demo data](#demo-data-fac-56--fac-64)):

```bash
python backend/seed.py --reset-demo
```

### Continuous integration

GitHub Actions (`.github/workflows/ci.yml`) runs these jobs on every push and
pull request:

- `backend-unit`: backend unit tests, with no database service.
- `test`: backend integration tests, first on SQLite, then on PostgreSQL.
- `openapi-client`: frontend unit tests, OpenAPI client consistency check,
  type-check and build.
- `e2e`: Playwright tests against a seeded PostgreSQL demo database.

On Windows, a harmless cleanup error can appear at the end of a SQLite
integration run, after all tests have passed.

### SQLite

Tests use a temporary SQLite database regardless of `DATABASE_URL` when
`FAC_TEST_POSTGRES_URL` is unset. Run these commands from the `backend/` folder.

| Step | macOS (Terminal) | Windows (PowerShell) |
|---|---|---|
| Clear PostgreSQL test selection | `unset FAC_TEST_POSTGRES_URL` | `Remove-Item Env:FAC_TEST_POSTGRES_URL -ErrorAction SilentlyContinue` |
| Run suite | `python -m pytest -q` | `python -m pytest -q` |

The PostgreSQL-only connection check is skipped in this mode.

### PostgreSQL

Create a separate test database if needed:

```bash
createdb --username=YOUR_DB_USER foodaid_test
```

| Step | macOS (Terminal) | Windows (PowerShell) |
|---|---|---|
| Select test database | `export FAC_TEST_POSTGRES_URL='postgresql+psycopg://YOUR_DB_USER:YOUR_URL_ENCODED_PASSWORD@localhost:5432/foodaid_test'` | `$env:FAC_TEST_POSTGRES_URL = 'postgresql+psycopg://YOUR_DB_USER:YOUR_URL_ENCODED_PASSWORD@localhost:5432/foodaid_test'` |
| Run suite | `python -m pytest -q` | `python -m pytest -q` |

Run the suite from the `backend/` folder. The test database user needs permission to create schemas. Tests create
randomly named `fac_test_...` schemas with fresh tables for every test,
including concurrent reservation attempts. Application tables are not used
or reset. Test schemas are retained rather than deleted.

GitHub Actions runs both SQLite and PostgreSQL suites. Its PostgreSQL service
and credentials are disposable and used only within the CI job.

## Demo data (FAC-56 / FAC-64)

**Use a separate, disposable `foodaid_demo` database.** `--reset-demo` deletes
its existing application data and creates 2 donors, 2 charities, and 5 batches
(4 available, 1 reserved). The script refuses `foodaid`, remote databases, and
production settings, and never resets data on import or without the flag.

With the virtual environment activated and PostgreSQL running, create
`foodaid_demo` if it does not exist and select it explicitly:

| Step | macOS (Terminal) | Windows (PowerShell) |
|---|---|---|
| Create demo database (once) | `createdb --username=YOUR_DB_USER foodaid_demo` | `createdb --username=YOUR_DB_USER foodaid_demo` |
| Select demo database | `export DATABASE_URL='postgresql+psycopg://YOUR_DB_USER:YOUR_URL_ENCODED_PASSWORD@localhost:5432/foodaid_demo'` | `$env:DATABASE_URL = 'postgresql+psycopg://YOUR_DB_USER:YOUR_URL_ENCODED_PASSWORD@localhost:5432/foodaid_demo'` |
| Load demo data (deletes existing demo data) | `python backend/seed.py --reset-demo` | `python backend/seed.py --reset-demo` |
| Start application | `python backend/app.py` | `python backend/app.py` |

Keep the same demo `DATABASE_URL` when starting the app. All demo accounts use
password **`demo123`**, stored as securely salted hashes:

| Email | Role |
|---|---|
| donor.bakery@example.org | donor |
| donor.market@example.org | donor |
| charity.community@example.org | charity |
| charity.shelter@example.org | charity |

In the Vue frontend at <http://localhost:5173/>, log in as either demo charity
and select **Available batches**. You should see **4 available batches**.

Seed tests run with the suite above. To include destructive seed-CLI integration
tests, configure `FAC_SEED_TEST_DATABASE_URL` for another disposable local
database named `foodaid_seed_test` (not `foodaid_demo` or `foodaid_test`). CI
creates this separate database and runs those checks alongside the PostgreSQL
reservation tests.

## Final Demo — December 4

### Preparation

1. Use PostgreSQL 17, the Python virtual environment from [Setup](#setup-macos-and-windows),
   and the Node.js version listed in the [frontend README](frontend/README.md#project-setup).
   On macOS, start PostgreSQL with `brew services start postgresql@17`. On
   Windows, start the PostgreSQL service in Windows Services.
2. Follow the [demo database setup](#demo-data-fac-56--fac-64) to create and
   select a disposable local `foodaid_demo` database. With the virtual
   environment active, run this from the repository root:

   ```bash
   python backend/seed.py --reset-demo
   ```

   **This drops and recreates the application tables in the selected database,
   deleting every existing account, batch, and reservation in those tables,
   including non-demo data. Use only the disposable demo database.**
   Run it on December 4 so seeded pickups are dated December 5.
3. From the same shell at the repository root, start Flask with the demo
   `DATABASE_URL` still selected:

   ```bash
   python -m flask --app backend/app.py run --host 127.0.0.1 --port 5000
   ```

4. In a second terminal, start Vite from the repository root:

   ```bash
   cd frontend
   npm ci
   npm run dev
   ```

   Open <http://localhost:5173/>.
   Use `donor.bakery@example.org` for the donor and
   `charity.community@example.org` for the community charity. All demo accounts
   use `demo123`.

### Live walkthrough

1. Log in as the demo donor.
2. On **Home**, confirm **2 posted**, **0 reserved or collected**, and **0 kg**.
3. In **Post a batch**, enter **December Demo Bread**, **5 kg**, **Bread and
   bakery**, pickup **2026-12-05**, use-by **2026-12-06**, address
   **18 Rue du Faubourg Saint-Antoine, 75012 Paris**, and pickup **08:30–10:00**.
   For rehearsals after those dates, use tomorrow for pickup and the following day for use-by.
4. Open **My donated batches** and confirm the new batch is **Available**.
5. Log out and log in as the community charity. **Home** starts at **1 reservation**
   and **12 kg** from the seeded Rice and lentils batch.
6. Open **Available batches** and click **Reserve** on **December Demo Bread**.
7. Log out and log in as `charity.shelter@example.org`. Open **Available batches**
   and confirm **December Demo Bread** is absent. Only one charity can reserve a batch.
8. Log out and log back in as the community charity. Open **My reservations**
   and confirm **December Demo Bread** is **Reserved**. Click **Collect** and
   confirm the row stays visible as **Collected** and its button disappears.
9. Return to the community charity's **Home** and confirm **2 reservations** and **17 kg**.
   The totals increase at reservation and stay the same after collection.
10. Log out and log back in as the demo donor.
11. Confirm **Collected** in **My donated batches** and
    **3 posted**, **1 reserved or collected**, and **5 kg** on **Home**.
12. Still signed in as the donor, open <http://localhost:5173/my-reservations>
    directly and confirm it redirects to **Home** (<http://localhost:5173/>).
    Log out, open the same URL again, and confirm it redirects to **Login**
    (<http://localhost:5173/login>).
13. Open <http://127.0.0.1:5000/docs> and confirm Swagger UI loads and lists the
    documented API endpoints, including batch reservation and collection.

### Reset and recovery

Log out and stop Flask. Confirm `DATABASE_URL` still selects the disposable
demo database, rerun `python backend/seed.py --reset-demo` from the repository
root, and restart Flask. Reload the frontend and log in again. If you reset
while signed in, clear the demo site's cookies or open a fresh private window
before logging in.

## Postman collection

A Postman collection of the API is available in `docs/postman/food-aid-connect.postman_collection.json`. It is used to test and demonstrate the routes.

### How to use it

1. Start the Flask API on `http://127.0.0.1:5000`.
2. In Postman, click on **Import** and select the collection file.
3. Open the **Variables** tab of the collection and set `testPassword` to a password of your choice (at least 6 characters).
4. Run these two folders in this order with the Collection Runner: `1 - Functional path (donor and charity)`, then `2 - Error cases`.

### What it covers

- Folder 1 registers a donor and a charity, logs them in, creates a batch, lists the available batches and reserves one, confirms the collection and lists the charity's reservations (the session cookie is kept by Postman between requests).
- Folder 2 checks the main error cases (401, 403, 404, 409 and 422), including collecting a batch that was already collected.
- Each request has a test on its expected status code, so the Runner shows what passes or fails.

### Notes

- Reset the demo database before running the folders again (`python backend/seed.py --reset-demo`, see the Demo data section above). Otherwise, the registration returns 409 because the accounts already exist.
