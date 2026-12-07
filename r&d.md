# R&D notes — agent context, indexes, and tokens

Notes from exploring how coding agents use a repo (this `expense-api` project) and whether a maintained “knowledge graph” helps.

---

## Do agents keep a knowledge graph of my code?

**No.** There is no persistent private map of every function / class / variable across sessions.

Per turn, context usually comes from:

| Source | What it is |
|--------|------------|
| Chat history / summary | Earlier turns in *this* conversation (can be compacted) |
| Open / `@`-attached files | What you focused or mentioned |
| Tools | Search (`grep`), filename search, partial or full file reads |
| Conventions | e.g. Flask app factory = wire things in `create_app()` |

Symbols in *your* repo are rediscovered by **search + read**, not loaded from a lasting graph.

---

## How did the agent know middleware needed `__init__.py`?

Not from a graph edge `middleware.py → __init__.py`.

Reasoning:

1. New behavior lived in `register_middleware` / `register_error_handlers`
2. Flask does not auto-run those — they must be registered on the app
3. This project builds the app in `create_app()` inside `app/__init__.py` (same place blueprints are registered)

So impact was inferred from the **factory wiring pattern**, then confirmed by reading `__init__.py`.

---

## Circular imports (why local imports in `create_app`)

**Circular dependency:** A needs B while B still needs A — neither can finish loading.

```text
app/__init__.py  ──imports──►  child module (routes, etc.)
       ▲                              │
       └──── child imports unfinished app package ────┘
```

Importing app modules **inside** `create_app()` (or helpers) delays them until the factory runs, which avoids half-loaded package cycles. Same idea as blueprint/model imports already in this repo.

---

## If *I* maintain a knowledge graph / index, do tokens go down?

**Sometimes — only if the index is small, trusted, and used instead of re-reading files.**

| Approach | Token effect |
|----------|----------------|
| Re-read whole files every time | Higher |
| Search + read only hit slices | Medium (typical agent behavior) |
| Compact “wiring” index consulted first | Can be **lower** for “where is X / how is this wired?” |
| Full dump of every symbol + every edge | Often **higher** — the index itself is expensive |

### Skinny index (useful)

```text
create_app (__init__.py)
  → register_middleware, register_error_handlers, blueprints, db
Expense CRUD (expenses/routes.py) — JWT, owner-scoped
Auth: register/login → JWT (auth/)
g.start_time / g.request_id set in middleware
```

Entrypoints and important edges — **not** every variable.

### Full symbol graph (usually not worth it here)

- Costly to keep fresh (“change file → update graph”)
- Stale edges → wrong assumptions → more fixes + more file reads
- For a small API like `expense-api`, reading real files is often cheaper than maintaining the graph

### Better ROI at this project size

| Thing | Helps tokens? | Worth it? |
|-------|---------------|-----------|
| Cursor / IDE codebase index | Yes (search without pasting the whole tree) | Already available |
| Short architecture / wiring note (README or this file) | Yes for registration questions | Good |
| Full fn/class/var knowledge graph | Maybe in huge monorepos | Overkill here |
| Update graph on every tiny edit | Maintenance cost | Usually no |

---

## Practical takeaway

1. Agents do **not** ship with a lasting fn/class/var graph of your repo.
2. A **curated, small wiring map** can reduce tokens if kept accurate and consulted first.
3. Prefer **1-page architecture / registration notes** over a full knowledge graph for this codebase.
4. Source of truth stays the code; any index is a cache and can go stale.

---

## Related project wiring (quick reference)

| Defines | Wired in |
|---------|----------|
| `expenses` / `auth` blueprints | `_register_blueprints` in `app/__init__.py` |
| `register_middleware` | `create_app()` in `app/__init__.py` |
| `register_error_handlers` | `create_app()` in `app/__init__.py` |
| Models on metadata | `_init_database` (import + `db.create_all`) |

Response timing reminder (`middleware.py`):

```text
elapsed_ms = (now − start) × 1000
```

`g.get("start_time", time.perf_counter())` is a safety default so missing `start_time` yields ~0 ms instead of `AttributeError`.
