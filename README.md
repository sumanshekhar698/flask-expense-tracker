# 🤑 expense-api

Flask JSON API for tracking expenses. Built with **uv**, an **application factory**, and **blueprints**.

**📌 Current status (Phase 1):** app skeleton is up — health check works; auth/expenses routes are placeholders. Real expense CRUD and JWT auth come in later phases.

---

## 🧰 Stack

| Piece | Choice |
|-------|--------|
| Runtime | Python **3.14+** |
| Package manager | **uv** |
| Web framework | **Flask** |
| ORM (wired later) | **Flask-SQLAlchemy** + SQLite (stdlib; no separate install) |
| Auth (wired later) | **PyJWT** |
| Dev tools | **pytest**, **ruff** |
| HTTP client (optional) | **HTTPie** (`uv tool install httpie`) |

---

## 📁 Project layout

```
expense-api/
├── app/
│   ├── __init__.py          # create_app() factory, registers blueprints + /health
│   ├── config.py            # Config / TestConfig from env vars
│   ├── extension.py         # SQLAlchemy db + SQLite FK pragma
│   ├── models/
│   │   ├── __init__.py      # re-exports User, Expense
│   │   ├── user.py
│   │   ├── expense.py
│   │   └── helpers.py
│   ├── auth/
│   │   ├── __init__.py
│   │   └── routes.py        # POST /auth/register, POST /auth/login (501 placeholders)
│   └── expenses/
│       ├── __init__.py
│       └── routes.py        # GET /expenses (empty list placeholder)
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

---

## ⚙️ Setup

```powershell
cd expense-api
uv sync --group dev
```

Or:

```powershell
make install
```

Copy / edit `.env` if needed:

```env
SECRET_KEY=change-me-to-a-long-random-string
DATABASE_URL=sqlite:///expenses.db
JWT_EXPIRES_MINUTES=60
```

SQLite ships with Python — you do **not** install a database server for local file DB.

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

| Method | Path | Status today | Expected body |
|--------|------|--------------|---------------|
| `GET` | `/health` | **200** ✅ | `{"status": "ok"}` |
| `GET` | `/expenses` | **200** ✅ | `{"count": 0, "expenses": []}` |
| `POST` | `/auth/register` | **501** 🚧 | `{"message": "Coming in Phase 4"}` |
| `POST` | `/auth/login` | **501** 🚧 | `{"message": "Coming in Phase 4"}` |

`501` = Not Implemented (placeholder until Phase 4).

---

### 🌐 HTTPie (recommended)

Install once:

```powershell
uv tool install httpie
http --version
```

That provides the `http`, `https`, and `httpie` commands.

> **Note:** `uv tool install` puts HTTPie in **uv’s user tools** directory (available on your PATH for your user account). It is **not** installed into this project’s `.venv`, and it will **not** appear in `pyproject.toml`. Use `uv add httpie` only if you want it as a project dependency instead.

Short form (host `127.0.0.1`, port `5000`):

```powershell
http :5000/health
http :5000/expenses
http POST :5000/auth/register
http POST :5000/auth/login
```

Full URLs:

```powershell
http http://127.0.0.1:5000/health
http http://127.0.0.1:5000/expenses
http POST http://127.0.0.1:5000/auth/register
http POST http://127.0.0.1:5000/auth/login
```

Notes:

- `GET` is the default method — you can omit it.
- HTTPie prints response headers + body by default (similar to `curl -i`).

Via Makefile:

```powershell
make health
```

---

### 📡 curl

```powershell
curl -i http://127.0.0.1:5000/health
curl -i http://127.0.0.1:5000/expenses
curl -i -X POST http://127.0.0.1:5000/auth/register
curl -i -X POST http://127.0.0.1:5000/auth/login
```

`-i` includes response headers.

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

**Dev:**

- `pytest`
- `ruff`

---

## 🗺️ Roadmap (high level)

| Phase | Focus |
|-------|--------|
| **1 (now)** ✅ | App factory, config, blueprints, `/health`, placeholder routes |
| Later 💰 | Wire SQLAlchemy models, expense CRUD |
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
http POST :5000/auth/register
http POST :5000/auth/login
```
