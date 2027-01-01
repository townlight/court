<a id="civiccourt-architecture"></a>

# Townlight Courts Architecture

Unreleased `main` (Townlight Courts 0.1.2) is a deterministic FastAPI module over Townlight Core (`townlight-core==1.3.0.dev7`); the released `v0.1.2` wheel was built against `civiccore==0.4.0`. It provides municipal court clerk support while explicitly avoiding case-management-system replacement and high-risk decision surfaces.

![Townlight Courts architecture](architecture-civiccourt.svg)

```mermaid
flowchart LR
  Clerk["Court clerk"] --> API["Townlight Courts FastAPI runtime"]
  API --> Core["Townlight Core 1.3.0.dev7"]
  API --> Workpapers["Optional persisted form and hearing-prep workpapers"]
  API --> AgentReady["Agent-Ready discovery, policy, MCP, and audit"]
  API -. excluded .-> CMS["Court CMS, e-filing, warrants, judicial decisions"]
```

## Shipped

- Court procedure answer drafts with citations.
- Court form draft scaffolds for clerk review.
- Restricted-record-aware sample search.
- Hearing preparation checklists.
- Optional SQLAlchemy-backed form and hearing-prep workpaper persistence (`CIVICCOURT_WORKPAPER_DB_URL`), bearer-role retrieval auth (`CIVICCOURT_AUTH_TOKEN_ROLES`), and staff-key protection for persisted POST routes when the database is configured (`CIVICCOURT_STAFF_API_KEY`, unreleased `main` only; released `0.1.2` does not protect these writes).
- Public sample UI and release gates.

## Agent-Ready Standard v1.0 (Unreleased `main`)

Unreleased `main` mounts the ForkCommons Agent-Ready Standard v1.0 surface at Level 3 (released `0.1.2` packages are Level 0):

```mermaid
flowchart LR
  Client["Incoming HTTP request"] --> Robots["/robots.txt (exempt from public policy gate)"]
  Client --> PolicyGate["Public policy + rate-limit gate (public routes only)"]
  PolicyGate --> Discovery["Discovery: /llms.txt, /api/v1/public/openapi.json"]
  PolicyGate --> Public["Public routes: /, /civiccourt, procedure-answer, search"]
  Client --> AgentAPI["Operator controls: /api/v1/agent/policy, tokens, audit"]
  Client --> MCP["MCP: /api/v1/agent/mcp (agent Bearer token)"]
  Client --> Workpapers["Persisted workpaper routes: form-draft, hearing-prep (POST staff key when DB configured; GET bearer role)"]
  AgentAPI --> StaffKey["Staff key: CIVICCOURT_STAFF_API_KEY, X-CivicCourt-Role: staff"]
  AgentAPI --> Store["AgentAccessStore sidecar (civiccourt.json)"]
  MCP --> Store
  Public --> Court["Townlight Courts API"]
  Workpapers --> Court
  Workpapers --> DB["Optional workpaper DB"]
  Court --> Core["Townlight Core 1.3.0.dev7"]
```

- Discovery: `/robots.txt`, `/llms.txt`, `/api/v1/public/openapi.json`.
- Policy: `CIVICCOURT_PUBLIC_AGENTS_ENABLED`, `CIVICCOURT_AI_TRAINING_ALLOWED`, `CIVICCOURT_DELEGATED_AGENTS_ENABLED`, `CIVICCOURT_AGENT_RATE_LIMIT_PER_MINUTE`, `CIVICCOURT_AGENT_ACCESS_PATH`.
- Operator controls: API-only on unreleased `main`, staff-key authenticated.
- Delegated agents: scoped `tl_agent_...` Bearer tokens with the `court_health` MCP tool.
- Human-only gates: persisted workpaper routes, operator controls, and API docs are blocked for agent Bearer tokens.

## Not Shipped

- Court case management.
- E-filing or document filing.
- Warrant issuance.
- Judicial decisions.
- Legal advice.
- Sealed or juvenile record exposure.
- Live court CMS connectors.
- Live LLM calls.
