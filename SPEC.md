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
| has_function   | Class → Function       | Tree-sitter     | Method belongs to class                       |
| defines_class  | Module → Class         | Tree-sitter     | Module declares this class                    |
| defines_function | Module → Function    | Tree-sitter     | Module declares this standalone function      |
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
- Build edges: `calls`, `imports`, `has_file`, `defines_class`, `defines_function`, `has_function`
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

---

## Phase 13 — Graph Preset Views (Auto-load + View Switcher)

### Problem

The Graph tab opens to a blank canvas. The user must know which node type and identifier to type before anything renders. Without preset views, there is no guided starting point for exploring a project's code structure or dependencies.

### Objective

When the Graph tab opens, it automatically loads the project's **full dependency graph** (no user input required). A row of preset buttons lets the user switch to a focused view: Dependencies, Classes, Functions, or Infrastructure. The custom QueryBar remains available for ad-hoc exploration.

---

### 13.1 New Backend: Project Graph Views

#### Response type (`app/repository/graph_views.py`)

```python
@dataclass
class GraphNode:
    id: str           # unique stable key, e.g. "Class:PaymentService"
    node_type: str
    identifier: str
    properties: dict[str, Any]

@dataclass
class GraphEdge:
    id: str           # "source_id→target_id→edge_type"
    source_id: str
    target_id: str
    edge_type: str
    confidence: float
    source: str       # "static" | "runtime" | "declared" | "scanner"

@dataclass
class ProjectGraphResult:
    view: str                     # "overview" | "dependencies" | "classes" | "functions" | "infra"
    project: str
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    node_count: int
    edge_count: int
```

#### New endpoints (`app/api/v1/routes/projects.py`)

| Method | Path | Query | Description |
|--------|------|-------|-------------|
| `GET` | `/api/v1/projects/{name}/graph/overview` | — | Service + all directly connected Modules, Libraries, Resources (depth 2) |
| `GET` | `/api/v1/projects/{name}/graph/dependencies` | — | Service → Library nodes, confidence-coloured by vuln status |
| `GET` | `/api/v1/projects/{name}/graph/classes` | — | Class nodes + CONTAINS → Function edges, grouped by Module |
| `GET` | `/api/v1/projects/{name}/graph/functions` | — | Function nodes + CALLS edges, limited to 200 nodes |
| `GET` | `/api/v1/projects/{name}/graph/infra` | — | Resource + TerraformRes + PROVISIONS/OWNS edges |

#### Cypher queries per view

**overview** — forward traversal from Service, depth 2:
```cypher
MATCH path = (s:Service {name: $name})-[*1..2]->(n)
WHERE ALL(r IN relationships(path) WHERE r.confidence >= 0.5)
RETURN n, relationships(path) AS rels, labels(n) AS node_labels
LIMIT 300
```

**dependencies** — Service → Library only:
```cypher
MATCH (s:Service {name: $name})-[e:DEPENDS_ON]->(l:Library)
RETURN s, e, l
```

**classes** — Classes + their methods:
```cypher
MATCH (s:Service {name: $name})-[:HAS_FILE]->(m:Module)-[:DEFINES_CLASS]->(c:Class)
OPTIONAL MATCH (c)-[e:HAS_FUNCTION]->(f:Function)
RETURN c, m, e, f
```

**functions** — Function nodes + CALLS edges:
```cypher
MATCH (s:Service {name: $name})-[:HAS_FILE]->(m:Module)-[:DEFINES_FUNCTION]->(f:Function)
OPTIONAL MATCH (f)-[e:CALLS]->(g:Function)
RETURN f, m, e, g
LIMIT 200
```

**infra** — Resources + Terraform:
```cypher
MATCH (s:Service {name: $name})-[e:OWNS]->(r:Resource)
OPTIONAL MATCH (tf:TerraformRes)-[p:PROVISIONS]->(r)
RETURN s, e, r, tf, p
```

---

### 13.2 Frontend Changes

#### GraphTab behaviour

- **On mount**: auto-fetch `overview` view (no user input needed)
- **View buttons**: `[ Overview ] [ Dependencies ] [ Classes ] [ Functions ] [ Infrastructure ]` — clicking switches the active view and re-fetches
- **Active view** persists in URL: `/projects/:name/graph?view=classes` (URL search param, not a new route)
- **QueryBar**: collapsed by default, expandable via "Custom query" toggle — used for ad-hoc node+identifier queries as before

#### New hook

```typescript
function useProjectGraph(name: string, view: ProjectGraphView) {
  return useQuery<ProjectGraphResult>({
    queryKey: ["project-graph", name, view],
    queryFn: () => fetchJson(`/api/v1/projects/${name}/graph/${view}`),
    enabled: Boolean(name),
    staleTime: 60_000,
  });
}
```

#### New `buildProjectGraph()` function

Converts `ProjectGraphResult` → React Flow `{ nodes, edges }`. Node colour based on `node_type` (same mapping as existing `GraphCanvas`). Edge stroke width by confidence.

#### Updated `GraphCanvas` props

```typescript
interface Props {
  // existing: traversal result
  result?: TraversalResult;
  // new: project view result (one or the other, not both)
  projectGraph?: ProjectGraphResult;
  isLoading: boolean;
  isError: boolean;
  onNodeSelect: (node: TraversalNode | null) => void;
}
```

---

### 13.3 File Changes

#### Backend
```
app/repository/graph_views.py          # new — Cypher queries for each view
app/api/v1/routes/projects.py          # add 5 new graph view endpoints
```

#### Frontend
```
frontend/src/api/types.ts              # add GraphNode, GraphEdge, ProjectGraphResult, ProjectGraphView
frontend/src/api/hooks.ts              # add useProjectGraph hook
frontend/src/components/GraphTab.tsx   # view buttons, auto-load, QueryBar toggle
frontend/src/components/GraphCanvas.tsx# accept projectGraph prop, new buildProjectGraph()
```

---

### 13.4 Testing

#### Backend (pytest)
- `tests/repository/test_graph_views.py` — each view query returns correct shape; empty project returns empty result
- `tests/api/v1/routes/test_projects.py` — 5 new graph endpoint tests (200 + correct view name in response)

#### Frontend (Vitest)
- `src/test/hooks.test.ts` — `useProjectGraph` fetches each view; disabled when name empty

---

---

## Phase 14 — RepoNode: URL as Primary Key for Cross-Project Linking

### Problem

Repo URLs are currently stored as a plain string property on `ServiceNode`. This means:
- Two projects that both reference `https://github.com/org/payments` create no shared graph structure — there is no way to query "which projects use this repo?"
- Cross-project impact analysis (e.g. "if I change this repo, who is affected?") is impossible without scanning every service's properties

### Objective

Promote each repo URL to a first-class `RepoNode` in the graph, indexed by URL as its primary key. Services declare repos they own or depend on via typed edges. When two projects share a repo URL, they both point to the **same** `RepoNode` — enabling cross-project blast-radius queries.

---

### 14.1 New Graph Node: `RepoNode`

```python
@node("Repo")
class RepoNode:
    id: int | None = None
    url: str = indexed()      # PRIMARY KEY — unique, indexed
    name: str = ""            # derived: last path segment of URL (e.g. "payments")
    type: str = ""            # "backend" | "frontend" | "infrastructure" | etc.
    state: str | None = None  # tfstate path/URI, infra repos only
```

**Uniqueness guarantee:** before creating a `RepoNode`, always `MERGE ON url`. If the URL already exists, return the existing node and add an edge from the new project — never create a duplicate.

### 14.2 New Edge: `USES_REPO`

```
(Service)-[:USES_REPO {type: "backend", confidence: 1.0, source: "declared"}]->(Repo)
```

The `type` property on the edge records whether this project owns the repo as a `backend`, `frontend`, `infrastructure`, etc. — the same values from `RepoEntry.type` in `catalog.yaml`.

### 14.3 Updated `ServiceNode`

Remove the `url: str` property (previously stored the first codebase repo URL). Replace with a `repos` relationship traversal. The `ServiceNode.url` field was only ever used as a display hint; it is no longer needed as a stored property.

```python
@node("Service")
class ServiceNode:
    id: int | None = None
    name: str = indexed()
    language: str
    team: str = ""
    tier: str = "standard"
    healthcheck: str | None = None
    files: List[ModuleNode] = relationship("HAS_FILE", direction="OUTGOING")
    # url removed — now traversed via USES_REPO edges
```

### 14.4 Updated Ingestion (`app/catalog/loader.py`)

For each entry in `catalog.all_repos`:
1. `MERGE (r:Repo {url: $url}) ON CREATE SET r.name = $name, r.type = $type, r.state = $state`
2. `MERGE (s)-[e:USES_REPO]->(r) SET e.type = $type, e.source = 'declared', e.confidence = 1.0, e.timestamp = $ts`

The `MERGE` on `url` ensures idempotency: re-ingesting the same repo URL does not create duplicates.

### 14.5 Cross-Project Queries Enabled

Once `RepoNode` exists, these queries become trivial:

**Which projects use this repo?**
```cypher
MATCH (s:Service)-[:USES_REPO]->(r:Repo {url: $url})
RETURN s.name, s.team
```

**Blast radius of a repo change:**
```cypher
MATCH (r:Repo {url: $url})<-[:USES_REPO]-(s:Service)
RETURN s.name, s.tier, s.team
```

**Shared repos across projects:**
```cypher
MATCH (s1:Service)-[:USES_REPO]->(r:Repo)<-[:USES_REPO]-(s2:Service)
WHERE s1.name <> s2.name
RETURN r.url, collect(s1.name) AS projects
```

### 14.6 UI Changes

- **Overview tab → Repositories card**: show each `RepoNode` with its URL, type badge, and a "used by N projects" count (fetched from graph)
- **Graph views — new `repos` preset**: shows `(Service)-[:USES_REPO]->(Repo)` for the current project, plus any other `Service` nodes that share a `RepoNode`
- **Repo node clickable in graph**: clicking a `RepoNode` in any graph view shows its shared-project list in the NodeInspector

### 14.7 File Changes

#### Backend
```
app/models/repo_node.py              # new — RepoNode ORM model
app/models/__init__.py               # register RepoNode in schema
app/catalog/loader.py                # MERGE RepoNode + USES_REPO edge per repo entry
app/repository/projects.py          # update _get_repos to traverse USES_REPO edges
app/repository/graph_views.py       # add "repos" view query
```

#### Frontend
```
frontend/src/api/types.ts            # add RepoNode type with used_by_count
frontend/src/components/OverviewTab.tsx  # repos card shows shared-project count
frontend/src/components/GraphTab.tsx     # add "Repos" to view preset buttons
```

### 14.8 Migration

Existing `ServiceNode` records have a `url` property from prior ingestion. Running `unifier ingest` again:
1. Creates `RepoNode` nodes from the `catalog.yaml` repos list
2. Creates `USES_REPO` edges
3. The old `url` property stays on existing nodes (harmless) until the schema is cleaned up

No manual migration step needed — re-ingest is sufficient.

### 14.9 Testing

#### Backend (pytest)
- `tests/models/test_repo_node.py` — model validates correctly; indexed on url
- `tests/catalog/test_loader.py` — ingest creates `RepoNode`; second ingest same URL does not duplicate; two projects sharing a URL produce one `RepoNode` with two `USES_REPO` edges
- `tests/repository/test_projects.py` — `_get_repos` returns repo list from `USES_REPO` traversal

#### Frontend (Vitest)
- Overview repos card renders `used_by_count`
- Graph "Repos" view fetches correct endpoint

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

## Phase 15 — Edge Direction Audit: Remove Dead `DEFINED_IN`, Fix Stats Query

### Background

During live testing of Phase 13 Cypher queries (see previous session), every code view returned empty results despite the graph containing Class and Function nodes. Root-cause analysis revealed two related problems:

1. **Dead edge type**: `DEFINED_IN` exists in `app/models/edges/defined_in.py` and `EdgeType.DEFINED_IN = "defined_in"` in `app/models/edges/base.py`, but **no ingester ever writes this edge**. The code ingester (`app/ingestion/code/indexer.py`) writes only outward edges from Module:

   ```python
   # app/models/module_node.py  ← confirms direction
   classes: List[ClassNode] = relationship("DEFINES_CLASS", direction="OUTGOING")
   functions: List[FunctionNode] = relationship("DEFINES_FUNCTION", direction="OUTGOING")
   ```

2. **Wrong query in `projects.py`**: `_get_stats()` uses `<-[:DEFINED_IN]-(f:Function)` which matches an edge that is never in the graph, so `function_count` and `module_count` always return 0.

The Phase 13 spec was written before the ingester code was read and repeats the same mistake in the `classes` and `functions` view Cypher examples.

### Actual Graph Path from Service to Code Nodes

```
Service -[HAS_FILE]→ Module -[DEFINES_CLASS]→    Class    -[HAS_FUNCTION]→ Function  (methods)
Service -[HAS_FILE]→ Module -[DEFINES_FUNCTION]→ Function                             (standalone)
```

- depth 1: Module
- depth 2: Class, standalone Function
- depth 3: Function methods (via Class → HAS_FUNCTION)

This means the standard `get_dependencies()` traversal already returns Class and Function nodes at depth 3 without any special query — the graph structure is already correct.

---

### Objective

Remove the `DEFINED_IN` dead code, fix the stats query, and correct the Phase 13 spec so it matches the actual graph schema.

---

### 15.1 Remove Dead `DEFINED_IN` Edge

#### Files to change

**`app/models/edges/base.py`** — delete the `DEFINED_IN` enum member:
```python
# remove this line:
DEFINED_IN = "defined_in"
```

**`app/models/edges/defined_in.py`** — delete the file entirely.

**`app/models/edges/__init__.py`** — remove any `DefinedIn` import and re-export.

#### Acceptance criteria
- `grep -r "DEFINED_IN\|defined_in\|DefinedIn" app/` returns nothing (except comments or this spec).
- All existing tests still pass.

---

### 15.2 Fix `_get_stats()` in `app/repository/projects.py`

**Before (broken):**
```cypher
MATCH (s:Service {name: $name})-[:HAS_FILE]->(m:Module)<-[:DEFINED_IN]-(f:Function)
RETURN count(DISTINCT f), count(DISTINCT m)
```

**After (correct):**
```cypher
MATCH (s:Service {name: $name})-[:HAS_FILE]->(m:Module)-[:DEFINES_FUNCTION]->(f:Function)
RETURN count(DISTINCT f), count(DISTINCT m)
```

This counts only standalone (module-level) functions. A separate optional query can count class methods if needed in future, but keep it simple for now — omit method count from MVP stats.

#### Acceptance criteria
- After re-ingesting the unifier repo, `stats.function_count` and `stats.module_count` are non-zero.
- `GET /api/v1/projects/unifier` returns `stats.module_count > 0`.

---

### 15.3 Fix Phase 13 Spec Cypher Examples

The Phase 13 spec contains two wrong Cypher queries that must be corrected here for implementation reference. The spec text itself is updated inline.

**classes view — before:**
```cypher
MATCH (s:Service {name: $name})-[:HAS_FILE]->(m:Module)<-[:DEFINED_IN]-(c:Class)
OPTIONAL MATCH (c)-[e:CONTAINS]->(f:Function)
RETURN c, m, e, f
```

**classes view — after:**
```cypher
MATCH (s:Service {name: $name})-[:HAS_FILE]->(m:Module)-[:DEFINES_CLASS]->(c:Class)
OPTIONAL MATCH (c)-[e:HAS_FUNCTION]->(f:Function)
RETURN c, m, e, f
```

**functions view — before:**
```cypher
MATCH (s:Service {name: $name})-[:HAS_FILE]->(m:Module)<-[:DEFINED_IN]-(f:Function)
OPTIONAL MATCH (f)-[e:CALLS]->(g:Function)
RETURN f, m, e, g
LIMIT 200
```

**functions view — after:**
```cypher
MATCH (s:Service {name: $name})-[:HAS_FILE]->(m:Module)-[:DEFINES_FUNCTION]->(f:Function)
OPTIONAL MATCH (f)-[e:CALLS]->(g:Function)
RETURN f, m, e, g
LIMIT 200
```

Note: `CONTAINS` does not exist in the schema — the edge from Class to its methods is `HAS_FUNCTION`.

---

### 15.4 File Changes

```
app/models/edges/base.py           remove DEFINED_IN from EdgeType enum
app/models/edges/defined_in.py     delete file
app/models/edges/__init__.py       remove DefinedIn import/export
app/repository/projects.py        fix _get_stats() Cypher (line ~122)
SPEC.md (Phase 13 section)         correct classes + functions Cypher examples
```

---

### 15.5 Testing

**`tests/repository/test_projects.py`** — add two tests to `TestGetStats`:
- `test_function_count_uses_defines_function`: assert `DEFINES_FUNCTION` appears in the Cypher string passed to `graph.query` (not `DEFINED_IN`)
- `test_module_count_non_zero_when_modules_present`: mock query to return `(5, 3)`, assert `stats.function_count == 5` and `stats.module_count == 3`

No frontend changes required — the stats surface in `OverviewTab` already reads `stats.function_count` and `stats.module_count` from the API response.

---

---

## Success Criteria

The MVP is done when you can:

1. Point it at one Python repo with a `catalog.yaml`
2. Run `unifier ingest`
3. Ask via MCP: `get_blast_radius("Table", "orders")` and get back the functions that query it, the service that owns those functions, the libraries it depends on, and the other services that call it at runtime — with evidence and confidence on every edge
4. Ask via MCP: `get_dependencies("Library", "requests")` and get back which functions import it, whether it has known CVEs, and what severity
5. Every edge in the response has: source, confidence, evidence, timestamp
