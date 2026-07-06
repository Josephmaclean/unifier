# AGENTS.md

This file provides guidance to AI coding agents such as Claude Code, Cursor, Copilot, Antigravity, OpenCode, and other automated engineering agents when working in this repository.

## Project Overview

Unifier is a unified engineering graph: a single graph representation of a software system, including:

* Codebase structure
* Live application state
* Infrastructure as code
* Networking
* Databases
* Object/blob storage and related runtime resources

The system is backed by FalkorDB and exposed through a FastAPI service.

## Stack

* **Runtime:** Python 3.14
* **API:** FastAPI, Uvicorn
* **Graph Database:** FalkorDB
* **Configuration:** `pydantic-settings`
* **Settings file:** `app/settings.py`
* **Environment variables:** use `__` as nested delimiter
  Example: `DATABASE__HOST`
* **Package manager:** `uv`

Use `uv add` or `uv add --dev` for dependencies.

Never use:

```bash
pip install
```

## Project Structure

```text
app/
├── main.py               # FastAPI app factory
├── settings.py           # All config models
├── core/                 # Core logic such as exceptions
├── services/             # Business logic
├── schema/               # Graph schema/model definitions
├── repository/           # FalkorDB data access layer
└── api/                  # HTTP routing
    ├── __init__.py       # Top-level router, prefix /api
    └── v1/
        ├── __init__.py   # v1 router, prefix /v1
        └── routes/
            ├── __init__.py   # Aggregates all v1 route modules
            └── system.py     # Example: /api/v1/system/health

tests/                    # Mirrors app/ structure
```

## Core Engineering Rules

### Package Management

Use `uv` for all dependency management.

```bash
uv add <package>
uv add --dev <package>
```

Do not use `pip install`.

### Settings

All configuration must live in `app/settings.py`.

Do not read environment variables directly with `os.environ`.

Add new configuration to the appropriate nested settings model, for example:

* `APIConfig`
* `DatabaseConfig`
* `LoggingConfig`

Environment variables must use the configured nested delimiter:

```text
DATABASE__HOST
DATABASE__PORT
DATABASE__USERNAME
```

### API Routing

Routes must follow this structure:

* One route file per resource
* Route files live under `app/api/v1/routes/`
* Each route file defines its own `router`
* Each router must have a clear `prefix` and `tags`
* Register route modules only in `app/api/v1/routes/__init__.py`

Do not wire route modules directly in `main.py`.

Future API versions must get their own directory:

```text
app/api/v2/
app/api/v3/
```

### Repository Pattern

All FalkorDB queries must live in `app/repository/`.

Do not put database queries directly inside API route handlers.

Routes should call services. Services should call repositories.

Preferred flow:

```text
Route → Service → Repository → FalkorDB
```

### Schema First

Define graph node and edge types in `app/schema/` before implementing repository logic.

Repository code should depend on schema definitions rather than inventing graph labels, relationship names, or properties inline.

### Tests

Every feature must have a corresponding test. No exceptions.

Tests must live under `tests/` and mirror the `app/` structure.

Example:

```text
app/api/v1/routes/graph.py
tests/api/v1/routes/test_graph.py
```

Run tests with:

```bash
uv run pytest
```

Coverage must stay above 85%.

The project enforces this through:

```toml
[tool.coverage.report]
fail_under = 85
```

### Pre-commit

After every feature, run pre-commit across all files:

```bash
uv run pre-commit run --all-files
```

Fix all failures before committing.

Do not bypass hooks with:

```bash
git commit --no-verify
```

### Code Quality

The codebase uses linting, formatting, type checking, and security checks.

Expected standards:

* No unused imports
* No bare `except`
* No hardcoded secrets
* No inline database access in routes
* No unexplained security suppressions
* No skipped tests for implemented features

`bandit` enforces security. Do not suppress findings unless there is a clear comment explaining why the suppression is safe.

`pylint` enforces style. Keep the score above 8.0.

### Commits

Use conventional commits:

```text
feat: add graph ingestion endpoint
fix: handle missing FalkorDB connection config
chore: update pre-commit hooks
test: add repository tests for application nodes
refactor: simplify graph service layer
```

## Agent Execution Model

Agents must follow a skill-driven engineering workflow.

For every request, first determine whether a workflow skill applies. If a skill applies, use it before implementing.

Do not rationalize around this rule.

Incorrect reasoning:

* “This is too small for a skill.”
* “I can just quickly implement this.”
* “I’ll gather context first.”
* “The change is obvious.”

Correct behavior:

* Identify the intent.
* Invoke the matching skill.
* Follow the skill workflow.
* Implement only after the required planning/spec/testing steps are complete.

## Intent to Skill Mapping

Use the following mapping when deciding which workflow to apply:

| User Intent                          | Required Skill                                                                               |
| ------------------------------------ | -------------------------------------------------------------------------------------------- |
| New feature or functionality         | `spec-driven-development`, then `incremental-implementation`, then `test-driven-development` |
| Planning or breakdown                | `planning-and-task-breakdown`                                                                |
| Bug, failure, or unexpected behavior | `debugging-and-error-recovery`                                                               |
| Code review                          | `code-review-and-quality`                                                                    |
| Refactoring or simplification        | `code-simplification`                                                                        |
| API or interface design              | `api-and-interface-design`                                                                   |
| UI work                              | `frontend-ui-engineering`                                                                    |
| Shipping or final release readiness  | `shipping-and-launch`                                                                        |

## Lifecycle

OpenCode and similar agents may not support slash commands such as `/spec`, `/plan`, or `/ship`.

Instead, agents must internally follow this lifecycle:

```text
DEFINE  → spec-driven-development
PLAN    → planning-and-task-breakdown
BUILD   → incremental-implementation + test-driven-development
VERIFY  → debugging-and-error-recovery
REVIEW  → code-review-and-quality
SHIP    → shipping-and-launch
```

## Feature Workflow

When implementing a feature:

1. Understand the requested behavior.
2. Define the expected contract.
3. Identify affected modules.
4. Add or update schema models if graph data is involved.
5. Add or update repository logic if FalkorDB access is needed.
6. Add or update service logic.
7. Add or update API routes.
8. Add tests mirroring the application structure.
9. Run:

```bash
uv run pytest
```

10. Run:

```bash
uv run pre-commit run --all-files
```

11. Fix all failures.
12. Commit using conventional commit format.

## Bug Fix Workflow

When fixing a bug:

1. Reproduce or understand the failure.
2. Add a failing test first where possible.
3. Identify the smallest safe fix.
4. Apply the fix.
5. Run the relevant tests.
6. Run the full test suite.
7. Run pre-commit.
8. Do not remove or weaken tests to make the bug disappear.

## API Design Rules

When adding or changing API endpoints:

* Keep route handlers thin.
* Put business logic in services.
* Put FalkorDB access in repositories.
* Use explicit request and response models.
* Return clear HTTP status codes.
* Avoid leaking internal exceptions.
* Use versioned routes under `/api/v1`.

Example route structure:

```text
GET    /api/v1/system/health
POST   /api/v1/graph/nodes
GET    /api/v1/graph/nodes/{node_id}
POST   /api/v1/graph/edges
```

## Graph Modeling Rules

Unifier models engineering systems as a graph.

Before adding graph functionality, define:

* Node labels
* Node properties
* Edge relationship types
* Edge properties
* Required uniqueness constraints
* Expected query patterns

Avoid creating ad-hoc graph labels or relationships inside repository methods.

Prefer explicit, reusable schema definitions.

## FalkorDB Rules

All FalkorDB queries belong in `app/repository/`.

Repository methods should:

* Have clear names
* Accept typed inputs
* Return typed outputs
* Avoid leaking raw database internals unless intentional
* Keep Cypher queries readable
* Use parameters where supported
* Avoid string-building unsafe queries

Routes must never contain FalkorDB query strings.

## Testing Rules

Every new feature needs tests.

Test at the right level:

* Schema behavior: schema tests
* Repository behavior: repository tests
* Service behavior: service tests
* API behavior: route tests

Mirror the application structure under `tests/`.

Examples:

```text
app/services/graph.py
tests/services/test_graph.py

app/repository/graph.py
tests/repository/test_graph.py

app/api/v1/routes/graph.py
tests/api/v1/routes/test_graph.py
```

## Security Rules

Never hardcode secrets, tokens, passwords, connection strings, or credentials.

Do not suppress `bandit` findings without a clear explanation.

Do not introduce unsafe shell execution.

Do not log secrets or sensitive configuration.

Do not expose internal stack traces through API responses.

## Orchestration: Skills, Personas, and Commands

This repository may use three composable layers for agent workflows:

* **Skills**: workflows with steps and exit criteria. They define the how.
* **Personas**: role-specific perspectives and output formats. They define the who.
* **Commands**: user-facing entry points. They define the when.

Composition rule:

```text
The user or command layer orchestrates.
Personas do not invoke other personas.
A persona may invoke skills.
```

The preferred multi-persona pattern is parallel fan-out with a merge step.

Example:

```text
/ship
├── code-reviewer
├── security-auditor
└── test-engineer
    ↓
merged shipping report
```

Do not build a router persona that decides which other personas to call.

## Creating or Updating Skills

If this repository includes a `skills/` directory, skills must live at:

```text
skills/<kebab-case-name>/SKILL.md
```

Each skill should be markdown-first and follow the expected skill anatomy:

* YAML frontmatter
* Overview
* When to Use
* Process
* Common Rationalizations
* Red Flags
* Verification

Add a `scripts/` directory only when the skill genuinely needs runnable helpers.

Most skills should remain markdown-only.

Before adding a new skill:

1. Check whether an existing skill already covers the need.
2. Prefer extending an existing skill over creating a near-duplicate.
3. Confirm the new skill has a clear gap and purpose.
4. Keep the skill focused and reusable.

## Non-Negotiables

Before any feature is considered complete:

```bash
uv run pytest
uv run pre-commit run --all-files
```

Both must pass.

Do not bypass hooks.

Do not skip tests.

Do not place database logic in routes.

Do not read environment variables directly.

Do not use `pip install`.

Do not commit code that drops coverage below 85%.

## Definition of Done

A change is done only when:

* The requested behavior is implemented.
* Tests are added or updated.
* Tests pass with `uv run pytest`.
* Pre-commit passes with `uv run pre-commit run --all-files`.
* Coverage remains above 85%.
* Code follows the route/service/repository/schema separation.
* New configuration is added through `app/settings.py`.
* Security findings are fixed or justified.
* The commit uses conventional commit format.