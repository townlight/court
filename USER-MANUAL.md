<a id="civiccourt-user-manual"></a>

# Townlight Courts User Manual

## Non-Technical Staff

Townlight Courts helps municipal court clerks prepare cited procedural answers, draft court forms for review, search public sample court records while hiding restricted records, assemble hearing preparation checklists, and optionally retrieve saved workpaper records when IT enables persistence and retrieval auth.

Published version `0.1.2` is a foundation label under suite-wide release-recovery review. Do not promote it as production court software until the recovery gates and a future v1.0.0 definition of done are complete.

Court clerks remain responsible for every form, citation, procedure answer, and hearing checklist. Townlight Courts does not decide cases, issue warrants, file documents, provide legal advice, expose sealed or juvenile records, or replace the court case-management system.

## IT / Technical

Install with:

```bash
python -m pip install "git+https://github.com/townlight/core.git@f55f4f5db382265e22aeda0d3dc0672a2af0e509"
python -m pip install -e ".[dev]"
python -m uvicorn civiccourt.main:app --host 127.0.0.1 --port 8143
```

Runtime dependency on unreleased `main`: Townlight Core `townlight-core==1.3.0.dev7` (not on PyPI; install it from the pinned git commit first). The released `v0.1.2` wheel was built against `civiccore==0.4.0`.

Primary endpoints:

- `GET /health` - service and Townlight Core version.
- `GET /civiccourt` - public sample UI.
- `POST /api/v1/civiccourt/procedure-answer` - cited procedure answer draft.
- `POST /api/v1/civiccourt/form-draft` - clerk-reviewed form draft.
- `GET /api/v1/civiccourt/form-draft/{form_id}` - persisted form draft retrieval when `CIVICCOURT_WORKPAPER_DB_URL` and `CIVICCOURT_AUTH_TOKEN_ROLES` are set.
- `POST /api/v1/civiccourt/search` - restricted-record-aware sample search.
- `POST /api/v1/civiccourt/hearing-prep` - hearing preparation checklist.
- `GET /api/v1/civiccourt/hearing-prep/{prep_id}` - persisted hearing prep retrieval when `CIVICCOURT_WORKPAPER_DB_URL` and `CIVICCOURT_AUTH_TOKEN_ROLES` are set.

Persisted retrieval requires a bearer token configured through `CIVICCOURT_AUTH_TOKEN_ROLES`. Without the database variable, retrieval endpoints return actionable persistence guidance. Without the auth variable, retrieval endpoints return actionable auth guidance. On unreleased `main`, when `CIVICCOURT_WORKPAPER_DB_URL` is configured, the two persisted POST routes also require the staff key (`X-CivicCourt-Staff-Key` matching `CIVICCOURT_STAFF_API_KEY`) with `X-CivicCourt-Role: staff`; without the database variable they remain stateless and public. Released `0.1.2` does not protect these persisted writes with a staff key.

Input validation on POST routes rejects NUL characters and invalid UTF-8 with `422`, limits `case_id` to 160 characters and `form_type` to 255 characters (also when no database is configured), and rejects malformed JSON (lone surrogates, `NaN`, `Infinity`) with `422`; raw invalid UTF-8 JSON bodies return `400`. Persisted retrieval IDs must be valid UUIDs; other IDs (including IDs containing NUL characters) return `404` without querying the database.

## Agent-Ready Access (Unreleased `main`)

### Non-Technical Overview

Unreleased `main` adds a published discovery surface for automated assistants and search crawlers: `/robots.txt`, `/llms.txt`, and `/api/v1/public/openapi.json`. Public agent access is on by default and can be turned off by an operator; AI training crawlers and delegated operator agents are off by default. Operator controls are currently API-only on unreleased `main`; a dedicated Agent Access panel is pending.

### Technical

- Policy environment variables: `CIVICCOURT_PUBLIC_AGENTS_ENABLED` (default `true`), `CIVICCOURT_AI_TRAINING_ALLOWED` (default `false`), `CIVICCOURT_DELEGATED_AGENTS_ENABLED` (default `false`), `CIVICCOURT_AGENT_RATE_LIMIT_PER_MINUTE` (default `60`), and `CIVICCOURT_AGENT_ACCESS_PATH`.
- Operator controls: `/api/v1/agent/policy`, `/api/v1/agent/tokens`, `/api/v1/agent/audit` require the `X-CivicCourt-Staff-Key` staff key (`CIVICCOURT_STAFF_API_KEY`) with `X-CivicCourt-Role: staff`.
- Delegated agents: when enabled, scoped `tl_agent_...` Bearer tokens call `POST /api/v1/agent/mcp` (JSON-RPC 2.0) with the `court_health` tool.
- Human-only gates: agent Bearer tokens are blocked on the persisted workpaper routes, operator controls, and API docs.
- Full reference: [docs/AGENT-API.md](docs/AGENT-API.md) and [docs/llms.txt](docs/llms.txt).

### Architecture

```mermaid
flowchart LR
  Client["Human visitor or agent client"] --> Robots["/robots.txt (exempt from public policy gate)"]
  Client --> PolicyGate["Public policy + rate-limit gate (public routes only)"]
  PolicyGate --> Discovery["Discovery: /llms.txt, /api/v1/public/openapi.json"]
  PolicyGate --> Public["Public routes: /, /civiccourt, procedure-answer, search"]
  Client --> AgentAPI["Operator controls: /api/v1/agent/policy, tokens, audit"]
  Client --> MCP["MCP: /api/v1/agent/mcp (agent Bearer token)"]
  Client --> Workpapers["Persisted workpaper routes: form-draft, hearing-prep (POST staff key when DB configured; GET bearer role)"]
  Discovery --> Policy["AgentAccessStore sidecar policy + rate limit"]
  Public --> Policy
  AgentAPI --> StaffKey["Staff key: CIVICCOURT_STAFF_API_KEY"]
  MCP --> Policy
  Public --> Court["Townlight Courts API"]
  Workpapers --> Court
  Workpapers --> DB["Optional workpaper DB"]
  Court --> Core["Townlight Core 1.3.0.dev7"]
```

## Architecture

![Townlight Courts architecture](docs/architecture-civiccourt.svg)

```mermaid
flowchart LR
  Clerk["Court clerk"] --> API["Townlight Courts FastAPI runtime"]
  API --> Core["Townlight Core 1.3.0.dev7"]
  API --> Workpapers["Optional persisted form and hearing-prep workpapers"]
  API --> AgentReady["Agent-Ready discovery, policy, MCP, and audit"]
  API -. excluded .-> CMS["Court CMS, e-filing, warrants, judicial decisions"]
```

Townlight Courts is a module on top of Townlight Core. v0.1.2 is deterministic and local: no court CMS connector, live LLM call, warrant issuance, e-filing, judicial decision, or legal advice is shipped.
