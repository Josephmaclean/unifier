# Agents Guide

## Project Overview
Unifier is a unified engineering graph — a single graph representation of codebase, live application state, infrastructure as code, networking, and database, backed by FalkorDB and served via FastAPI.

## Stack
- **Runtime:** Python 3.14, FastAPI, Uvicorn
- **Graph DB:** FalkorDB
- **Config:** pydantic-settings (`app/settings.py`) — env vars use `__` as nested delimiter (e.g. `DATABASE__HOST`)
- **Package manager:** `uv` — use `uv add` / `uv add --dev`, never `pip install`

## Non-Negotiables

### After every feature
Run pre-commit across all files before committing:
```
uv run pre-commit run --all-files
```
Fix any failures before pushing. Do not bypass hooks with `--no-verify`.

### Tests
Every feature must have a corresponding test. No exceptions.
- Place tests under `tests/` mirroring the `app/` structure (e.g. `app/api/v1/routes/graph.py` → `tests/api/v1/routes/test_graph.py`)
- Run tests with `uv run pytest`
- Coverage must stay above 85% (`[tool.coverage.report] fail_under = 85` in `pyproject.toml`)

### Code quality
- `bandit` enforces security — do not suppress findings without a comment explaining why
- `pylint` enforces style — keep the score above 8.0
- No unused imports, no bare `except`, no hardcoded secrets

## Project Structure
```
app/
├── main.py               # FastAPI app factory
├── settings.py           # All config (APIConfig, DatabaseConfig, LoggingConfig)
├── schema/               # Graph schema/model definitions
├── repository/           # FalkorDB data access layer
└── api/                  # All HTTP routing
    ├── __init__.py       # Top-level router — prefix /api
    └── v1/
        ├── __init__.py   # v1 router — prefix /v1
        └── routes/
            ├── __init__.py   # Aggregates all v1 route modules
            └── system.py     # Example: prefix /system → GET /api/v1/system/health
tests/                    # Mirrors app/ structure
```

## Conventions
- Routes: one file per resource under `app/api/v1/routes/`, with its own `prefix` and `tags` set on the router
- Register new route files in `app/api/v1/routes/__init__.py` — that is the only place routes are wired together
- All future API versions get their own directory (`v2/`, etc.) following the same pattern
- Repository pattern: all FalkorDB queries live in `app/repository/`, never inline in routes
- Schema models: define node/edge types in `app/schema/` before implementing repository logic
- Settings: add new config fields to the appropriate nested model in `app/settings.py`, never read `os.environ` directly
- Commits: conventional commit format (`feat:`, `fix:`, `chore:`, etc.)
