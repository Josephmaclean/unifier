---

name: incremental-implementation
description: Delivers  changes incrementally. Use when implementing any feature or change that touches more than one file. Use when you're about to write a large amount of code at once, or when a task feels too big to land in one step.
-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

# Incremental Implementation for  Projects

## Overview

Build in thin vertical slices: implement one small piece, test it, verify it, then expand.

Avoid implementing an entire feature in one pass. Each increment should leave the system in a working, testable state.

This is the execution discipline that makes large Python features manageable, especially in projects using FastAPI, services, repositories, schemas, and tests.

## When to Use

Use this skill when:

* Implementing any multi-file change
* Building a new feature from a task breakdown
* Adding a new API endpoint
* Adding service and repository logic
* Refactoring existing Python code
* Introducing a new configuration option
* Adding database or graph persistence logic
* You are tempted to write more than ~100 lines before testing

## When Not to Use

Do not use this for very small changes where the scope is already minimal, such as:

* A single-line typo fix
* A single-function change
* A small test-only update
* A small documentation-only change

## The Increment Cycle

```text
┌──────────────────────────────────────┐
│                                      │
│   Implement ──→ Test ──→ Verify ──┐  │
│       ▲                           │  │
│       └───── Commit ◄─────────────┘  │
│              │                       │
│              ▼                       │
│          Next slice                  │
│                                      │
└──────────────────────────────────────┘
```

For each slice:

1. **Implement** the smallest complete piece of functionality.
2. **Test** the slice with the relevant tests.
3. **Verify** the project still works.
4. **Commit** the change with a descriptive conventional commit message.
5. **Move to the next slice** without restarting the workflow.

## Slicing Strategies

## Vertical Slices

Prefer vertical slices.

A vertical slice delivers one complete path through the stack.

Example for a FastAPI graph service:

```text
Slice 1: Define graph node schema
    → Pydantic models exist
    → Schema tests pass

Slice 2: Add repository method
    → FalkorDB query logic exists
    → Repository tests pass

Slice 3: Add service method
    → Business logic calls repository
    → Service tests pass

Slice 4: Add API endpoint
    → Route calls service
    → API tests pass

Slice 5: Register route and verify end-to-end
    → Endpoint works through /api/v1
    → Full test suite passes
```

Each slice should leave the codebase working.

## Contract-First Slicing

Use this when API consumers, frontend clients, or other services depend on your change.

```text
Slice 0: Define the API contract
    - Request model
    - Response model
    - Status codes
    - Error shape

Slice 1: Add API tests against the contract
Slice 2: Implement route and service logic
Slice 3: Implement repository logic
Slice 4: Integrate and verify end-to-end
```

Example:

```python
from pydantic import BaseModel, Field


class CreateGraphNodeRequest(BaseModel):
    node_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    properties: dict[str, str] = Field(default_factory=dict)


class GraphNodeResponse(BaseModel):
    node_id: str
    label: str
    properties: dict[str, str]
```

## Risk-First Slicing

Tackle the riskiest or least understood piece first.

Example:

```text
Slice 1: Prove FalkorDB connection and query execution work.
Slice 2: Add repository method using the proven connection.
Slice 3: Add service layer.
Slice 4: Add API route.
Slice 5: Add broader test coverage.
```

If Slice 1 fails, you discover the integration issue before investing in the rest.

## Implementation Rules

## Rule 0: Simplicity First

Before writing code, ask:

```text
What is the simplest thing that could work?
```

After writing code, review it against these checks:

* Can this be done in fewer lines?
* Are these abstractions earning their complexity?
* Would a staff engineer ask, “Why didn’t you just do it directly?”
* Am I building for the current task or hypothetical future requirements?

```text
SIMPLICITY CHECK:

Bad:
A generic GraphCommandDispatcher with middleware, plugins, and lifecycle hooks
for one repository operation.

Good:
A simple GraphRepository.create_node method.

Bad:
An abstract base class for two similar services.

Good:
Two straightforward services with a shared helper only when duplication becomes real.

Bad:
A config-driven validation framework for three Pydantic models.

Good:
Three explicit Pydantic models.
```

Three similar lines of code are better than a premature abstraction.

Implement the naive, obviously correct version first. Optimize only after correctness is proven with tests.

## Rule 0.5: Scope Discipline

Touch only what the task requires.

Do not:

* Clean up adjacent code unrelated to the task
* Refactor imports in files you are not modifying
* Remove comments you do not fully understand
* Add features not in the spec
* Modernize syntax in files you are only reading
* Rename modules unless the task requires it
* Change public contracts casually
* Rewrite tests that are unrelated to the change

If you notice something worth improving outside the task scope, note it but do not fix it.

```text
NOTICED BUT NOT TOUCHING:

- app/repository/legacy_graph.py has duplicated query helpers.
- tests/services/test_graph.py could use fixtures.
- app/settings.py has a config name that could be clearer.

These are outside the current task.
Create separate follow-up tasks if needed.
```

## Rule 1: One Thing at a Time

Each increment changes one logical thing.

Bad:

```text
One commit that:
- Adds a new API route
- Refactors settings
- Changes repository interfaces
- Updates unrelated tests
- Renames modules
```

Good:

```text
Commit 1:
feat: add graph node schema models

Commit 2:
feat: add graph node repository method

Commit 3:
feat: add graph node service method

Commit 4:
feat: expose graph node creation endpoint

Commit 5:
test: add graph node API coverage
```

## Rule 2: Keep It Runnable

After each increment, the project must remain runnable and testable.

At minimum, the relevant tests should pass.

For Python projects, useful checks include:

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy app tests
uv run bandit -r app
```

For FastAPI projects, also verify the app imports successfully:

```bash
uv run python -c "from app.main import app; print(app.title)"
```

If the project is packaged, verify the package build when relevant:

```bash
uv build
```

## Rule 3: Feature Flags for Incomplete Features

If a feature is not ready for users but increments need to be merged, hide it behind a feature flag.

Prefer using the project settings system rather than reading environment variables directly.

Example with `pydantic-settings`:

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class FeatureConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FEATURES__")

    graph_ingestion_enabled: bool = False
```

Use the setting in service or route logic:

```python
from fastapi import APIRouter, Depends, HTTPException, status

from app.settings import Settings
from app.api.dependencies import get_settings

router = APIRouter(prefix="/graph", tags=["graph"])


@router.post("/ingest")
async def ingest_graph(settings: Settings = Depends(get_settings)) -> dict[str, str]:
    if not settings.features.graph_ingestion_enabled:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Graph ingestion is not enabled",
        )

    return {"status": "accepted"}
```

Safe default:

```text
Feature disabled unless explicitly enabled.
```

## Rule 4: Safe Defaults

New code should default to conservative behavior.

Example:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class CreateNodeOptions:
    overwrite_existing: bool = False
    emit_events: bool = False


async def create_node(
    request: CreateGraphNodeRequest,
    options: CreateNodeOptions | None = None,
) -> GraphNodeResponse:
    resolved_options = options or CreateNodeOptions()

    if resolved_options.overwrite_existing:
        # Explicit opt-in behavior
        ...

    if resolved_options.emit_events:
        # Explicit opt-in behavior
        ...

    ...
```

Avoid enabling risky behavior by default.

## Rule 5: Rollback-Friendly

Each increment should be independently revertable.

Prefer:

* Additive changes
* Small modifications
* Explicit tests
* Focused commits
* Clear migration boundaries

Avoid:

* Deleting old behavior and replacing it in the same commit
* Mixing refactors with features
* Changing public APIs without tests
* Combining schema changes, API changes, and unrelated cleanup

For database or graph changes:

* Define the schema first.
* Add repository behavior separately.
* Add migration or constraint changes separately where applicable.
* Document rollback implications.

## Working with Agents

When directing an agent to implement incrementally, be explicit about scope.

Example:

```text
Let's implement Task 3 from the plan.

Start with only the Pydantic request and response models.
Do not touch the repository, service, or API route yet.

After implementing, run:

uv run pytest tests/schema/test_graph.py
uv run ruff check app/schema tests/schema
```

Another example:

```text
Implement the graph node creation endpoint in slices.

Slice 1:
- Add schema models only.
- Add schema tests only.

Slice 2:
- Add repository method.
- Add repository tests.

Slice 3:
- Add service method.
- Add service tests.

Slice 4:
- Add route.
- Add API tests.

Do not combine slices.
```

Be clear about what is in scope and what is not.

## Python Increment Checklist

After each increment, verify:

* [ ] The change does one thing.
* [ ] The change completes that one thing.
* [ ] The code still imports successfully.
* [ ] Relevant tests pass.
* [ ] New behavior has tests.
* [ ] Formatting is correct.
* [ ] Linting passes.
* [ ] Type checking passes where relevant.
* [ ] Security checks pass where relevant.
* [ ] No unrelated files were modified.
* [ ] No hardcoded secrets were added.
* [ ] No bare `except` was introduced.
* [ ] No database logic was added to routes.
* [ ] The change is committed with a descriptive message.

Common verification commands:

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy app tests
uv run bandit -r app
uv run pre-commit run --all-files
```

Run each verification command after a change that could affect it.

After a successful run, do not repeat the same command unless the code changed. Re-running on unchanged code adds no information.

## Example Increment Plan for a FastAPI Feature

Task:

```text
Add support for creating graph nodes through the API.
```

Increment plan:

```text
Slice 1: Schema
- Add CreateGraphNodeRequest.
- Add GraphNodeResponse.
- Add schema validation tests.

Verify:
uv run pytest tests/schema/test_graph.py

Commit:
feat: add graph node schema models
```

```text
Slice 2: Repository
- Add GraphRepository.create_node.
- Keep Cypher query inside app/repository.
- Add repository tests.

Verify:
uv run pytest tests/repository/test_graph.py

Commit:
feat: add graph node repository method
```

```text
Slice 3: Service
- Add GraphService.create_node.
- Validate business behavior.
- Add service tests.

Verify:
uv run pytest tests/services/test_graph.py

Commit:
feat: add graph node service method
```

```text
Slice 4: API
- Add POST /api/v1/graph/nodes.
- Register route in app/api/v1/routes/__init__.py.
- Add API tests.

Verify:
uv run pytest tests/api/v1/routes/test_graph.py

Commit:
feat: expose graph node creation endpoint
```

```text
Slice 5: Full verification
- Run full test suite.
- Run pre-commit.

Verify:
uv run pytest
uv run pre-commit run --all-files

Commit if needed:
test: complete graph node creation coverage
```

## Common Rationalizations

| Rationalization                                      | Reality                                                                                   |
| ---------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| “I’ll test it all at the end.”                       | Bugs compound. A bug in Slice 1 can make Slices 2–5 wrong.                                |
| “It’s faster to do it all at once.”                  | It feels faster until something breaks and 500 changed lines hide the cause.              |
| “These changes are too small to commit separately.”  | Small commits make rollback and review easier.                                            |
| “I’ll add the feature flag later.”                   | If a feature is incomplete, it should not be user-visible.                                |
| “This refactor is small enough to include.”          | Refactors mixed with features make both harder to review and debug.                       |
| “Let me run the same command again just to be sure.” | Re-running without code changes adds no new information.                                  |
| “I need the abstraction now.”                        | Wait until the pattern exists at least three times or the current requirement demands it. |
| “I’m already in this file, so I’ll clean it up.”     | That creates unrelated diff noise and review risk.                                        |

## Red Flags

* More than 100 lines of code written without running tests
* Multiple unrelated changes in one increment
* Business logic added directly to FastAPI routes
* FalkorDB or SQL queries added inside routes
* Settings read directly from `os.environ`
* New dependency added without using the project package manager
* Test files not mirroring the app structure
* Feature work mixed with refactoring
* Build, import, or tests broken between increments
* Large uncommitted changes accumulating
* New abstraction created for one use case
* Utility file created for one-time logic
* Scope expansion with “let me just add this too”
* Same verification command run repeatedly without code changes
* Security/lint/type errors ignored until the end

## Verification

After completing all increments for a task, confirm:

* [ ] Each increment was individually tested.
* [ ] Each increment was committed separately where appropriate.
* [ ] The full test suite passes.
* [ ] Formatting passes.
* [ ] Linting passes.
* [ ] Type checking passes.
* [ ] Security checks pass.
* [ ] Pre-commit passes.
* [ ] The feature works end-to-end as specified.
* [ ] No unrelated changes remain.
* [ ] No uncommitted changes remain.

Final verification commands:

```bash
uv run pytest
uv run pre-commit run --all-files
```

## Definition of Done

A task is done only when:

* The requested behavior is implemented.
* The implementation is split into understandable increments.
* Tests exist for the new behavior.
* Existing tests still pass.
* The code follows the project architecture.
* No unrelated cleanup is mixed into the change.
* Pre-commit passes.
* The final diff is reviewable.
* The commit history tells a clear story.

## See Also

Per-increment verification is the local check.

Before declaring a task done, apply the project-wide Definition of Done as the final gate. Every increment should clear the same standing quality bar regardless of task size.

See:

```text
references/definition-of-done.md
```
