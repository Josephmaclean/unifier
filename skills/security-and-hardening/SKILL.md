---
name: security-and-hardening
description: Hardens code against vulnerabilities. Use when handling user input, authentication, data storage, or external integrations. Use when building any feature that accepts untrusted data, manages user sessions, or interacts with third-party services.
---

# Security and Hardening (Python)

## Overview

Security-first development practices for web applications. Treat every external input as hostile, every secret as sacred, and every authorization check as mandatory. Security isn't a phase — it's a constraint on every line of code that touches user data, authentication, or external systems.

## When to Use

- Building anything that accepts user input
- Implementing authentication or authorization
- Storing or transmitting sensitive data
- Integrating with external APIs or services
- Adding file uploads, webhooks, or callbacks
- Handling payment or PII data

## Process: Threat Model First

Controls bolted on without a threat model are guesses. Before hardening, spend five minutes thinking like an attacker:

1. **Map the trust boundaries.** Where does untrusted data cross into your system? HTTP requests, form fields, file uploads, webhooks, third-party APIs, message queues, and **LLM output**. Every boundary is attack surface.
2. **Name the assets.** What's worth stealing or breaking? Credentials, PII, payment data, admin actions, money movement.
3. **Run STRIDE over each boundary** — a quick lens, not a ceremony:

| Threat | Ask | Typical mitigation |
|---|---|---|
| **S**poofing | Can someone impersonate a user/service? | Authentication, signature verification |
| **T**ampering | Can data be altered in transit or at rest? | Integrity checks, parameterized queries, HTTPS |
| **R**epudiation | Can an action be denied later? | Audit logging of security events |
| **I**nformation disclosure | Can data leak? | Encryption, field allowlists, generic errors |
| **D**enial of service | Can it be overwhelmed? | Rate limiting, input size caps, timeouts |
| **E**levation of privilege | Can a user gain rights they shouldn't? | Authorization checks, least privilege |

4. **Write abuse cases next to use cases.** For each feature, ask "how would I misuse this?" — then make that your first test.

If you can't name the trust boundaries for a feature, you're not ready to secure it. This is OWASP **A04: Insecure Design** — most breaches begin in design, not code.

## The Three-Tier Boundary System

### Always Do (No Exceptions)

- **Validate all external input** at the system boundary (API routes, form handlers)
- **Parameterize all database queries** — never concatenate or f-string user input into SQL
- **Encode output** to prevent XSS (use template auto-escaping, don't bypass it)
- **Use HTTPS** for all external communication
- **Hash passwords** with bcrypt/scrypt/argon2 (never store plaintext)
- **Set security headers** (CSP, HSTS, X-Frame-Options, X-Content-Type-Options)
- **Use httpOnly, secure, sameSite cookies** for sessions
- **Run `pip-audit`** (or equivalent) before every release

### Ask First (Requires Human Approval)

- Adding new authentication flows or changing auth logic
- Storing new categories of sensitive data (PII, payment info)
- Adding new external service integrations
- Changing CORS configuration
- Adding file upload handlers
- Modifying rate limiting or throttling
- Granting elevated permissions or roles

### Never Do

- **Never commit secrets** to version control (API keys, passwords, tokens)
- **Never log sensitive data** (passwords, tokens, full credit card numbers)
- **Never trust client-side validation** as a security boundary
- **Never disable security headers** for convenience
- **Never use `eval()`, `exec()`, `pickle.loads()`, or `yaml.load()`** (without `SafeLoader`) with user-provided data
- **Never build shell commands from user input** — use `subprocess.run([...])` with a list, never `shell=True` with untrusted strings
- **Never store sessions in client-accessible storage** (localStorage for auth tokens)
- **Never expose stack traces** or internal error details to users (`DEBUG = False` in production)

## OWASP Top 10 Prevention Patterns

These are prevention patterns, not a ranking. For the 2021 ordering, see the quick-reference table in `references/security-checklist.md`.

### Injection (SQL, NoSQL, OS Command)

```python
# BAD: SQL injection via string formatting
query = f"SELECT * FROM users WHERE id = '{user_id}'"
cursor.execute(query)

# GOOD: Parameterized query (psycopg / sqlite3 / etc.)
cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))

# GOOD: ORM with parameterized input (SQLAlchemy)
user = session.scalar(select(User).where(User.id == user_id))

# BAD: OS command injection
os.system(f"convert {filename} out.png")

# GOOD: argument list, no shell
subprocess.run(["convert", filename, "out.png"], check=True)
```

### Broken Authentication

```python
# Password hashing
import bcrypt

hashed = bcrypt.hashpw(plaintext.encode(), bcrypt.gensalt(rounds=12))
is_valid = bcrypt.checkpw(plaintext.encode(), hashed)

# Session cookie configuration (Flask)
app.config.update(
    SECRET_KEY=os.environ["SESSION_SECRET"],  # From environment, not code
    SESSION_COOKIE_HTTPONLY=True,   # Not accessible via JavaScript
    SESSION_COOKIE_SECURE=True,     # HTTPS only
    SESSION_COOKIE_SAMESITE="Lax",  # CSRF protection
    PERMANENT_SESSION_LIFETIME=timedelta(hours=24),
)
```

### Cross-Site Scripting (XSS)

```python
# BAD: rendering user input as raw HTML (Jinja2)
# {{ user_input | safe }}   <-- bypasses auto-escaping

# GOOD: rely on template auto-escaping (Jinja2/Django escape by default)
# {{ user_input }}

# If you MUST render HTML, sanitize first
import nh3  # or bleach

clean = nh3.clean(user_input)
```

### Broken Access Control

```python
# Always check authorization, not just authentication (FastAPI)
@app.patch("/api/tasks/{task_id}")
async def update_task(
    task_id: int,
    payload: TaskUpdate,
    user: User = Depends(get_current_user),  # authentication
):
    task = await task_service.find_by_id(task_id)

    # Check that the authenticated user owns this resource
    if task.owner_id != user.id:
        raise HTTPException(
            status_code=403,
            detail={"code": "FORBIDDEN", "message": "Not authorized to modify this task"},
        )

    return await task_service.update(task_id, payload)
```

### Security Misconfiguration

```python
# Security headers (Flask-Talisman; for FastAPI use secure.py or middleware)
from flask_talisman import Talisman

Talisman(
    app,
    content_security_policy={
        "default-src": "'self'",
        "script-src": "'self'",
        "style-src": ["'self'", "'unsafe-inline'"],  # Tighten if possible
        "img-src": ["'self'", "data:", "https:"],
        "connect-src": "'self'",
    },
    force_https=True,  # HSTS
)

# CORS — restrict to known origins (FastAPI)
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("ALLOWED_ORIGINS", "http://localhost:3000").split(","),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["*"],
)
```

### Sensitive Data Exposure

```python
# Never return sensitive fields in API responses — use an explicit public model
class PublicUser(BaseModel):
    id: int
    email: str
    display_name: str
    # password_hash and reset_token intentionally absent

@app.get("/api/me", response_model=PublicUser)  # response_model strips extra fields
async def me(user: User = Depends(get_current_user)):
    return user

# Use environment variables for secrets
API_KEY = os.environ.get("STRIPE_API_KEY")
if not API_KEY:
    raise RuntimeError("STRIPE_API_KEY not configured")
```

### Server-Side Request Forgery (SSRF)

Any time the server fetches a URL the user influenced — webhooks, "import from URL", image proxies, link previews — an attacker can aim it at internal services (cloud metadata, `localhost`, private IPs).

```python
# BAD: fetch whatever the user gives you
requests.get(payload["webhook_url"])

# GOOD: allowlist scheme + host, reject if ANY resolved IP is private, forbid redirects
import ipaddress
import socket
from urllib.parse import urlparse

ALLOWED_HOSTS = {"hooks.example.com"}

def assert_safe_url(raw: str) -> str:
    url = urlparse(raw)
    if url.scheme != "https":
        raise ValueError("https only")
    if url.hostname not in ALLOWED_HOSTS:
        raise ValueError("host not allowed")
    # Resolve ALL records; a single private/reserved address fails the check.
    for family, _, _, _, sockaddr in socket.getaddrinfo(url.hostname, url.port or 443):
        ip = ipaddress.ip_address(sockaddr[0])
        if not ip.is_global:
            raise ValueError("private/reserved IP")
    return raw

requests.get(assert_safe_url(payload["webhook_url"]), allow_redirects=False, timeout=10)
```

The `is_global` check covers loopback, link-local `169.254.169.254` (cloud metadata, the #1 SSRF target), private, and unique-local ranges across IPv4 and IPv6.

**Caveat — this still has a TOCTOU gap.** `requests` resolves DNS again after the check, so an attacker using a short-TTL record can rebind to an internal IP between validation and connection. For high-risk surfaces, resolve once and connect to the pinned IP (passing the original hostname via SNI/Host header), or use a hardened client such as `advocate`, which performs the private-IP filtering at connection time.

## Input Validation Patterns

### Schema Validation at Boundaries

```python
from datetime import datetime
from typing import Optional, Literal
from pydantic import BaseModel, Field, ValidationError

class CreateTask(BaseModel):
    title: str = Field(min_length=1, max_length=200, strip_whitespace=True)
    description: Optional[str] = Field(default=None, max_length=2000)
    priority: Literal["low", "medium", "high"] = "medium"
    due_date: Optional[datetime] = None

# FastAPI validates automatically and returns 422 with details:
@app.post("/api/tasks", status_code=201)
async def create_task(payload: CreateTask):
    return await task_service.create(payload)

# In plain Flask, validate explicitly:
@app.post("/api/tasks")
def create_task_flask():
    try:
        payload = CreateTask.model_validate(request.get_json())
    except ValidationError as e:
        return jsonify(error={
            "code": "VALIDATION_ERROR",
            "message": "Invalid input",
            "details": e.errors(),
        }), 422
    task = task_service.create(payload)
    return jsonify(task), 201
```

### File Upload Safety

```python
# Restrict file types and sizes
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_SIZE = 5 * 1024 * 1024  # 5MB

def validate_upload(file) -> None:
    if file.content_type not in ALLOWED_TYPES:
        raise ValidationError("File type not allowed")
    file.seek(0, os.SEEK_END)
    if file.tell() > MAX_SIZE:
        raise ValidationError("File too large (max 5MB)")
    file.seek(0)
    # Don't trust the extension or Content-Type header — check magic bytes if critical:
    # import magic; magic.from_buffer(file.read(2048), mime=True)
```

## Triaging pip-audit Results

Not all audit findings require immediate action. Use this decision tree:

```
pip-audit reports a vulnerability
├── Severity: critical or high
│   ├── Is the vulnerable code reachable in your app?
│   │   ├── YES --> Fix immediately (update, patch, or replace the dependency)
│   │   └── NO (dev-only dep, unused code path) --> Fix soon, but not a blocker
│   └── Is a fix available?
│       ├── YES --> Update to the patched version
│       └── NO --> Check for workarounds, consider replacing the dependency, or add to an ignore list with a review date
├── Severity: moderate
│   ├── Reachable in production? --> Fix in the next release cycle
│   └── Dev-only? --> Fix when convenient, track in backlog
└── Severity: low
    └── Track and fix during regular dependency updates
```

**Key questions:**
- Is the vulnerable function actually called in your code path?
- Is the dependency a runtime dependency or dev-only?
- Is the vulnerability exploitable given your deployment context (e.g., a server-side vulnerability in a client-only app)?

When you defer a fix, document the reason and set a review date.

### Supply-Chain Hygiene

`pip-audit` catches known CVEs; it won't catch a malicious or typosquatted package. Also:

- **Pin and lock dependencies** — commit a lockfile (`uv.lock`, `poetry.lock`, or pip-tools `requirements.txt` with hashes) and install in CI with `uv sync --frozen`, `poetry install --sync`, or `pip install --require-hashes -r requirements.txt` — reproducible builds, no silent version drift.
- **Review new dependencies before adding them** — maintenance, download counts, and whether they truly earn their place. Every dependency is attack surface (OWASP **A06: Vulnerable Components**, **LLM03: Supply Chain**).
- **Be wary of install-time code** — `setup.py` and build backends run arbitrary code at install time; prefer wheels over sdists for unfamiliar packages (`pip install --only-binary :all:`).
- **Watch for typosquats** — `requests` vs `request`, `python-dateutil` vs `dateutil`, `urllib3` vs `urlib3`.

## Rate Limiting

```python
# Flask: flask-limiter
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(get_remote_address, app=app, default_limits=["100 per 15 minutes"])

# Stricter limit for auth endpoints
@app.post("/api/auth/login")
@limiter.limit("10 per 15 minutes")
def login():
    ...

# FastAPI: slowapi works the same way
# from slowapi import Limiter
# @limiter.limit("10/15minutes")
```

## Secrets Management

```
.env files:
  ├── .env.example  → Committed (template with placeholder values)
  ├── .env          → NOT committed (contains real secrets)
  └── .env.local    → NOT committed (local overrides)

.gitignore must include:
  .env
  .env.local
  .env.*.local
  *.pem
  *.key
```

**Always check before committing:**
```bash
# Check for accidentally staged secrets
git diff --cached | grep -i "password\|secret\|api_key\|token"
```

**If a secret is ever committed, rotate it.** Deleting the line or rewriting history is not enough — assume it's compromised the moment it reaches a remote. Revoke and reissue the key first, then purge it from history.

## Securing AI / LLM Features

If your app calls an LLM — chatbots, summarizers, agents, RAG — it inherits a new attack surface. Map it to the [OWASP Top 10 for LLM Applications (2025)](https://genai.owasp.org/llm-top-10/):

- **Treat all model output as untrusted input (LLM05: Improper Output Handling).** Never pass LLM output straight into `eval`/`exec`, SQL, a shell, a template rendered as raw HTML, or a file path. Validate and encode it exactly as you would raw user input.
- **Assume prompts can be hijacked (LLM01: Prompt Injection).** Untrusted text in the context window — a user message, a fetched web page, a PDF — can carry instructions. The system prompt is not a security boundary; enforce permissions in code, not in the prompt.
- **Keep secrets and other users' data out of prompts (LLM02 / LLM07).** Anything in the context can be echoed back. Don't put API keys, cross-tenant data, or the full system prompt where the model can repeat it.
- **Constrain tool and agent permissions (LLM06: Excessive Agency).** Scope tools to the minimum, require confirmation for destructive or irreversible actions, and validate every tool argument.
- **Bound consumption (LLM10: Unbounded Consumption).** Cap tokens, request rate, and loop/recursion depth so a crafted input can't run up cost or hang the system.
- **Isolate retrieval data (LLM08: Vector and Embedding Weaknesses).** In RAG, treat the vector store as a trust boundary: partition embeddings per tenant so one user can't retrieve another's data, and validate documents before indexing so poisoned content can't steer answers.

```python
# BAD: trusting model output as a command or as markup
sql = llm.generate(f"Write SQL for: {user_question}")
cursor.execute(sql)                              # arbitrary query execution
return render_template_string(llm.reply(msg))    # stored XSS / SSTI, via the model

# GOOD: model output is data — parse defensively, then validate, then encode
import json
from pydantic import ValidationError as PydanticValidationError

try:
    intent = CommandSchema.model_validate(json.loads(llm.reply_json(user_message)))
except (json.JSONDecodeError, PydanticValidationError):
    raise ValidationError("unexpected model output")

run_allowlisted_action(intent.action, intent.params)
reply_text = llm.reply(user_message)  # render via auto-escaping template: {{ reply_text }}
```

## Security Review Checklist

```markdown
### Authentication
- [ ] Passwords hashed with bcrypt/scrypt/argon2 (salt rounds ≥ 12)
- [ ] Session tokens are httpOnly, secure, sameSite
- [ ] Login has rate limiting
- [ ] Password reset tokens expire

### Authorization
- [ ] Every endpoint checks user permissions
- [ ] Users can only access their own resources
- [ ] Admin actions require admin role verification

### Input
- [ ] All user input validated at the boundary
- [ ] SQL queries are parameterized
- [ ] HTML output is encoded/escaped (auto-escaping not bypassed)
- [ ] No `eval`/`exec`/`pickle.loads`/unsafe `yaml.load` on untrusted data
- [ ] Server-side URL fetches are allowlisted (no SSRF to internal services)

### Data
- [ ] No secrets in code or version control
- [ ] Sensitive fields excluded from API responses
- [ ] PII encrypted at rest (if applicable)

### Infrastructure
- [ ] Security headers configured (CSP, HSTS, etc.)
- [ ] CORS restricted to known origins
- [ ] Dependencies audited for vulnerabilities (`pip-audit`)
- [ ] Error messages don't expose internals (DEBUG off in production)

### Supply Chain
- [ ] Lockfile committed; CI installs pinned/hashed versions
- [ ] New dependencies reviewed (maintenance, downloads, install-time code)

### AI / LLM (if used)
- [ ] Model output treated as untrusted (no eval/SQL/raw HTML/shell)
- [ ] Secrets and other users' data kept out of prompts
- [ ] Tool/agent permissions scoped; destructive actions require confirmation
```

## See Also

For detailed security checklists and pre-commit verification steps, see `references/security-checklist.md`.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "This is an internal tool, security doesn't matter" | Internal tools get compromised. Attackers target the weakest link. |
| "We'll add security later" | Security retrofitting is 10x harder than building it in. Add it now. |
| "No one would try to exploit this" | Automated scanners will find it. Security by obscurity is not security. |
| "The framework handles security" | Frameworks provide tools, not guarantees. You still need to use them correctly. |
| "It's just a prototype" | Prototypes become production. Security habits from day one. |
| "Threat modeling is overkill here" | Five minutes of "how would I attack this?" prevents the design flaws no control can patch later. |
| "It's just LLM output, it's only text" | That "text" can be a SQL statement, a script tag, or a shell command. Treat it like any untrusted input. |

## Red Flags

- User input passed directly to database queries, shell commands, or HTML rendering
- `shell=True` with user-influenced strings; `eval`/`exec`/`pickle` on untrusted data
- Secrets in source code or commit history
- API endpoints without authentication or authorization checks
- Missing CORS configuration or wildcard (`*`) origins with credentials
- No rate limiting on authentication endpoints
- Stack traces or internal errors exposed to users (DEBUG on in production)
- Dependencies with known critical vulnerabilities
- Server fetches user-supplied URLs without an allowlist (SSRF)
- LLM/model output passed into a query, a template as raw HTML, a shell, or `eval`
- Secrets, PII, or the full system prompt placed inside an LLM context window

## Verification

After implementing security-relevant code:

- [ ] `pip-audit` shows no critical or high vulnerabilities
- [ ] No secrets in source code or git history
- [ ] All user input validated at system boundaries
- [ ] Authentication and authorization checked on every protected endpoint
- [ ] Security headers present in response (check with browser DevTools)
- [ ] Error responses don't expose internal details
- [ ] Rate limiting active on auth endpoints
- [ ] Server-side URL fetches validated against an allowlist (no SSRF)
- [ ] LLM/model output validated and encoded before use (if AI features present)
