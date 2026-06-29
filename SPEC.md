# Unifier — Build Spec

## What We're Building

A dependency graph for AI coding agents. One repo is parsed end-to-end — code structure, database schema, infrastructure resources, third-party libraries, and live runtime traffic — all land in FalkorDB. Every edge carries a source and confidence score so nothing is invented. An MCP server exposes two tools so an agent can ask "what really depends on this?" before touching anything.

**MVP loop:** code → resources → DB → runtime → agent query

---

## Graph Schema

### Node types

| Label | Key fields |
|---|---|
| `Service` | `id`, `name`, `team`, `tier`, `language`, `healthcheck` |
| `Function` | `id`, `name`, `file`, `line_start`, `line_end`, `signature` |
| `Class` | `id`, `name`, `file`, `line_start` |
| `Resource` | `id`, `name`, `type` (postgres/s3/sqs/kafka/…), `identifier` |
| `Table` | `id`, `name`, `schema`, `resource_id` |
| `Library` | `id`, `name`, `version`, `ecosystem` (npm/pypi/go/…) |

### Edge types

| Type | From → To | Extra fields |
|---|---|---|
| `calls` | Function → Function | `source`, `confidence`, `file`, `line` |
| `uses` | Function/Service → Resource/Table | `source`, `confidence`, `call_site` |
| `queries` | Function → Table | `source`, `confidence`, `query_type` (select/insert/…) |
| `provisions` | Service → Resource | `source` (terraform/pulumi/catalog), `confidence` |
| `depends_on` | Service → Library | `source`, `version_constraint` |
| `contains` | Service → Function/Class | structural, confidence 1.0 |
| `member_of` | Function → Class | structural, confidence 1.0 |

All edges carry: `source` (catalog/tree-sitter/lockfile/terraform/otel/llm), `confidence` (0.0–1.0), `created_at`, `last_seen_at`.

---

## Components

### 1. Catalog (`app/catalog/`)
Parse and validate `catalog.yaml` — the single entry point for onboarding a service.

**Schema (pydantic):**
```yaml
name: payments-api
team: payments
language: python
healthcheck: https://payments.internal/health
repositories:
   - url: github.com/acme/payments-api
     type: application
   - url: github.com/acme/infra 
     type: infrastructure
runtime:
  adapter: otel                           # otel | mesh | ebpf | none
  endpoint: http://otel-collector:4317
resources:
  - type: postgres
    name: payments-db
    identifiers: [payments_db, paymentsdb]
  - type: s3
    name: receipts-bucket
    identifiers: [acme-receipts, receipts]
  - type: sqs
    name: payment-events
    identifiers: [payment-events-queue]
```

**Responsibilities:**
- Load + validate against pydantic schema
- Produce a `Service` node + `Resource` nodes in FalkorDB
- Determine which downstream ingestion steps to run (infra only if `repository.infrastructure` is set)

---

### 2. Code Graph (`app/ingestion/code/`)
Parse source code → function/class/call graph → candidate resource-call edges.

**Steps:**
1. Walk repo files by language → tree-sitter parse → `Function`, `Class` nodes + `contains`/`member_of` edges
2. Build call graph from AST → `calls` edges (confidence 0.9, source: tree-sitter)
3. Static-analysis pass over AST: detect SDK/DB patterns:
   - `boto3.client("s3").put_object(Bucket=…)` → candidate `uses` → S3 resource
   - ORM model references → candidate `queries` → table name
   - Raw SQL strings → candidate `queries` → table name (regex + confidence 0.7)
4. Match detected identifiers against `resources:` from catalog → emit `uses`/`queries` edges

**Libraries:**
- `tree-sitter` + `tree-sitter-python` (MVP language — add others later)
- `tree-sitter-languages` (pre-built grammars, optional shortcut)

---

### 3. Dependency Manifest (`app/ingestion/manifest/`)
Parse lockfiles → `Library` nodes + `depends_on` edges. No AST, no LLM — deterministic file read.

| Ecosystem | Lockfile |
|---|---|
| Python | `poetry.lock`, `uv.lock`, `requirements.txt` |
| Node | `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml` |
| Go | `go.sum` |

---

### 4. Infra Graph (`app/ingestion/infra/`)
Only runs when `repository.infrastructure` is set in catalog.

- **Terraform:** parse `.tfstate` (JSON) or HCL via `python-hcl2` → `Resource` nodes + `provisions` edges
- **Pulumi:** parse `Pulumi.<stack>.yaml` state export → same output
- Edge type is `provisions` (proves creation), not `uses` (proves connection)
- If no infra repo: resources come from `catalog.yaml` `resources:` — fallback, not a gap

---

### 5. Resource Linking (`app/ingestion/resources/`)
Connect code calls to actual resources.

- **Postgres:** connect + `SELECT table_name, column_name, data_type FROM information_schema.columns` + FK query → `Table` nodes; match against step 2 table names → `queries` edges
- **S3/SQS/Kafka:** no schema step — `uses` edges come directly from the SDK-call identifier match in step 2

---

### 6. Runtime Adapter (`app/ingestion/runtime/`)
One adapter, swappable. Normalize to `Service → Service {rate, error_rate, p99}` edges.

| Adapter | Source |
|---|---|
| `otel` | OTel collector metrics API (MVP default) |
| `mesh` | Istio/Linkerd Prometheus scrape |
| `ebpf` | Pixie / Hubble API |
| `none` | Skip — no runtime edges |

---

### 7. Entity Resolution (`app/resolution/`)
Match candidate nodes/edges that refer to the same real entity across sources.

1. **Deterministic pass:** exact match on `identifiers` field from catalog → confidence 1.0
2. **LLM resolver (residual only):** send unmatched candidates to Claude with surrounding context → returns `(match, confidence, evidence)`
3. Auto-merge if confidence ≥ threshold (default 0.85); queue remainder for human review
4. Never emit an edge without a source and confidence

**Libraries:** `anthropic` SDK

---

### 8. Graph Store (`app/repository/`)
FalkorDB via the `falkordb` Python client (already wired).

- One graph per environment (default: `unifier`)
- All writes go through repository classes — no raw Cypher outside `app/repository/`
- Index on: `Service.name`, `Function.id`, `Resource.identifier`, `Table.name`, `Library.name`

---

### 9. MCP Server (`app/mcp/`)
Two tools only. Works on any node type — service, table, library, function.

```
get_blast_radius(node_id: str, depth: int = 3) -> subgraph
  Traverses incoming edges: what depends on this node?

get_dependencies(node_id: str, depth: int = 3) -> subgraph
  Traverses outgoing edges: what does this node depend on?
```

Both return the subgraph as structured evidence (nodes + edges with source/confidence), not a flat list.

**Library:** `mcp` (Anthropic MCP Python SDK)

---

### 10. Freshness (`app/freshness/`)
- **Git webhook:** POST `/webhooks/github` → re-parse only changed files (code graph + manifest)
- **CLI sync command:** `uv run python -m unifier sync --catalog catalog.yaml` — re-runs infra/resources/runtime full pass
- No event pipeline yet — manual or webhook triggered only

---

## API Routes (FastAPI)

```
POST   /api/v1/catalog/ingest          Ingest a catalog.yaml
GET    /api/v1/graph/node/{node_id}    Fetch a single node
GET    /api/v1/graph/blast-radius      Blast radius query
GET    /api/v1/graph/dependencies      Dependencies query
POST   /api/v1/webhooks/github         GitHub push webhook
POST   /api/v1/sync                    Manual full re-sync
GET    /api/v1/system/health           Health + DB ping
```

---

## Directory Structure

```
app/
├── api/
│   └── v1/
│       └── routes/
│           ├── __init__.py
│           ├── catalog.py
│           ├── graph.py
│           ├── sync.py
│           ├── system.py
│           └── webhooks.py
├── catalog/
│   ├── __init__.py
│   ├── loader.py          # load + validate catalog.yaml
│   └── schema.py          # pydantic models for catalog
├── ingestion/
│   ├── code/
│   │   ├── __init__.py
│   │   ├── parser.py      # tree-sitter walk + AST → nodes/edges
│   │   ├── call_graph.py  # call graph builder
│   │   └── sdk_detector.py  # SDK/DB call pattern matching
│   ├── manifest/
│   │   ├── __init__.py
│   │   ├── poetry.py
│   │   ├── uv_lock.py
│   │   └── npm.py
│   ├── infra/
│   │   ├── __init__.py
│   │   ├── terraform.py
│   │   └── pulumi.py
│   ├── resources/
│   │   ├── __init__.py
│   │   └── postgres.py    # schema introspection
│   └── runtime/
│       ├── __init__.py
│       ├── base.py        # abstract adapter
│       ├── otel.py
│       └── mesh.py
├── resolution/
│   ├── __init__.py
│   ├── deterministic.py
│   └── llm.py
├── mcp/
│   ├── __init__.py
│   └── server.py          # MCP tool definitions
├── repository/
│   ├── __init__.py
│   ├── connection.py      # FalkorDB client (exists)
│   ├── nodes.py           # node CRUD
│   └── edges.py           # edge CRUD + traversal queries
├── freshness/
│   ├── __init__.py
│   └── webhook.py
├── main.py
└── settings.py
```

---

## Libraries to Add

| Package | Purpose | Priority |
|---|---|---|
| `tree-sitter` | Code AST parsing | MVP |
| `tree-sitter-python` | Python grammar | MVP |
| `mcp` | MCP server SDK | MVP |
| `anthropic` | LLM entity resolver | MVP |
| `asyncpg` | Postgres schema introspection | MVP |
| `gitpython` | Repo cloning + diff for freshness | MVP |
| `python-hcl2` | Terraform HCL parsing | MVP |
| `pyyaml` | catalog.yaml loading | MVP (already transitive) |
| `httpx` | OTel/mesh API calls | MVP |
| `pytest-asyncio` | Async test support | Dev |
| `pytest-cov` | Coverage | Dev |
| `respx` | Mock httpx in tests | Dev |

---

## Skills / Knowledge Required

| Area | What's needed |
|---|---|
| Tree-sitter | Writing queries against ASTs; understanding node types per language grammar |
| Cypher / FalkorDB | Graph traversal queries; index creation; subgraph projection |
| MCP protocol | Tool schema definition; response format; transport (stdio vs HTTP) |
| Postgres introspection | `information_schema` queries; FK resolution |
| Terraform state | `.tfstate` JSON structure; resource address parsing |
| OTel metrics | `service.name` label conventions; metric names for request rate/errors |
| Pydantic v2 | `model_validator`, discriminated unions for multi-type resource list |
| Async Python | `asyncio`, `asyncpg`, async tree-sitter walks |
| Entity resolution | Confidence scoring; threshold tuning; evidence provenance |

---

## Deferred (explicitly out of MVP)

- IAM/policy-based usage inference
- Live cloud-account scan (no infra repo + no catalog declaration)
- Service-to-service dependency inference via outbound-call detection
- Multi-environment (prod/staging/dev)
- Drift detection (declared vs. observed)
- Network/security-group layer
- Dashboard/UI
- NL-to-Cypher / chat interface
- Multi-repo, multi-language (beyond Python MVP)
- Vulnerability enrichment (Dependabot/osv-scanner) — first stretch goal post-MVP
