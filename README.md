# 🤑 expense-api

Flask JSON API for tracking expenses. Built with **uv**, an **application factory**, and **blueprints**.

**📌 Current status:** JWT auth, owner-scoped expense CRUD, categories/summary, request middleware (`X-Request-ID`), and JSON error handlers.

---

## 🧰 Stack

| Piece | Choice |
|-------|--------|
| Runtime | Python **3.14+** |
| Package manager | **uv** |
| Web framework | **Flask** |
| ORM | **Flask-SQLAlchemy** + SQLite (stdlib; no separate DB server) |
| Auth | **PyJWT** (HS256) + Werkzeug password hashes (`scrypt`) |
| Email validation | **email-validator** |
| Password strength | **zxcvbn** (signup) |
| Dev tools | **pytest**, **pytest-cov**, **pytest-html**, **ruff** |
| HTTP client (optional) | **HTTPie** (`uv tool install httpie`) |

---

## 📁 Project layout

```
expense-api/
├── app/
│   ├── __init__.py          # create_app(): db, blueprints, health, middleware, errors
│   ├── config.py            # Config / TestConfig from env vars
│   ├── extensions.py        # SQLAlchemy db + SQLite FK pragma
│   ├── errors.py            # JSON error handlers + validation_error
│   ├── middleware.py        # request id + timing (before/after request)
│   ├── models/
│   │   ├── __init__.py      # re-exports User, Expense
│   │   ├── user.py
│   │   ├── expense.py
│   │   └── helpers.py
│   ├── validators/
│   │   ├── __init__.py      # re-exports validate_*
│   │   ├── expense.py
│   │   └── auth.py          # email-validator + zxcvbn
│   ├── auth/
│   │   ├── __init__.py
│   │   ├── routes.py        # POST /auth/register, POST /auth/login
│   │   ├── tokens.py        # JWT create/decode
│   │   └── decorators.py    # @login_required
│   └── expenses/
│       ├── __init__.py
│       └── routes.py        # CRUD + ?category= + /categories + /summary
├── instance/                # local SQLite file (expenses.db) — don’t commit secrets/data
├── tests/
│   ├── conftest.py          # pytest fixtures (name must be conftest.py)
│   ├── test_auth.py         # auth / health / JWT gate tests
│   └── test_expenses.py     # expense CRUD, summary, owner isolation, middleware
├── .env                     # local secrets (do not commit)
├── Makefile                 # common commands
├── pyproject.toml
└── README.md
```

### 💡 Key ideas

- **`create_app()`** — builds a fresh Flask app (good for tests and config swaps).
- **`app.config.from_object(Config)`** — loads settings from `config.py` / environment.
- **Blueprints** — feature modules (`auth`, `expenses`) registered onto the main app with URL prefixes.
- **Middleware** — every request gets a request id + timing headers/logs.
- **JSON errors** — `abort(...)` and unexpected exceptions return JSON, not HTML (when not in debug).

### 🆔 Request IDs (middleware) & UUIDs

`app/middleware.py` runs on every request:

1. **`before_request`** — start a timer; set `g.request_id` from `X-Request-ID` or generate one
2. **`after_request`** — add `X-Request-ID` and `X-Response-Time-ms` headers; log method/path/status/duration

**Why read `X-Request-ID`?** If the client or a gateway already sent an id, we **reuse** it so their logs and ours share the same correlation id. If missing, we generate UUID v7. We always echo it on the response.

**Response timing (`X-Response-Time-ms`)** — the math is simple:

```text
elapsed_ms = (now − start) × 1000
```

In code:

```python
# before_request
g.start_time = time.perf_counter()

# after_request
elapsed_ms = (time.perf_counter() - g.get("start_time", time.perf_counter())) * 1000
```

| Piece | Meaning |
|-------|---------|
| `time.perf_counter()` | High-resolution clock (“now”) |
| `- g.start_time` | Subtract when the request started |
| `* 1000` | Seconds → milliseconds |

`g.get("start_time", time.perf_counter())` is only a **safety default**: if `before_request` somehow never set `start_time`, we use “now” as start so elapsed ≈ `0` instead of raising `AttributeError`. In the normal path it’s just `(now - start) * 1000`.

Registered from `create_app()` via `register_middleware(app)`.

**We use UUID v7** (`uuid.uuid7()`, Python 3.13+) for generated ids:

| Version | Good for |
|---------|----------|
| **v4** | Pure random ids (classic default) |
| **v7** | Time-sortable ids (Unix time + random) — nicer in logs/DB indexes |

For request tracing, **v7** is a good fit: ids roughly sort by time when you scan logs. **v4** would also be fine.

**Why not `uuid4().hex[:12]`?** Truncating to 12 hex chars only shortens the string. It:

- lowers uniqueness (more collision risk)
- is not a standard UUID anymore
- saves little vs a full id in logs/headers

So we keep the **full** `str(uuid.uuid7())` (with dashes).

**What does an id like this mean?** Example response header / log value:

```text
01a250ce-bf4e-778b-933f-6ebefbcfbf63
└─ time ─┘        │      │
                  │      └─ variant bits (RFC 4122; often starts with 8, 9, a, or b)
                  └─ version nibble = 7  ← UUID version 7
```

| Part | Meaning |
|------|---------|
| Leading chunks (`01a250ce-bf4e-…`) | Mostly **Unix time in ms** — why v7 ids roughly sort by time |
| Third group starts with **`7`** | UUID **version 7** (`778b` → version digit is `7`) |
| Fourth group (`9…`) | RFC 4122 variant bits |
| Remaining hex | Random bits for uniqueness |

Hex digits + dashes are normal UUID string form — not a short demo id, and not truncated. If the client already sent `X-Request-ID`, you see *that* value instead; otherwise each request gets a fresh `uuid.uuid7()`.

This is a **request correlation id** (logs + `X-Request-ID` header), not automatically a user or expense primary key unless you choose to store it as one.

Other UUID versions (brief): v1 time+MAC, v3/v5 name-based (MD5/SHA-1), v6 reordered time, v8 custom.

### 🔐 `@login_required` decorator order

Expense routes look like this:

```python
@bp.post("")
@login_required
def create_expense():
    ...
```

Decorators apply **bottom-up** (closest to `def` first). That is the same as:

```python
def create_expense():
    ...

create_expense = login_required(create_expense)  # 1st (inner)
create_expense = bp.post("")(create_expense)     # 2nd (outer)
```

**At import time**

1. `@login_required` wraps `create_expense` in a `wrapper` that checks the JWT and sets `g.user`.
2. `@bp.post("")` registers that **`wrapper`** as the handler for `POST /expenses` (not the raw function).

So Flask’s route table is:

```text
POST /expenses  →  login_required.wrapper
```

**At request time**

```text
1. Request arrives: POST /expenses + Authorization: Bearer <jwt>
2. Flask calls wrapper (what @bp.post registered)
3. Inside wrapper:
   - read Authorization
   - decode JWT → user_id
   - load User
   - g.user = user
   - call create_expense()
4. Inside create_expense:
   - validate JSON
   - Expense(user_id=g.user.id, ...)
   - commit → 201
```

If auth fails in step 3 → `abort(401)` and **`create_expense` never runs**.

| Order | Effect |
|--------|--------|
| `@bp.post` on top, `@login_required` above `def` (what we use) | Route points at the auth wrapper → **protected** ✅ |
| `@login_required` on top, `@bp.post` above `def` | Route can point at the raw view → auth may be skipped ❌ |

**Rule of thumb:** put `@bp.get` / `@bp.post` on top, `@login_required` directly above `def`.

Client must send:

```text
Authorization: Bearer <access_token>
```

### 🧯 JSON error handlers

`app/errors.py` → `register_error_handlers(app)` (wired in `create_app`):

| Handler | Covers | Client sees |
|---------|--------|-------------|
| `HTTPException` | `abort(401/404/409/…)` | `{"error": "<name>", "message": "<description>"}` |
| `Exception` | unexpected bugs | `{"error": "Internal Server Error", "message": "..."}` + **full traceback only in server logs** |

`validation_error(errors)` still returns **400** with `{"error": "Validation failed", "details": {...}}`.

Use `make run-normal` (no `--debug`) if you don’t want Werkzeug’s HTML traceback pages on crashes.

### ✅ Validation & email-validator

Flask does not validate JSON bodies for you. Request checks live under `app/validators/`:

- `expense.py` — expense fields (date, category, amount, note)
- `auth.py` — email + password for register/login

**Email library:** we use [**email-validator**](https://pypi.org/project/email-validator/) (lightweight; also what Pydantic uses under the hood).

In `auth.py`:

```python
result = validate_email(email.strip(), check_deliverability=False)
clean["email"] = result.normalized
```

| `check_deliverability` | Meaning |
|------------------------|---------|
| `False` (what we use) | **Format only** — is this a syntactically valid email? No network call. Fast; works offline / in CI. |
| `True` (library default) | Format **+** DNS check that the domain looks able to receive mail (usually MX / A records). |

With `True`, each check typically does a **DNS network lookup** for that email’s domain. That is stronger than “domain name exists,” but still **not** proof that the specific inbox exists.

We keep `check_deliverability=False` for local/dev so validation stays fast and offline-friendly. You can switch to `True` later if you want stricter signup checks.

**Password strength (signup):** we use [**zxcvbn**](https://pypi.org/project/zxcvbn/) to reject weak passwords on register.

```python
# signup
validate_credentials(data, check_strength=True)

# login — length only, no strength gate (existing users may have older passwords)
validate_credentials(data)
```

| Rule | Value |
|------|--------|
| Min / max length | 8–72 (72 is bcrypt-friendly; `password_hash` `String(255)` stores the **hash**, not the plaintext max) |
| Min zxcvbn score | **3** (0 = very weak … 4 = very strong) |

zxcvbn is offline (no network). Weak passwords return an error with a short warning/suggestion.

---

## ⚙️ Setup

### After cloning (use the existing project)

```powershell
git clone <repo-url>
cd expense-api

# Create .venv and install runtime + dev deps from pyproject.toml / uv.lock
uv sync --group dev

# Optional: HTTPie CLI (uv user tool — not in the project venv)
uv tool install httpie
```

Or:

```powershell
make install
```

Copy / edit `.env` if needed (create one if missing):

```env
SECRET_KEY=change-me-to-a-long-random-string
DATABASE_URL=sqlite:///expenses.db
JWT_EXPIRES_MINUTES=60
```

Then:

```powershell
make run
# or: uv run --env-file .env flask --app app run --debug
```

SQLite ships with Python — you do **not** install a database server for local file DB.

### How this project was started (from scratch)

You don’t need this after cloning — it’s the history of how `expense-api` was bootstrapped with **uv**.

```powershell
# 1. Scaffold an application project (Python 3.14)
uv init expense-api --python 3.14 --app
cd expense-api

# 2. Package layout (PowerShell)
mkdir app, app\auth, app\expenses, tests -Force
ni app\__init__.py, app\auth\__init__.py, app\expenses\__init__.py, tests\__init__.py -Force
del main.py   # app lives under app/ via create_app()

# 3. Runtime dependencies
uv add flask flask-sqlalchemy pyjwt
uv add email-validator
uv add zxcvbn

# 4. Dev dependencies
uv add --group dev pytest ruff

# 5. Optional tooling
uv tool install httpie

# 6. Env file, then run
# (create .env with SECRET_KEY, DATABASE_URL, JWT_EXPIRES_MINUTES)
uv run --env-file .env flask --app app run --debug
```

| Command | Meaning |
|---------|---------|
| `uv init … --app` | New app project (`pyproject.toml`, `.python-version`, etc.) |
| `uv add <pkg>` | Add runtime dep + update lockfile / `.venv` |
| `uv add --group dev <pkg>` | Add **dev** dependency group |
| `uv sync --group dev` | Install everything from the lockfile (what you run after clone) |
| `uv tool install httpie` | Install a CLI tool for your user (not project `.venv`) |

---

## 🚀 Run the server

```powershell
uv run --env-file .env flask --app app run --debug
```

Or:

```powershell
make run          # debug (auto-reload + traceback pages)
make run-normal   # no --debug
```

Server: **http://127.0.0.1:5000**

List routes:

```powershell
uv run flask --app app routes
# or: make routes
```

---

## 🛠️ Makefile targets

| Target | What it does |
|--------|----------------|
| `make help` | List targets |
| `make install` / `make sync` | `uv sync --group dev` |
| `make run` | Flask **debug** server (`.env`) |
| `make run-normal` | Flask **without** `--debug` |
| `make shell` | Interactive Flask shell (`.env`) |
| `make routes` | Print registered routes |
| `make health` | `GET /health` via HTTPie |
| `make test` | Run pytest |
| `make test-verbose` | Run pytest `-v -s` (test names + `print()` output) |
| `make test-report` | Run pytest and write JUnit XML (`report.xml`) |
| `make test-cov` | Coverage for `app/` (terminal + `htmlcov/index.html`) |
| `make test-html` | HTML pass/fail page (`report.html`) |
| `make open-report` | Open `report.html` in the default browser |
| `make open-cov` | Open `htmlcov/index.html` in the default browser |
| `make build` | Build wheel + sdist into `dist/` (`uv build`) |
| `make build-clean` | Delete `dist/` |
| `make publish-test` | Upload `dist/*` to **TestPyPI** (needs `UV_PUBLISH_TOKEN`) |
| `make lint` | Ruff lint (`ruff check .`) |
| `make lint-fix` | Ruff lint + auto-fix (`ruff check . --fix`) |
| `make format` | Ruff format (`ruff format app tests`) |
| `make test-quiet` | Pytest quiet summary (`pytest -q`) |
| `make clean` | Remove caches |

Requires GNU `make` (Git Bash / Chocolatey on Windows).

### 🐚 `make shell` — explore the DB

`make shell` opens an interactive Flask shell with the app context and `.env` loaded. You can import models and query data:

```python
from app.extensions import db
from app.models import User

User.query.all()
```

**Tables are created automatically** when the app starts: `create_app()` imports the models and calls `db.create_all()`. That happens for both:

- `make shell`
- `make run`

So you don’t need a separate “create tables” step for local SQLite — starting either command is enough (missing tables get created; existing ones are left alone).

#### How `db.create_all()` knows about your tables

Importing models does **not** create tables by itself. It **registers** them with SQLAlchemy; `create_all()` then uses that registry.

1. **Define a model** (when the class body runs) — subclassing `db.Model` records the table/columns on **`db.metadata`** (SQLAlchemy’s catalog of tables).
2. **Import the models** in `create_app` (`from app.models import User, Expense`) — that runs `user.py` / `expense.py` so the classes register. If you never import them, `db.metadata` doesn’t know those tables exist.
3. **`db.create_all()`** reads `db.metadata` and runs `CREATE TABLE` for any tables missing from the database.

```text
import User, Expense  →  classes register on db.metadata
db.create_all()       →  CREATE TABLE users; CREATE TABLE expenses; (if missing)
```

| Action | Effect |
|--------|--------|
| Import models | Fill the **blueprint** (metadata) |
| `db.create_all()` | Build tables from that blueprint in SQLite |

**Limit:** `create_all()` only creates **new** tables. It does not alter columns if you change a model later — use migrations (Flask-Migrate / Alembic) for that.

### 🔧 Variables (defaults)

| Variable | Default | Used for |
|----------|---------|----------|
| `APP` | `app` | Flask `--app` package |
| `HOST` | `127.0.0.1` | Bind / request host |
| `PORT` | `5000` | Bind / request port |

Defined with `?=` in the Makefile: set only if not already set.

### ✏️ Override on the command line

Pass `VAR=value` after the target (most reliable):

```powershell
make run PORT=8080
make run HOST=0.0.0.0 PORT=3000
make health PORT=8080
```

Examples:

- `make run PORT=8080` → server on port **8080**
- `make health PORT=8080` → HTTPie hits `http://127.0.0.1:8080/health`

---

## 🧪 Test endpoints

Start the server first (`make run`), then hit these from another terminal.

### 📋 Summary

| Method | Path | Auth | Notes |
|--------|------|------|-------|
| `GET` | `/health` | No | `status`, `database`, `sqlite_version` |
| `POST` | `/auth/register` | No | Create account (`check_strength=True`) |
| `POST` | `/auth/login` | No | Returns `access_token` + `token_type` |
| `GET` | `/expenses` | JWT | Own rows; optional `?category=Food` |
| `POST` | `/expenses` | JWT | Create → **201** + `Location` |
| `GET` | `/expenses/categories` | JWT | Distinct categories, A→Z |
| `GET` | `/expenses/summary` | JWT | `{total, by_category}` |
| `GET` | `/expenses/<id>` | JWT | Get one (owner only; else 404) |
| `PUT` | `/expenses/<id>` | JWT | Update (owner only) |
| `DELETE` | `/expenses/<id>` | JWT | **204** empty body |

Expense routes need:

```http
Authorization: Bearer <access_token>
```

Every response also includes middleware headers: `X-Request-ID`, `X-Response-Time-ms`.

---

### 🌐 HTTPie (recommended)

Install once:

```powershell
uv tool install httpie
http --version
```

That provides the `http`, `https`, and `httpie` commands.

> **Note:** `uv tool install` puts HTTPie in **uv’s user tools** directory (available on your PATH for your user account). It is **not** installed into this project’s `.venv`, and it will **not** appear in `pyproject.toml`. Use `uv add httpie` only if you want it as a project dependency instead.

#### Health & auth

```powershell
http :5000/health

http POST :5000/auth/register email=you@example.com password=Str0ngPass!99
http POST :5000/auth/login email=you@example.com password=Str0ngPass!99
# copy access_token from login response → use as TOKEN below
```

#### Expenses (JWT required)

```powershell
$TOKEN = "paste-access-token-here"

# List (all own) / filter by category
http :5000/expenses Authorization:"Bearer $TOKEN"
http :5000/expenses category==Food Authorization:"Bearer $TOKEN"

# Create  (:= means JSON number for amount)
http POST :5000/expenses Authorization:"Bearer $TOKEN" date=2026-03-02 category=Food amount:=12.50 note="Lunch"

# Categories & summary
http :5000/expenses/categories Authorization:"Bearer $TOKEN"
http :5000/expenses/summary Authorization:"Bearer $TOKEN"

# Get / update / delete one
http :5000/expenses/1 Authorization:"Bearer $TOKEN"
http PUT :5000/expenses/1 Authorization:"Bearer $TOKEN" date=2026-03-02 category=Travel amount:=40 note="Taxi"
http DELETE :5000/expenses/1 Authorization:"Bearer $TOKEN"

# Validation error (expect 400)
http POST :5000/expenses Authorization:"Bearer $TOKEN" date=bad category="" amount:=-1 note=""
```

Notes:

- `GET` is the default method — you can omit it.
- HTTPie prints response headers + body by default (similar to `curl -i`).
- `amount:=12.50` sends a JSON number; `amount=12.50` would send a string.
- `category==Food` is an HTTPie query string (`?category=Food`).

Via Makefile:

```powershell
make health
```

---

### 📡 curl

```powershell
curl -i http://127.0.0.1:5000/health

curl -i -X POST http://127.0.0.1:5000/auth/register -H "Content-Type: application/json" -d "{\"email\":\"you@example.com\",\"password\":\"Str0ngPass!99\"}"
curl -i -X POST http://127.0.0.1:5000/auth/login -H "Content-Type: application/json" -d "{\"email\":\"you@example.com\",\"password\":\"Str0ngPass!99\"}"

# set TOKEN from login's access_token, then:
curl -i http://127.0.0.1:5000/expenses -H "Authorization: Bearer %TOKEN%"
curl -i "http://127.0.0.1:5000/expenses?category=Food" -H "Authorization: Bearer %TOKEN%"
curl -i -X POST http://127.0.0.1:5000/expenses -H "Authorization: Bearer %TOKEN%" -H "Content-Type: application/json" -d "{\"date\":\"2026-03-02\",\"category\":\"Food\",\"amount\":12.50,\"note\":\"Lunch\"}"
curl -i http://127.0.0.1:5000/expenses/categories -H "Authorization: Bearer %TOKEN%"
curl -i http://127.0.0.1:5000/expenses/summary -H "Authorization: Bearer %TOKEN%"
curl -i http://127.0.0.1:5000/expenses/1 -H "Authorization: Bearer %TOKEN%"
curl -i -X PUT http://127.0.0.1:5000/expenses/1 -H "Authorization: Bearer %TOKEN%" -H "Content-Type: application/json" -d "{\"date\":\"2026-03-02\",\"category\":\"Travel\",\"amount\":40,\"note\":\"Taxi\"}"
curl -i -X DELETE http://127.0.0.1:5000/expenses/1 -H "Authorization: Bearer %TOKEN%"
```

`-i` includes response headers (including `X-Request-ID`).

---

## 🗄️ Database schema

One **user** has many **expenses**. Deleting a user cascades to their expenses (`ON DELETE CASCADE` / ORM `delete-orphan`).

### Mermaid (renders on GitHub)

```mermaid
erDiagram
    users ||--o{ expenses : "ON DELETE CASCADE"

    users {
        int id PK
        varchar_120 email UK "unique, not null"
        varchar_255 password_hash "not null"
        datetime created_at "not null, default now()"
    }

    expenses {
        int id PK
        int user_id FK "not null, indexed"
        date date "not null"
        varchar_50 category "not null"
        decimal_10_2 amount "not null, CHECK amount > 0"
        varchar_200 note "nullable"
        datetime created_at "not null, default now()"
    }
```

- Relationship is defined separately (like DBML `Ref`), not inline on the column  
- `users.email` — unique  
- `expenses.user_id` — indexed FK → `users.id`, cascade delete  
- `expenses.amount` — `CHECK (amount > 0)`, `Numeric(10, 2)`  
- `expenses.note` — nullable in the model  

### DBML (paste into [dbdiagram.io](https://dbdiagram.io))

```dbml
Table users {
  id int [pk, increment]
  email varchar(120) [unique, not null]
  password_hash varchar(255) [not null]
  created_at datetime [not null, default: `now()`]

  Note: 'One user has many expenses'
}

Table expenses {
  id int [pk, increment]
  user_id int [not null]
  date date [not null]
  category varchar(50) [not null]
  amount decimal(10, 2) [not null, note: 'CHECK (amount > 0)']
  note varchar(200) [null]
  created_at datetime [not null, default: `now()`]

  indexes {
    user_id
  }

  Note: 'ON DELETE CASCADE from users; cascade delete-orphan in ORM'
}

Ref: expenses.user_id > users.id [delete: cascade]
```

---

## 🔐 Configuration

`app/config.py` reads environment variables (with safe defaults):

| Variable | Purpose | Default |
|----------|---------|---------|
| `SECRET_KEY` | Flask / JWT signing secret | `dev-only-change-me` |
| `DATABASE_URL` | SQLAlchemy DB URI | `sqlite:///expenses.db` |
| `JWT_EXPIRES_MINUTES` | Token lifetime | `60` |

`TestConfig` uses in-memory SQLite (`sqlite:///:memory:`) for tests — see below.

---

## 🧪 Automated tests (pytest)

```powershell
make test
make test-verbose          # pytest -v -s (names + print output)
make test-report           # writes report.xml (JUnit XML for CI)
make test-cov              # coverage: which app/ lines were hit? → htmlcov/
make test-html             # shareable pass/fail page → report.html
# or: uv run pytest
# or: uv run pytest -v -s
# or: uv run pytest --junitxml=report.xml
# or: uv run pytest --cov=app --cov-report=term-missing --cov-report=html
# or: uv run pytest --html=report.html --self-contained-html
# or: uv run pytest tests/test_auth.py -v
# or: uv run pytest tests/test_expenses.py -v
```

### Coverage vs HTML report (which tool when?)

| Tool | Makefile | Answers | Open |
|------|----------|---------|------|
| **pytest-cov** | `make test-cov` | “Did we test this **code**?” (% + missing lines) | `htmlcov/index.html` |
| **pytest-html** | `make test-html` | “Which **tests** passed/failed?” (shareable page) | `report.html` |
| JUnit XML | `make test-report` | CI machines | `report.xml` |

Both libs are installed in the **dev** group. Use **cov** while improving tests; use **html** when sharing a run summary.

#### `make test-cov` (pytest-cov) — usage

```powershell
make test-cov
# same as:
uv run pytest --cov=app --cov-report=term-missing --cov-report=html
```

| Flag | What it does |
|------|----------------|
| `--cov=app` | Measure coverage only for the `app/` package |
| `--cov-report=term-missing` | Print a table in the **terminal**: % covered + **Missing** line numbers |
| `--cov-report=html` | Write a clickable report under **`htmlcov/`** |

After it finishes:

1. Read the terminal table (`Cover`, `Missing`)
2. Open **`htmlcov/index.html`** in a browser (red/green per line)

Example missing lines mean “this code never ran during tests” (e.g. error handlers, dead demo-user code).

#### `make test-html` (pytest-html) — usage

```powershell
make test-html
# same as:
uv run pytest --html=report.html --self-contained-html
```

| Flag | What it does |
|------|----------------|
| `--html=report.html` | Write a pass/fail summary page |
| `--self-contained-html` | Embed CSS/JS in one file (easy to share/email) |

Open **`report.html`** in a browser. This does **not** show untested source lines — only which tests passed/failed (and timing). Different job from coverage.

**Tip:** pytest-html builds the results table with **JavaScript**. Cursor’s simple preview can look blank — use a real browser (`make open-report`).

#### Opening reports (Windows vs Ubuntu)

```powershell
make test-html
make open-report    # pytest-html → report.html

make test-cov
make open-cov       # coverage → htmlcov/index.html
```

The Makefile picks the open command from your OS:

| OS | Command used | Manual equivalent |
|----|--------------|-------------------|
| **Windows** | `start` | `start report.html` |
| **Ubuntu / Linux** | `xdg-open` | `xdg-open report.html` |
| **macOS** | `open` | `open report.html` |

**Warning:** `start` is **Windows-only**. On Ubuntu/bash, `start` is not the same thing — use `xdg-open` (or just `make open-report` / `make open-cov`, which already choose the right command).

### Why is it called “JUnit XML”? (this is still Python)

**JUnit** was originally the big **Java** unit-test framework. CI tools (Jenkins, GitHub Actions, etc.) learned to read its **XML report shape**. That layout became a common interchange format, so other runners reuse it — including **pytest**:

```powershell
make test-report
# same as: uv run pytest --junitxml=report.xml
```

| You use | Language | Report format |
|---------|----------|----------------|
| JUnit | Java | JUnit XML |
| **pytest** `--junitxml` | **Python** | **same XML shape** |

So “JUnit XML” means “CI-friendly report in the classic JUnit style,” **not** “this project is Java.” `report.xml` is a generated artifact (listed in `.gitignore`).

### How pytest finds tests automatically

You don’t register tests by hand. `uv run pytest` **scans** the project and collects anything that matches naming rules:

| Rule | Example |
|------|---------|
| File | `test_*.py` or `*_test.py` → `test_auth.py`, `test_expenses.py` |
| Function | name starts with `test_` → `test_health`, `test_summary` |
| Class (optional) | `TestSomething` with `test_*` methods |

Then it loads `conftest.py` (fixtures) and runs each collected test. Rename `test_health` → `health_check` and pytest **won’t** run it — the `test_` prefix is the signal.

### Multiple asserts in one test — OK?

**Yes, when they check one behavior / one story.**  
**Split when they check unrelated scenarios.**

| Style | When |
|--------|------|
| Several asserts in one test | Same action, several facets of the **same** result (status + body + `Location`) |
| Separate tests | Different scenarios (create vs delete vs wrong user) |

Example (fine — one “create expense” story):

```python
assert res.status_code == 201
assert body["category"] == "food"
assert res.headers["Location"] == f"/expenses/{body['id']}"
```

If an assert fails, pytest **stops that test** — later asserts in the same function don’t run. Use separate tests when each check must run on its own.

### Why the file must be named `conftest.py`

**`conftest`** = **conf**iguration for **test**s.

pytest **auto-loads** only that exact filename in the tests folder (and parents). Fixtures defined there (`app`, `client`) are injected into tests by parameter name — you don’t import fixtures yourself.

| Rename to… | What happens |
|------------|----------------|
| `conftest.py` | Fixtures work automatically ✅ |
| `fixtures.py` / `test_config.py` | pytest **won’t** auto-discover them ❌ |

Helpers like `register_and_login` can live in `conftest.py` too (tests may import those).

### What is a fixture?

A **fixture** is **prepared test setup** that pytest builds and hands to your test (app, DB, HTTP client, etc.) so you don’t repeat setup in every test.

| Kind | What it is | Example |
|------|------------|---------|
| **Test** | Checks behavior (`assert …`) | `test_health` |
| **Fixture** | Builds setup; pytest injects by name | `app`, `client` |
| **Helper** | Normal function you call yourself | `register_and_login` |

**One line:** fixture = reusable setup object/function pytest can plug into tests by name.

### What `@pytest.fixture` means

`@pytest.fixture` marks a function as that setup. It is **not** a test itself.

```python
@pytest.fixture
def client(app):
    return app.test_client()

def test_health(client):  # pytest sees "client" → runs the fixture → passes the value in
    assert client.get("/health").status_code == 200
```

| Piece | Meaning |
|--------|---------|
| `@pytest.fixture` | “Setup pytest manages; don’t call this like a normal test” |
| Function name (`client`, `app`) | Name tests use as a parameter |
| `return` | Value given to the test |
| `yield` | Same, plus code **after** `yield` runs as teardown (cleanup) |

### How pytest knows to inject `client`

**By name only** — not by type hints.

1. The test has a **parameter** named `client`
2. A `@pytest.fixture` function is also named `client` (in `conftest.py`)
3. Same spelling → pytest runs the fixture and passes the value in

No import of the fixture is required. Wrong name (e.g. `def test_health(http):`) → “fixture `http` not found”.

Nested the same way: `client(app)` asks for `app` → pytest runs the `app` fixture first.

In our `conftest.py`:

| Fixture / helper | Role |
|------------------|------|
| `app` | `create_app(TestConfig)` then `yield`; after test → clean up DB |
| `client` | Depends on `app`; returns `app.test_client()` (fake HTTP, no real server) |
| `auth_headers` | Fixture: logged-in `Authorization` headers via `register_and_login` |
| `register_and_login` | Plain helper (not a fixture): register → login → headers |

### Fresh tables every test

Each test that uses `app` / `client` gets a **new empty in-memory DB** — test A’s rows never leak into test B.

```python
application = create_app(TestConfig)   # setup: create_all() builds empty tables
yield application                      # test runs here
with application.app_context():        # teardown after the test
    db.session.remove()                # clear SQLAlchemy session
    db.drop_all()                      # drop tables
    db.engine.dispose()                # close SQLite connections (avoids ResourceWarning)
```

| Step | When | What |
|------|------|------|
| `create_app(TestConfig)` | Before test | New app + `:memory:` DB + `create_all()` |
| `yield` | During test | App/client available to the test |
| `session.remove` / `drop_all` / `dispose` | After test | Wipe schema + close connections |

Flow:

```text
create_app ──► yield ──► test runs ──► remove / drop_all / dispose
```

### `app.test_client()` — Flask built-in

`test_client()` is **built into Flask** (`Flask.test_client`), not pytest and not something we wrote. It returns a **fake HTTP client** wired to that app: same routes/status/JSON as curl/HTTPie, but **in-process** (no `make run`, no port 5000).

```python
client = app.test_client()
res = client.get("/health")
res.status_code   # 200
res.get_json()    # {"status": "ok", ...}
```

| | Real server | `test_client()` |
|--|-------------|-----------------|
| Start | `make run` | Not needed |
| Call | `http :5000/health` | `client.get("/health")` |
| Network | Yes (TCP) | No — in-process |

Our `client` fixture is just:

```python
@pytest.fixture
def client(app):
    return app.test_client()  # Flask provides this method
```

### How `test_auth.py` uses `conftest`

| From `conftest` | How tests use it |
|-----------------|------------------|
| `client` fixture | Parameter — pytest injects it (`def test_health(client):`) |
| `register_and_login` | Normal import + call — pass the injected `client` in |

```python
from tests.conftest import register_and_login

def test_health(client):                    # fixture injected
    data = client.get("/health").get_json()

def test_login_returns_token(client):
    headers = register_and_login(client)    # helper uses that client
    assert headers["Authorization"].startswith("Bearer ")
```

### Test DB (`TestConfig`) — keep in code, not `.env`

| Mode | DB |
|------|-----|
| `make run` / `Config` | File DB (`DATABASE_URL` / `expenses.db`) |
| `create_app(TestConfig)` in `conftest` | `sqlite:///:memory:` (RAM only) |

**Good practice:** hardcode the test URI in `TestConfig`. Don’t put `:memory:` in `.env` — tests should stay isolated and work without copying the “right” env file (and you won’t accidentally point dev at RAM or tests at your real file).

`conftest.py` builds the app with `TestConfig`, so pytest never uses your normal `.env` database.

### Why `StaticPool` + `check_same_thread=False`?

`"sqlite:///:memory:"` alone is not enough. SQLite’s default: **each new connection gets its own empty in-memory database**.

```text
WITHOUT StaticPool:
  create_all() ──► memory DB #1 (has tables)
  test request ──► memory DB #2 (empty) 💥

WITH StaticPool:
  create_all() ──┐
  test request ──┼──► one shared memory DB ✅
  next request ──┘
```

| Setting | Plain English |
|---------|----------------|
| `sqlite:///:memory:` | DB in RAM (not your `expenses.db` file) |
| `poolclass: StaticPool` | Reuse **one** connection → everyone sees the **same** RAM DB |
| `check_same_thread: False` | Allow Flask/test client to use that connection from another thread (SQLite otherwise blocks it) |

`SQLALCHEMY_ENGINE_OPTIONS` in `TestConfig` passes those engine settings to SQLAlchemy. Only needed for this in-memory test setup — normal file SQLite for `make run` does not need them.

---

## 🚢 Build & deploy (vs a Java jar)

In **Java**, “build” usually means: compile → package a **`.jar`** → `java -jar …`.

In **this Flask/Python API**, there is **no jar-like compile step** for day-to-day work. Python runs **`.py` source** directly.

### Java vs this project

| Java | This project |
|------|----------------|
| `javac` / Maven compile | Not needed — interpreter runs `.py` |
| `.jar` | Optional later: **wheel (`.whl`)**, zipapp, or **Docker image** |
| `java -jar app.jar` | `make run` → `uv run flask …` (or gunicorn in production) |
| `pom.xml` / Gradle | `pyproject.toml` + **uv** |
| Makefile as compiler driver | Our **Makefile is a task runner** (run / test / lint) — not “compile a binary” |

### Do we “build” when deploying?

Usually **no wheel/jar**. Typical deploy:

```text
git pull / copy code
uv sync   # (or pip install)
gunicorn / flask run   ← runs .py source
```

| Approach | What gets “built” |
|----------|-------------------|
| **Platform** (Render, Railway, …) | Install deps from lockfile; still run source |
| **Docker** | You **build an image** (closest common deployable bundle) |
| **Wheel** (`uv build` → `dist/*.whl`) | Jar-ish zip for installing the package elsewhere (more common for **libraries**) |
| **PyInstaller / Nuitka** | One-file exe (uncommon for Flask APIs) |

**One line:** deploy **source + dependencies** (or a **Docker image**), not a compiled jar — unless you choose to add packaging later.

### Python “jar-like” artifacts (for orientation)

| Artifact | Closest to | Notes |
|----------|------------|--------|
| **`.whl` (wheel)** | `.jar` | Install with pip/uv; `uv build` creates it under `dist/` |
| **sdist** (`.tar.gz`) | Source archive | Needs install/build on the target |
| **Docker image** | Deployable bundle | What many APIs use in production |

### `uv build` — what it does

`uv build` packages this project into installable files under **`dist/`**. It does **not** start the server.

```powershell
make build
# same as: uv build
```

| Output | Meaning |
|--------|---------|
| `dist/expense_api-0.1.0-py3-none-any.whl` | **Wheel** — zip of the `app` package + metadata (jar-ish) |
| `dist/expense_api-0.1.0.tar.gz` | **sdist** — source archive |

Name/version come from `pyproject.toml` (`name`, `version`).

#### Two build files: wheel and sdist

Yes — **one `uv build` creates two artifacts** (same project, two formats):

| File | Type | What it is | Typical use |
|------|------|------------|-------------|
| `*.whl` | **Wheel** | Ready-to-install zip of `app` | `uv pip install dist/….whl` (what you usually install) |
| `*.tar.gz` | **sdist** (source distribution) | Source archive | Rebuild/install from source; PyPI often expects this too |

That’s why `pyproject.toml` has **two** Hatchling targets:

| Config | Builds |
|--------|--------|
| `[tool.hatch.build.targets.wheel]` | the `.whl` |
| `[tool.hatch.build.targets.sdist]` | the `.tar.gz` |

```text
make build / uv build
    ├── dist/expense_api-….whl      ← wheel
    └── dist/expense_api-….tar.gz   ← sdist
```

**Why packaging must list only `app`:** a flat project folder also has `instance/` (and `tests/`). Auto-discovery sees multiple “packages” and refuses to guess — e.g. `Multiple top-level packages discovered … ['app', 'instance']`. We fix that with Hatchling:

```toml
[tool.hatch.build.targets.wheel]
packages = ["app"]   # ship Flask code only — not instance/ DB files or tests/
```

`dist/` is gitignored.

### What Hatchling / `__main__.py` / `pyproject` packaging bits mean

**Hatchling** is the **build backend**: when you run `uv build`, Hatchling is the tool that actually assembles `dist/*.whl` and `dist/*.tar.gz`. (`uv build` = front door; Hatchling = worker.)

#### What does `build-backend = "hatchling.build"` mean?

```toml
[build-system]
requires = ["hatchling"]           # make the Hatchling package available
build-backend = "hatchling.build"  # import this module as the builder API
```

| Piece | Meaning |
|--------|---------|
| `requires = ["hatchling"]` | “Install Hatchling for the build” |
| `build-backend = "hatchling.build"` | “Call Hatchling’s build entry module” |

When you run `uv build`, uv roughly:

1. Creates a build env with Hatchling  
2. Imports **`hatchling.build`** (a module **inside** the Hatchling library — not a file in this repo)  
3. Calls standard hooks (`build_wheel`, `build_sdist`, …)  
4. Writes `dist/*.whl` and `dist/*.tar.gz`

Same idea as naming a plugin class in config. With setuptools you’d often see `build-backend = "setuptools.build_meta"` instead.

### setuptools, twine, Hatchling — they all exist

These are real tools in the Python ecosystem (not invented for this repo):

| Tool | Exists? | Job |
|------|---------|-----|
| **setuptools** | Yes | Classic **build** backend (sdist/wheel). Older tutorials use this a lot. |
| **twine** | Yes | **Upload** `dist/*` to PyPI (or another package index) |
| **Hatchling** | Yes | Modern **build** backend — what we declare in `[build-system]` |
| **uv build** | Yes | Runs the declared build backend (here: Hatchling) |
| **uv publish** | Yes | Upload to PyPI (twine-like, built into uv) |

**This project:** we never configured setuptools/twine in `pyproject.toml`. The first failed `uv build` used a **setuptools legacy fallback** because no `[build-system]` was set yet. We then switched to an explicit **Hatchling** build.

Classic flow vs ours:

```text
Older common flow:   setuptools (build)  →  twine upload (publish)
This project:        hatchling via uv build  →  (optional) uv publish or twine
```

### Can we build and publish with Hatchling?

| Step | Hatchling? | Command |
|------|------------|---------|
| **Build** `.whl` / `.tar.gz` | **Yes** — Hatchling does this | `make build` / `uv build` |
| **Publish** to PyPI | **No** — Hatchling only builds | `uv publish` or `twine upload dist/*` |

So: **build with Hatchling, publish with a separate uploader.**

### What is `uv publish`?

**`uv publish`** uploads what’s already in **`dist/`** (your `.whl` / `.tar.gz`) to a **package index** — usually **[PyPI](https://pypi.org)** — so others can install it with pip/uv.

```text
uv build     →  create dist/*.whl
uv publish   →  upload those files to PyPI
```

| | Analogy |
|--|---------|
| `uv build` | Make the jar (`mvn package`) |
| `uv publish` | Push the jar to a shared artifact repo |
| **PyPI** | Maven Central for Python |

```powershell
make build
# only when you have a PyPI account + API token and really want a public package:
uv publish
# or: twine upload dist/*
```

Needs credentials (e.g. PyPI token / `UV_PUBLISH_TOKEN`).

**Do you need it for this expense API?** **No** for learning, `make run`, or normal server/Docker deploy. **Yes** only if you want something like `pip install expense-api` from the public internet (or a private index).

#### What happens if I run `uv publish`?

It does **not** start Flask. It only tries to **upload** package files.

1. Looks in **`dist/`** for `.whl` / `.tar.gz` (from `make build` / `uv build`)
2. Talks to **PyPI** by default (public index)
3. Needs login — without a token → **auth error** (or a prompt)
4. If auth works and the name/version are free → files go live as **`expense-api` `0.1.0`**, and others could `pip install expense-api`

| Situation | Likely result |
|-----------|----------------|
| No `dist/` artifacts | Fail — nothing to upload |
| No credentials | Fail — unauthorized |
| Name `expense-api` already taken on PyPI | Fail — conflict |
| Version `0.1.0` already published | Fail — can’t overwrite that version |

**Important:** publishing is **public**, and removing a release from PyPI is limited — don’t publish a learning project unless you mean it.

Safe check with **no upload**:

```powershell
uv publish --dry-run
```

### Is uploading to PyPI free?

Yes — **publishing to the public PyPI is free** for normal open-source packages.

- Free account on [pypi.org](https://pypi.org)  
- Free to `uv publish` / `twine upload`  
- Others can `pip install` for free  

Caveats:

- Follow PyPI’s terms (no malware, no abusive name squatting, etc.)  
- Publishing is **public**; removing a release is limited — don’t upload a throwaway learning app unless you mean it  
- **Private** company indexes (Artifactory, CodeArtifact, …) may cost money — that’s not public PyPI  

### What is TestPyPI?

**TestPyPI** ([test.pypi.org](https://test.pypi.org)) is a **practice copy of PyPI** — same idea (upload wheels, install with pip/uv), meant for learning and dry runs so you don’t clutter the real index.

| | **PyPI** | **TestPyPI** |
|--|----------|--------------|
| URL | [pypi.org](https://pypi.org) | [test.pypi.org](https://test.pypi.org) |
| Purpose | Real public packages | Practice uploads |
| Account | pypi.org account | **Separate** account on test.pypi.org |
| Data | Kept seriously | Can be wiped; not for long-term apps |
| Publish URL | default (`uv publish`) | `--publish-url https://test.pypi.org/legacy/` |

### `uv publish` in detail (especially TestPyPI)

**Default (real PyPI — be careful):**

```powershell
make build
uv publish
# same as uploading dist/* to https://upload.pypi.org/legacy/
```

**Practice on TestPyPI (recommended first):**

1. Create an account on [test.pypi.org](https://test.pypi.org) (not the same as pypi.org).
2. Create an **API token** (Account settings → API tokens). Scope it to the project if you like.
3. Build, then publish to TestPyPI:

```powershell
make build

# dry-run first (no upload)
uv publish --dry-run --publish-url https://test.pypi.org/legacy/

# real upload to TestPyPI
uv publish --publish-url https://test.pypi.org/legacy/ --token "pypi-AgEIc..."

# or via env var (PowerShell)
$env:UV_PUBLISH_TOKEN = "pypi-AgEIc..."
uv publish --publish-url https://test.pypi.org/legacy/
```

| Flag / env | Meaning |
|------------|---------|
| `--publish-url https://test.pypi.org/legacy/` | Upload endpoint for **TestPyPI** (required for practice) |
| `--token` / `UV_PUBLISH_TOKEN` | API token (preferred over password) |
| `-u` / `-p` | Username/password (legacy; token is better) |
| `--dry-run` | Print what would upload — **no upload** |
| `--check-url` | Skip files that already exist on an index (optional) |
| `FILES` (e.g. `dist/*.whl`) | Limit which artifacts to upload (default: `dist/*`) |

Makefile shortcut (still needs your token in the environment):

```powershell
$env:UV_PUBLISH_TOKEN = "pypi-AgEIc..."
make publish-test
```

**Install what you just uploaded from TestPyPI:**

```powershell
uv pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ expense-api
```

| Flag | Why |
|------|-----|
| `--index-url https://test.pypi.org/simple/` | Look for **expense-api** on TestPyPI |
| `--extra-index-url https://pypi.org/simple/` | Pull real deps (Flask, …) from normal PyPI — TestPyPI often lacks them |

**Only when you intentionally want the public index:**

```powershell
make build
uv publish --token "pypi-..."    # REAL PyPI — public forever-ish
```

**`app/__main__.py` is optional for everyday work.**  
`make run` / `flask --app app run` already find **`create_app`** — no `__main__.py` needed.  
We keep `__main__.py` only so that after installing the wheel you can also run:

- `python -m app`
- `expense-api` (from `[project.scripts]`)

| How you run | Needs `__main__.py`? |
|-------------|----------------------|
| `make run` / `flask --app app run` | **No** |
| `python -m app` / `expense-api` | **Yes** |

### `pyproject.toml` packaging section (explained)

```toml
[project.scripts]
expense-api = "app.__main__:main"   # install → `expense-api` command calls main()

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"   # uv build uses Hatchling

[tool.hatch.build.targets.wheel]
packages = ["app"]                  # .whl contains only the app package

[tool.hatch.build.targets.sdist]
include = ["app", "pyproject.toml", "README.md"]  # source tarball contents
```

| Block | Purpose |
|-------|---------|
| `[project.scripts]` | Creates a console command after install (optional convenience) |
| `[build-system]` | Declares Hatchling as the builder |
| `targets.wheel` | What goes into the **`.whl`** (installable zip) |
| `targets.sdist` | What goes into the **`.tar.gz`** (source archive) |

**Wheel vs sdist — why config appears “twice”:** they are **two different artifacts**.  
A wheel is “install this package.” An sdist is “here’s the source to rebuild.” Each target has its own include/exclude rules (`packages = ["app"]` on the wheel; explicit `include` on the sdist).

`app/init_old.py` is an older commented `create_app` kept **in the repo for learning**. It is listed under Hatchling **`exclude`** (build + sdist) so it is **not** shipped inside the `.whl` / `.tar.gz`.

### Bundle as a wheel — workflow

**1. Build**

```powershell
make build
```

**2. Install the wheel** (example: into the project venv)

```powershell
uv pip install dist\expense_api-0.1.0-py3-none-any.whl
```

**3. Run from the installed package** (not from editable source layout):

```powershell
expense-api              # [project.scripts] → app.__main__:main
python -m app            # same entry via __main__.py
flask --app app run      # factory only — no __main__ required
```

`HOST` / `PORT` / `FLASK_DEBUG=1` work with `expense-api` / `python -m app`.

**4. Rebuild after code changes**

```powershell
make build-clean
make build
uv pip install --reinstall dist\expense_api-0.1.0-py3-none-any.whl
```

**Dev vs wheel**

| Mode | Command | When |
|------|---------|------|
| Dev (source) | `make run` | Everyday coding — no build needed |
| Wheel | `make build` → install `.whl` → `expense-api` | Share/install the package like a library |

You still don’t need a wheel for normal deploy of this API (source + `uv sync` or Docker is fine). Packaging is useful for learning “jar-like” Python distribution and for installing the app into another environment.

---

## 🧹 Ruff (lint + format)

**Ruff** is a fast Python **linter and formatter** (replaces many flake8/isort/black-style tools in one binary). Config lives in `pyproject.toml` under `[tool.ruff]`.

| Command | What it does |
|---------|----------------|
| `make lint` | `uv run ruff check .` — find problems (imports, bugs, style rules) |
| `make lint-fix` | `uv run ruff check . --fix` — auto-fix many lint issues |
| `make format` | `uv run ruff format app tests` — rewrite layout (spacing, wrapping) |
| `make test-quiet` | `uv run pytest -q` — quiet test summary after lint/format |

```powershell
make lint-fix
make format
make lint
make test-quiet
```

| Setting (in `pyproject.toml`) | Meaning |
|-------------------------------|---------|
| `line-length = 100` | Formatter wrap width |
| `ignore = ["E501"]` | Don’t fail lint on long **comments**/doc lines (learning notes) |
| `extend-exclude` | Skip `htmlcov/`, `dist/`, `.venv`, `init_old.py` |
| `select = E,F,I,UP,B,SIM,RUF` | Which rule families to enable |

**Lint vs format:** lint finds issues; format only changes whitespace/layout. Both are already wired in the Makefile.

### Ruff vs Sqlfluff (not the same tool)

**Ruff does not invoke Sqlfluff.** They are separate:

| Tool | Lints / formats |
|------|------------------|
| **Ruff** | Python (`.py`) — what this project uses |
| **Sqlfluff** | SQL (`.sql` files, migration scripts) |

This API mostly uses the **SQLAlchemy ORM** (`db.select(...)`, models), not standalone `.sql` files, so **Sqlfluff is not installed** and not needed yet. Add it later if you introduce Alembic migrations or many raw SQL scripts.

---

## 📦 Dependencies

**Runtime** (`pyproject.toml`):

- `flask`
- `flask-sqlalchemy`
- `pyjwt`
- `email-validator`
- `zxcvbn`

**Dev:**

- `pytest`
- `pytest-cov` (coverage)
- `pytest-html` (HTML pass/fail report)
- `ruff` (lint + format)

---

## 🗺️ Roadmap (high level)

| Phase | Focus |
|-------|--------|
| **1** ✅ | App factory, config, blueprints, `/health` |
| **2** ✅ | SQLAlchemy models (User, Expense) |
| **3** ✅ | Expense CRUD |
| **4–5** ✅ | Register/login, JWT, `@login_required`, owner scoping |
| **6** ✅ | `?category=`, `/categories`, `/summary`, `make run-normal` |
| **7** ✅ | Middleware (request id/timing) + JSON error handlers |
| **8** ✅ | pytest: `conftest`, auth + expense tests, `make test-verbose` |
| **9** ✅ | Coverage/HTML reports, Hatchling wheel/`uv build`, packaging docs |
| **10** 🧹 | Ruff lint/format configured + codebase cleaned |
| Later | Migrations (Alembic), harden secrets |

---

## ⚡ Quick reference

```powershell
# install
uv sync --group dev

# run
make run
# or: make run-normal

# tests (in-memory DB via TestConfig — does not touch expenses.db)
make test

# auth
http POST :5000/auth/register email=you@example.com password=Str0ngPass!99
http POST :5000/auth/login email=you@example.com password=Str0ngPass!99

# expenses (set TOKEN from login)
http :5000/health
http :5000/expenses Authorization:"Bearer $TOKEN"
http :5000/expenses/categories Authorization:"Bearer $TOKEN"
http :5000/expenses/summary Authorization:"Bearer $TOKEN"
http POST :5000/expenses Authorization:"Bearer $TOKEN" date=2026-03-02 category=Food amount:=12.50 note="Lunch"
```
