# Unifier — MVP Specification

## What This Is

A cross-layer dependency graph for AI coding agents, exposed as an MCP server. An agent asks "what depends on this node?" and gets an evidenced subgraph spanning code, database, third-party libraries, and live runtime — not just the one repo it has open.

Built in Python. Graph stored in FalkorDB (Cypher). One repo to start.

---

## Architecture Overview

```
catalog.yaml (human-declared ground truth)
       │
       ▼
┌──────────────────────────────────────────────┐
│              Ingestion Layer                  │
│                                              │
│  ┌───────────┐ ┌──────────┐ ┌─────────────┐ │
│  │ Code      │ │ Lockfile │ │ DB Schema   │ │
│  │ Parser    │ │ Parser   │ │ Introspector│ │
│  │(TreeSitter)│ │          │ │             │ │
│  └─────┬─────┘ └────┬─────┘ └──────┬──────┘ │
│        │             │              │        │
│  ┌─────┴─────┐ ┌────┴──────┐ ┌─────┴──────┐ │
│  │ IaC       │ │ Vuln      │ │ Runtime    │ │
│  │ Parser    │ │ Scanner   │ │ Adapter    │ │
│  │(Terraform)│ │(OSV/Depbot)│ │(OTel/Mesh)│ │
│  └─────┬─────┘ └────┬──────┘ └─────┬──────┘ │
│        │             │              │        │
│        ▼             ▼              ▼        │
│  ┌──────────────────────────────────────┐    │
│  │        Entity Resolver               │    │
│  │  (deterministic keys first → LLM)    │    │
│  └──────────────┬───────────────────────┘    │
└─────────────────┼────────────────────────────┘
                  ▼
          ┌──────────────┐
          │   FalkorDB   │
          │  (Cypher)    │
          └──────┬───────┘
                 ▼
          ┌──────────────┐
          │ UI (Reactjs) │
          │              │
          └──────────────┘
```

---

## Graph Schema

### Node Types

| Node         | Key Properties                                          | Source             |
|--------------|---------------------------------------------------------|--------------------|
| Service      | name, team, tier, language, healthcheck_url              | catalog.yaml       |
| Function     | name, file_path, line_start, line_end, signature         | Tree-sitter        |
| Class        | name, file_path, line_start, line_end                    | Tree-sitter        |
| Module       | name, file_path                                          | Tree-sitter        |
| Library      | name, version, ecosystem (pip/npm/cargo/etc)             | Lockfile parser    |
| Resource     | identifier, type (s3/sqs/kafka/redis/cdn), arn_or_url    | catalog.yaml + IaC |
| Table        | name, schema, database_identifier                        | DB introspection   |
| Column       | name, data_type, nullable, table_name                    | DB introspection   |
| TerraformRes | resource_type, resource_name, module_path                | IaC parser         |
| Vulnerability| cve_id, severity, fixed_version, published_date          | OSV/Dependabot     |

### Edge Types

| Edge           | From → To              | Source          | Meaning                                       |
|----------------|------------------------|-----------------|-----------------------------------------------|
| calls          | Function → Function    | Tree-sitter     | Static call graph                             |
| imports        | Module → Module        | Tree-sitter     | Import/require                                |
| contains       | Class → Function       | Tree-sitter     | Method belongs to class                       |
| defined_in     | Function → Module      | Tree-sitter     | Function lives in this file                   |
| depends_on     | Service → Library      | Lockfile        | Direct or transitive dependency               |
| queries        | Function → Table       | Static analysis | Function contains SQL/ORM call hitting table  |
| uses           | Service → Resource     | Static analysis | Code makes SDK call to this resource          |
| provisions     | TerraformRes → Resource| IaC parser      | IaC creates this resource (≠ uses)            |
| owns           | Service → Table        | catalog.yaml    | Declared ownership                            |
| owns           | Service → Resource     | catalog.yaml    | Declared ownership                            |
| has_column     | Table → Column         | DB introspection| Schema structure                              |
| foreign_key    | Column → Column        | DB introspection| FK relationship                               |
| invokes        | Service → Service      | Runtime adapter | Observed service-to-service call              |
| affects        | Vulnerability → Library| Vuln scanner    | CVE applies to this library version           |

### Edge Metadata (on every edge)

```
source: declared | iac | static | runtime | scanner
confidence: float 0-1
evidence: string (what produced this edge)
timestamp: datetime (when last confirmed)
```

---

## Features

### 1. Catalog Parser

**Input:** `catalog.yaml` at repo root.

**Schema:**

```yaml
name: "unifier"
team: "platform-eng"
tier: "critical"
language: "python"

healthcheck:
  endpoint: "https://www.myapp.unifier.com"

repository:
  codebase:
    url: https://github.com/myapp
  infrastructure:                       # optional
    url: https://github.com/myapp_tf

runtime:                                # optional for MVP
  kubernetes:
    namespace: "myapp-prod"
    deployment: "unifier"

resources:
  - type: postgres
    identifier: "unifier-primary"
    owns: ["orders", "order_items"]
  - type: s3
    identifier: "unifier-uploads"
    owns: ["raw/", "processed/"]
  - type: sqs
    identifier: "unifier-events-queue"
  - type: kafka
    identifier: "order-events"
    owns: ["order.created", "order.shipped"]

identifiers:
  tags:
    k8s-label: "app=unifier"
    aws-tag: "Service=unifier"
```

**Behaviour:**
- Validate schema on load, fail loudly on missing required fields (name, team, language, repository.codebase)
- Create Service node + Resource nodes + declared `owns` edges
- Every edge created tagged `source: declared, confidence: 1.0`

---

### 2. Code Graph (Tree-sitter)

**Input:** Cloned codebase repo. Language from catalog.

**Behaviour:**
- Parse every source file with the Tree-sitter grammar matching `catalog.language`
- Extract: functions, classes, modules, import statements, call expressions
- Build nodes: Function, Class, Module
- Build edges: `calls`, `imports`, `contains`, `defined_in`
- All edges tagged `source: static, confidence: 1.0`

**SDK/DB Call Detection (within the same pass):**
- Pattern-match known SDK call shapes in the AST:
  - Database: SQLAlchemy models, raw SQL strings, psycopg/asyncpg calls → extract table names → `queries` edge to Table node
  - AWS: `boto3.client('s3').get_object(Bucket='X')` → `uses` edge to Resource node with identifier X
  - HTTP clients: `requests.get('https://...')`, `httpx`, `aiohttp` → `uses` edge to Resource node (candidate, lower confidence)
- Match extracted identifiers against declared Resources in catalog
- Unmatched identifiers: create Resource node anyway, tag edge `source: static, confidence: 0.6, evidence: "inferred from SDK call at file:line"`

**Supported language for MVP:** Python. One grammar, full depth.

---

### 3. Lockfile Parser

**Input:** Lockfile in repo root — `poetry.lock`, `requirements.txt` + `pip freeze`, `package-lock.json`, `Cargo.lock`, `go.sum`.

**Behaviour:**
- Detect lockfile type automatically
- Parse all dependencies (direct + transitive)
- Create Library nodes with name, version, ecosystem
- Create `depends_on` edges from Service → Library (direct) and Library → Library (transitive)
- All edges tagged `source: static, confidence: 1.0`

---

### 4. Vulnerability Scanner Integration

**Input:** The lockfile from step 3.

**Behaviour:**
- Run `osv-scanner` CLI against the lockfile (or query OSV API directly)
- For each finding: create Vulnerability node (cve_id, severity, fixed_version)
- Create `affects` edge from Vulnerability → Library
- Attach to Library node: `has_known_vulns: true`, `max_severity: critical|high|medium|low`
- All edges tagged `source: scanner, confidence: 1.0`

**Important:** Do not build a CVE matcher. Consume osv-scanner output only.

---

### 5. Database Schema Introspection

**Input:** Connection string for each `type: postgres` resource declared in catalog.

**Behaviour:**
- Connect and introspect: tables, columns (name, type, nullable), foreign keys, indexes
- Create Table and Column nodes
- Create `has_column`, `foreign_key` edges
- Cross-reference with `owns` list from catalog: if catalog says `owns: ["orders"]`, verify table exists, create `owns` edge from Service → Table
- All edges tagged `source: static, confidence: 1.0`

**MVP scope:** PostgreSQL only. One connector.

---

### 6. IaC Parser (optional — only if `repository.infrastructure` is set)

**Input:** Cloned infrastructure repo. Parse `terraform.tfstate` or run `terraform show -json`.

**Behaviour:**
- Extract all resources from state: create TerraformRes nodes
- Create `provisions` edge from TerraformRes → Resource when the provisioned resource matches a declared Resource by identifier, ARN, or tags
- Edge type is strictly `provisions` — this means "IaC created it", NOT "service uses it"
- Unmatched Terraform resources: create Resource node, tag `source: iac, confidence: 0.8, evidence: "provisioned by module X but not declared in catalog"`
- All edges tagged `source: iac`

**If no infrastructure repo declared:** skip entirely. Resources come from catalog declarations + code-inferred `uses` edges only.

---

### 7. Runtime Adapter (one, swappable)

**Input:** Whichever telemetry source exists in the target environment.

**Adapter interface (all adapters implement the same contract):**

```python
class RuntimeAdapter(Protocol):
    def get_service_edges(self) -> list[ServiceEdge]:
        """Returns observed service-to-service communication edges."""
        ...

@dataclass
class ServiceEdge:
    source_service: str      # workload name / OTel service.name
    target_service: str
    protocol: str            # http, grpc, tcp
    rate_per_minute: float
    error_rate: float
    last_seen: datetime
```

**MVP adapters (build one, stub the others):**
- **Istio/Envoy metrics:** scrape `istio_requests_total` from Prometheus, extract source/destination workload labels
- **OpenTelemetry:** query Tempo/Jaeger API for service-to-service span summaries
- **eBPF/Hubble:** query Hubble API for L7 flow summaries

**Behaviour:**
- Normalize all output to `ServiceEdge`
- Create `invokes` edges between Service nodes
- Match workload names to declared Service names via `identifiers.tags` in catalog
- Unmatched names: flag for entity resolution
- All edges tagged `source: runtime, confidence: 0.9`

---

### 8. Entity Resolution

**Purpose:** Match identities across layers. The same service appears as a repo name, a K8s deployment, an OTel `service.name`, a Terraform module, and an AWS tag value.

**Two-pass approach:**

**Pass 1 — Deterministic (always runs first):**
- Match on `identifiers.tags` from catalog (exact key-value match)
- Match on naming conventions (configurable regex)
- Match on shared identifiers (ARN, resource ID)
- Confidence: 1.0 for exact tag match, 0.9 for naming convention match

**Pass 2 — LLM-assisted (residual only):**
- For unmatched nodes: send candidate pairs + their properties to LLM
- LLM returns: match/no-match, confidence score, evidence string
- Auto-merge if confidence > 0.85
- Queue for human review if 0.5 < confidence < 0.85
- Discard if confidence < 0.5
- **Hard rule: LLM never creates an edge with no evidence. Every merge includes the evidence string.**

**Output:** Merge operations applied to the graph (two nodes become one, edges deduplicated).

---

### 9. Graph Store (FalkorDB)

**Setup:**
- FalkorDB instance (Docker for local dev)
- Single graph namespace per service for MVP
- Cypher for all queries

**Indexing:**
- Index on: `Service.name`, `Function.name`, `Library.name`, `Table.name`, `Resource.identifier`, `Vulnerability.cve_id`

**Write pattern:**
- Full rebuild on first ingest
- Incremental updates on subsequent runs (diff changed files only)

---

### 10. MCP Server

**Two tools only:**

**`get_blast_radius(node_type, node_identifier, depth=3)`**
- Starting from the identified node, traverse all incoming edges up to `depth` hops
- Return: list of affected nodes, the path to each, edge metadata (source, confidence, timestamp)
- Use case: "what breaks if I change this function / drop this table / upgrade this library"

**`get_dependencies(node_type, node_identifier, depth=3)`**
- Starting from the identified node, traverse all outgoing edges up to `depth` hops
- Return: list of dependency nodes, the path to each, edge metadata
- Use case: "what does this service / function / library depend on"

**Response format:**

```json
{
  "query_node": {"type": "Table", "identifier": "orders"},
  "results": [
    {
      "node": {"type": "Function", "identifier": "create_order", "file": "src/orders/service.py", "line": 42},
      "path": [
        {"edge": "queries", "source": "static", "confidence": 1.0, "evidence": "SQLAlchemy query at service.py:45"}
      ]
    },
    {
      "node": {"type": "Service", "identifier": "billing-service"},
      "path": [
        {"edge": "queries", "source": "static", "confidence": 1.0, "evidence": "SQLAlchemy query at service.py:45"},
        {"edge": "invokes", "source": "runtime", "confidence": 0.9, "evidence": "OTel trace, 240 calls/min avg"}
      ]
    }
  ],
  "metadata": {
    "graph_freshness": "2026-07-06T14:30:00Z",
    "total_nodes_traversed": 47,
    "edges_below_confidence_threshold": 2
  }
}
```

---

### 11. Freshness (minimal)

- **Git webhook endpoint:** receives push events, re-parses only changed files, updates graph incrementally
- **CLI command `unifier sync`:** manually triggers full re-sync of all layers (IaC, DB schema, runtime, vuln scan)
- **Staleness tracking:** every node/edge has `last_updated` timestamp, returned in every query

---

### 12. CLI

**Commands:**

- `unifier init` — validate catalog.yaml, set up FalkorDB graph
- `unifier ingest` — run full ingestion pipeline (code → lockfile → DB → IaC → runtime → vulns → entity resolution)
- `unifier sync` — re-run all adapters, update graph
- `unifier query blast-radius <node_type> <identifier>` — CLI wrapper around the MCP tool
- `unifier query deps <node_type> <identifier>` — CLI wrapper around the MCP tool
- `unifier status` — show graph stats (node counts by type, edge counts, staleness, unresolved entity matches)

---

## Tech Stack

| Component          | Technology                              |
|--------------------|-----------------------------------------|
| Language           | Python 3.14                             |
| Graph DB           | FalkorDB (Docker)                       |
| Code parsing       | tree-sitter + tree-sitter-python        |
| Lockfile parsing   | custom (poetry.lock, requirements.txt)  |
| Vuln scanning      | osv-scanner CLI or OSV API              |
| DB introspection   | psycopg / SQLAlchemy inspect            |
| IaC parsing        | json (terraform show -json output)      |
| Runtime            | prometheus-api-client or OTel API       |
| Entity resolution  | deterministic matcher + Anthropic API   |
| MCP server         | mcp python SDK                          |
| CLI                | click or typer                          |
| Frontend           | ReactJS                                 |

---

---

## Phase 12 — UI Redesign + Multi-Repo Project Model

### Objective

Replace the current single-canvas query UI with a project-centric dashboard. A **project** is the top-level unit: it owns multiple repos of different types, declares resources, and groups all graph data under one name. The UI provides a fixed sidenav listing all projects; selecting one reveals an overview (repos, health, dependencies, vulns) and a graph tab for visual exploration.

---

### 12.1 Data Model: Multi-Repo Project

#### catalog.yaml schema (breaking change)

Replace the single `repository` block with a `repositories` list. Each entry has a `type` and a `url`; infrastructure repos may also declare a `state` path (local tfstate file or S3 URI).

```yaml
name: "unifier"
team: "platform-eng"
tier: "critical"
language: "python"

healthcheck:
  endpoint: "http://localhost:8001/api/v1/system/health"

repositories:
  - type: backend
    url: https://github.com/org/unifier
  - type: frontend
    url: https://github.com/org/unifier-ui
  - type: infrastructure
    url: https://github.com/org/unifier-tf
    state: ./terraform/terraform.tfstate   # optional: local path or s3://...

resources:
  - type: postgres
    identifier: "unifier-primary"
    owns: ["users", "sessions"]
  - type: s3
    identifier: "unifier-uploads"

identifiers:
  tags:
    env: "local"
```

**Allowed `type` values:** `backend`, `frontend`, `infrastructure`, `data-pipeline`, `mobile`, `library`

**Behaviour:**
- `catalog.yaml` is loaded and validated the same way; `repositories` replaces `repository`
- The ingestion router picks which ingesters to run based on type (backend → code graph, infrastructure → terraform, etc.)
- The `ServiceNode` in FalkorDB gains a `repos` property (JSON-serialised list) for display
- Backward-compatible: if the old `repository` key is present, treat the codebase URL as a single `backend` repo and the infrastructure URL as a single `infrastructure` repo

#### Pydantic schema (`app/catalog/schema.py`)

```python
class RepoEntry(BaseModel):
    type: Literal["backend", "frontend", "infrastructure", "data-pipeline", "mobile", "library"]
    url: str
    state: str | None = None   # tfstate path/URI — only meaningful for infrastructure repos

class RepositoryConfig(BaseModel):
    # New form
    repositories: list[RepoEntry] | None = None
    # Legacy form (kept for backward compat)
    codebase: CodebaseRepo | None = None
    infrastructure: InfrastructureRepo | None = None

    @model_validator(mode="after")
    def normalise(self) -> "RepositoryConfig": ...  # converts legacy → repositories list
```

---

### 12.2 New API Endpoints

All under `/api/v1/projects/`.

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/projects` | List all projects (Service nodes). Returns name, team, tier, health status, repo count. |
| `GET` | `/api/v1/projects/{name}` | Full project detail: repos, resources, dependency summary, vuln count, last-ingested timestamp. |
| `GET` | `/api/v1/projects/{name}/health` | Live healthcheck ping for every healthcheck URL declared in the catalog. |
| `GET` | `/api/v1/projects/{name}/graph` | Blast-radius or dependency graph scoped to this project (wraps existing traversal). |

#### Response shape — `GET /api/v1/projects`
```json
[
  {
    "name": "unifier",
    "team": "platform-eng",
    "tier": "critical",
    "repo_count": 2,
    "health": "unknown",
    "library_count": 112,
    "vuln_count": 1
  }
]
```

#### Response shape — `GET /api/v1/projects/{name}`
```json
{
  "name": "unifier",
  "team": "platform-eng",
  "tier": "critical",
  "repositories": [
    { "type": "backend", "url": "https://github.com/org/unifier", "state": null }
  ],
  "resources": [
    { "type": "postgres", "identifier": "unifier-primary" }
  ],
  "stats": {
    "library_count": 112,
    "direct_count": 30,
    "transitive_count": 82,
    "vuln_count": 1,
    "function_count": 240,
    "module_count": 18
  },
  "last_ingested": "2026-07-06T14:00:00+00:00"
}
```

---

### 12.3 Frontend Redesign

#### Layout

```
┌──────────────────────────────────────────────────────────┐
│ ◆ Unifier        [fixed 240px sidenav] │  main content   │
│──────────────────────────────────────── │                 │
│ PROJECTS                               │                 │
│  ● unifier          (healthy)          │                 │
│  ○ payments-svc     (unknown)          │                 │
│  ○ data-pipeline    (unknown)          │                 │
│                                        │                 │
│                                        │                 │
└────────────────────────────────────────┴─────────────────┘
```

#### Color tokens (Tailwind CSS custom vars in `index.css`)

```css
:root {
  --bg:       #0a0a0a;
  --surface:  #111111;
  --border:   #222222;
  --text:     #ffffff;
  --muted:    #666666;
  --accent:   #ffffff;
  --healthy:  #22c55e;
  --warn:     #f59e0b;
  --error:    #ef4444;
}
```

Tailwind classes map directly to these tokens; no inline styles.

#### Routes (React Router v6)

| Path | Component | Description |
|------|-----------|-------------|
| `/` | Redirect → `/projects` | |
| `/projects` | `ProjectsIndex` | Empty state prompt or redirect to first project |
| `/projects/:name` | `ProjectDetail` | Overview tab (default) |
| `/projects/:name/graph` | `ProjectDetail` (graph tab active) | React Flow canvas scoped to project |

#### Component tree

```
App
├── Sidebar                      # fixed 240px, project list
│   ├── AppLogo
│   ├── ProjectList              # fetches GET /api/v1/projects
│   │   └── ProjectItem          # name + health dot
│   └── (future: Settings link)
└── <Outlet>
    ├── ProjectsIndex            # shown at /projects if no project selected
    └── ProjectDetail            # shown at /projects/:name
        ├── ProjectHeader        # name, team, tier badge
        ├── TabBar               # Overview | Graph
        ├── OverviewTab
        │   ├── HealthCard       # live healthcheck status per endpoint
        │   ├── RepoList         # repos with type badge + URL
        │   ├── DependencySummary# library count, direct/transitive, vuln count
        │   └── ResourceList     # declared resources
        └── GraphTab
            ├── QueryBar         # mode toggle (blast-radius/dependencies) + depth
            └── GraphCanvas      # React Flow — existing component, scoped to project
                └── NodeInspector# right panel on node click
```

#### Key behaviours

- **Project list polling**: `useProjects()` — `useQuery` with `refetchInterval: 30_000`
- **Health badge**: green dot = healthy, amber = degraded/timeout, gray = unknown (no healthcheck declared)
- **Tab state**: preserved in the URL path (`/projects/:name` vs `/projects/:name/graph`); no URL search params
- **GraphTab default query**: on mount, auto-runs blast-radius for the project's Service node at depth 3
- **NodeInspector**: rendered inside GraphTab as a right panel (not a global panel)
- **Empty state**: if no projects ingested yet, show instructions to run `unifier ingest`

---

### 12.4 File Changes

#### Backend
```
app/catalog/schema.py          # add RepoEntry, update RepositoryConfig
app/catalog/loader.py          # handle new repositories list + legacy compat
app/api/v1/routes/projects.py  # new — GET /projects, GET /projects/{name}, /health, /graph
app/api/v1/routes/__init__.py  # register projects router
app/repository/projects.py     # new — graph queries for project list + detail stats
```

#### Frontend
```
frontend/src/
├── App.tsx                    # add React Router, Sidebar layout
├── components/
│   ├── Sidebar.tsx            # new
│   ├── ProjectList.tsx        # new
│   ├── ProjectDetail.tsx      # new (replaces current App layout)
│   ├── OverviewTab.tsx        # new
│   ├── GraphTab.tsx           # new (wraps existing GraphCanvas + QueryBar)
│   ├── HealthCard.tsx         # new
│   ├── RepoList.tsx           # new
│   ├── DependencySummary.tsx  # new
│   ├── GraphCanvas.tsx        # existing — kept, QueryBar integrated into GraphTab
│   ├── NodeInspector.tsx      # existing — kept
│   └── QueryBar.tsx           # existing — kept
├── api/
│   ├── hooks.ts               # add useProjects, useProject, useProjectHealth
│   └── types.ts               # add ProjectSummary, ProjectDetail types
└── index.css                  # update color tokens
```

---

### 12.5 Testing

#### Backend (pytest)
- `tests/api/v1/routes/test_projects.py` — list endpoint returns array; detail returns stats; health endpoint returns status per URL
- `tests/repository/test_projects.py` — graph queries return correct counts
- `tests/catalog/test_schema.py` — new `repositories` list validates; legacy `repository` converts correctly

#### Frontend (Vitest)
- `src/test/hooks.test.ts` — `useProjects`, `useProject`, `useProjectHealth` hooks
- `src/test/Sidebar.test.tsx` — renders project list; highlights active project
- `src/test/ProjectDetail.test.tsx` — tab switching; overview data renders

---

## Explicitly Deferred (not in MVP)

- NL-to-Cypher / chat interface
- Multi-repo ingestion
- Multi-language support (add grammars later)
- Network / security group / VPC layer
- IAM / resource-policy-based usage inference
- Live cloud-account scanning (CloudQuery/Steampipe fallback)
- Drift detection (declared vs observed reconciliation)
- Multi-environment (prod/staging/dev)
- SBOM generation
- License compliance scanning
- Reachability analysis for vulns (post-MVP — uses call graph + runtime to filter CVEs by actual reachability)

---

## Success Criteria

The MVP is done when you can:

1. Point it at one Python repo with a `catalog.yaml`
2. Run `unifier ingest`
3. Ask via MCP: `get_blast_radius("Table", "orders")` and get back the functions that query it, the service that owns those functions, the libraries it depends on, and the other services that call it at runtime — with evidence and confidence on every edge
4. Ask via MCP: `get_dependencies("Library", "requests")` and get back which functions import it, whether it has known CVEs, and what severity
5. Every edge in the response has: source, confidence, evidence, timestamp
