# 🤑 expense-api

Flask JSON API for tracking expenses. Built with **uv**, an **application factory**, and **blueprints**.

**📌 Current status:** health, expense CRUD, register/login (JWT), and `@login_required` on expense routes (owner-scoped).

---

## 🧰 Stack

| Piece | Choice |
|-------|--------|
| Runtime | Python **3.14+** |
| Package manager | **uv** |
| Web framework | **Flask** |
| ORM (wired later) | **Flask-SQLAlchemy** + SQLite (stdlib; no separate install) |
| Auth (wired later) | **PyJWT** |
| Email validation | **email-validator** |
| Password strength | **zxcvbn** (signup) |
| Dev tools | **pytest**, **ruff** |
| HTTP client (optional) | **HTTPie** (`uv tool install httpie`) |

---

## 📁 Project layout

```
expense-api/
├── app/
│   ├── __init__.py          # create_app() factory, registers blueprints + /health
│   ├── config.py            # Config / TestConfig from env vars
│   ├── extensions.py        # SQLAlchemy db + SQLite FK pragma
│   ├── errors.py            # API error helpers (e.g. validation_error)
│   ├── models/
│   │   ├── __init__.py      # re-exports User, Expense
│   │   ├── user.py
│   │   ├── expense.py
│   │   └── helpers.py
│   ├── validators/
│   │   ├── __init__.py      # re-exports validate_*
│   │   ├── expense.py
│   │   └── auth.py          # uses email-validator
│   ├── auth/
│   │   ├── __init__.py
│   │   ├── routes.py        # POST /auth/register, POST /auth/login
│   │   ├── tokens.py        # JWT create/decode
│   │   └── decorators.py    # @login_required
│   └── expenses/
│       ├── __init__.py
│       └── routes.py        # expense CRUD (JWT + owner filter)
├── tests/
├── .env                     # local secrets (do not commit real secrets)
├── Makefile                 # common commands
├── pyproject.toml
└── README.md
```

### 💡 Key ideas

- **`create_app()`** — builds a fresh Flask app (good for tests and config swaps).
- **`app.config.from_object(Config)`** — loads settings from `config.py` / environment.
- **Blueprints** — feature modules (`auth`, `expenses`) registered onto the main app with URL prefixes.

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
make run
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
| `make run` | Flask debug server |
| `make shell` | Interactive Flask shell (`uv run --env-file .env flask --app app shell`) |
| `make routes` | Print registered routes |
| `make health` | `GET /health` via HTTPie |
| `make test` | Run pytest |
| `make lint` / `make format` | Ruff |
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

| Method | Path | Status | Notes |
|--------|------|--------|-------|
| `GET` | `/health` | **200** ✅ | `{"status": "ok"}` |
| `GET` | `/expenses` | **200** ✅ | List (JWT required; own rows only) |
| `POST` | `/expenses` | **201** ✅ | Create (JWT required) |
| `GET` | `/expenses/<id>` | **200** ✅ | Get one (JWT + owner) |
| `PUT` | `/expenses/<id>` | **200** ✅ | Update (JWT + owner) |
| `DELETE` | `/expenses/<id>` | **204** ✅ | Delete (JWT + owner) |
| `POST` | `/auth/register` | **201** ✅ | Create account |
| `POST` | `/auth/login` | **200** ✅ | Returns `access_token` |

Expense routes need `Authorization: Bearer <token>` from login.

---

### 🌐 HTTPie (recommended)

Install once:

```powershell
uv tool install httpie
http --version
```

That provides the `http`, `https`, and `httpie` commands.

> **Note:** `uv tool install` puts HTTPie in **uv’s user tools** directory (available on your PATH for your user account). It is **not** installed into this project’s `.venv`, and it will **not** appear in `pyproject.toml`. Use `uv add httpie` only if you want it as a project dependency instead.

#### Health & auth placeholders

```powershell
http :5000/health
http POST :5000/auth/register
http POST :5000/auth/login
```

#### Expenses CRUD

```powershell
# List
http :5000/expenses

# Create  (:= means JSON number for amount)
http POST :5000/expenses date=2026-03-02 category=Food amount:=12.50 note="Lunch"

# Get one (use id from create response)
http :5000/expenses/1

# Update
http PUT :5000/expenses/1 date=2026-03-02 category=Travel amount:=40 note="Taxi"

# Delete
http DELETE :5000/expenses/1

# Validation error (expect 400)
http POST :5000/expenses date=bad category="" amount:=-1 note=""
```

Full URLs:

```powershell
http http://127.0.0.1:5000/health
http http://127.0.0.1:5000/expenses
http POST http://127.0.0.1:5000/expenses date=2026-03-02 category=Food amount:=12.50 note="Lunch"
http http://127.0.0.1:5000/expenses/1
http PUT http://127.0.0.1:5000/expenses/1 date=2026-03-02 category=Travel amount:=40 note="Taxi"
http DELETE http://127.0.0.1:5000/expenses/1
http POST http://127.0.0.1:5000/auth/register
http POST http://127.0.0.1:5000/auth/login
```

Notes:

- `GET` is the default method — you can omit it.
- HTTPie prints response headers + body by default (similar to `curl -i`).
- `amount:=12.50` sends a JSON number; `amount=12.50` would send a string.

Via Makefile:

```powershell
make health
```

---

### 📡 curl

```powershell
curl -i http://127.0.0.1:5000/health
curl -i http://127.0.0.1:5000/expenses
curl -i -X POST http://127.0.0.1:5000/expenses -H "Content-Type: application/json" -d "{\"date\":\"2026-03-02\",\"category\":\"Food\",\"amount\":12.50,\"note\":\"Lunch\"}"
curl -i http://127.0.0.1:5000/expenses/1
curl -i -X PUT http://127.0.0.1:5000/expenses/1 -H "Content-Type: application/json" -d "{\"date\":\"2026-03-02\",\"category\":\"Travel\",\"amount\":40,\"note\":\"Taxi\"}"
curl -i -X DELETE http://127.0.0.1:5000/expenses/1
curl -i -X POST http://127.0.0.1:5000/auth/register
curl -i -X POST http://127.0.0.1:5000/auth/login
```

`-i` includes response headers.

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
        varchar_200 note "not null"
        datetime created_at "not null, default now()"
    }
```

- Relationship is defined separately (like DBML `Ref`), not inline on the column  
- `users.email` — unique  
- `expenses.user_id` — indexed FK → `users.id`, cascade delete  
- `expenses.amount` — `CHECK (amount > 0)`, `Numeric(10, 2)`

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
  note varchar(200) [not null]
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

`TestConfig` uses in-memory SQLite (`sqlite:///:memory:`) for tests.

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
- `ruff`

---

## 🗺️ Roadmap (high level)

| Phase | Focus |
|-------|--------|
| **1** ✅ | App factory, config, blueprints, `/health` |
| **3** ✅ | SQLAlchemy models, expense CRUD (+ demo user) |
| Later 🔑 | Real register/login + JWT |
| Later 🧪 | Tests, hardening |

---

## ⚡ Quick reference

```powershell
# install
uv sync --group dev

# run
uv run --env-file .env flask --app app run --debug
# or: make run

# probe
http :5000/health
http :5000/expenses
http POST :5000/expenses date=2026-03-02 category=Food amount:=12.50 note="Lunch"
http :5000/expenses/1
http PUT :5000/expenses/1 date=2026-03-02 category=Travel amount:=40 note="Taxi"
http DELETE :5000/expenses/1
http POST :5000/auth/register
http POST :5000/auth/login
```
