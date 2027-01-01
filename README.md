> **Parked foundation — outside the released Windows suite.** This repository contains exploratory/support code, not a completed Townlight product. It is not installed or supported by Windows 1.13.0.3. Historical examples, package names and dependency pins below describe this foundation and must not be used as current suite installation instructions. Use the [released Windows suite, current modules and acceptance limits](https://townlight.org/).

<a id="civiccourt"></a>

# Townlight Courts

Townlight Courts is a parked prototype, not part of the released suite, for cited procedure answers and hearing prep by municipal court clerks. [A Fork Commons project](https://forkcommons.org/townlight.html#parked-prototypes-not-in-the-windows-release).

Townlight Courts is the Townlight municipal court clerk support module. Published version 0.1.2 is a foundation label under suite-wide release-recovery review. It helps clerks prepare cited procedure answers, draft review-required court forms, build hearing prep checklists, search sample public records while hiding restricted matters, and optionally persist local workpaper records. Do not promote it as production court software until the recovery gates and a future v1.0.0 definition of done are complete.

It is intentionally not a court case-management system, e-filing system, warrant issuance workflow, judicial decision tool, legal advice engine, live LLM runtime, or court CMS connector.

## Available in v0.1.2

- Cited procedure Q&A for clerk-reviewed court workflow support.
- Court form draft assembly with a not-filed boundary.
- Hearing preparation checklist support for clerk use before scheduling or filing.
- Restricted-record-aware sample search that keeps sealed and juvenile matters out of public results.
- Optional database-backed court form and hearing-prep workpaper records via `CIVICCOURT_WORKPAPER_DB_URL`.
- Bearer-token protection for persisted form and hearing-prep retrieval via `CIVICCOURT_AUTH_TOKEN_ROLES`.
- Unreleased `main` only (not in released `0.1.2`): staff-key protection (`CIVICCOURT_STAFF_API_KEY`, `X-CivicCourt-Staff-Key`, `X-CivicCourt-Role: staff`) for persisted form and hearing-prep POST routes when `CIVICCOURT_WORKPAPER_DB_URL` is configured; released `0.1.2` does not protect these writes with a staff key.
- ForkCommons Agent-Ready Standard v1.0 discovery and policy surface on unreleased `main` (`/robots.txt`, `/llms.txt`, `/api/v1/public/openapi.json`, `/api/v1/agent/*`); the released `0.1.2` package is Level 0 and the unreleased `main` is Level 3. See [docs/AGENT-API.md](docs/AGENT-API.md) and [docs/llms.txt](docs/llms.txt).
- FastAPI runtime with health, public landing page, deterministic endpoints, docs, tests, browser QA, and release gates.

## Not shipped yet

- Court CMS write-back, e-filing, warrants, judicial decisions, legal advice, live LLM calls, or live court CMS connector runtime.
- Staff SSO, clerk approval queues, and official filing workflows. v0.1.2 protects persisted retrieval with bearer roles; unreleased `main` adds staff-key protection for persisted POST routes when the database is configured (released `0.1.2` does not protect these writes with a staff key); later releases will expand workflow auth.

## Install

```bash
python -m pip install "git+https://github.com/townlight/core.git@f55f4f5db382265e22aeda0d3dc0672a2af0e509"
python -m pip install -e ".[dev]"
python -m uvicorn civiccourt.main:app --host 127.0.0.1 --port 8143
```

Unreleased `main` is pinned to Townlight Core `townlight-core==1.3.0.dev7`; the released `v0.1.2` wheel was built against `civiccore==0.4.0`. Townlight Core is not on PyPI, so install it from the pinned git commit first.

## API Surface

- `GET /` returns honest current-state metadata and roadmap boundary.
- `GET /health` returns runtime and Townlight Core version status.
- `GET /civiccourt` renders the public module overview.
- `POST /api/v1/civiccourt/procedure-answer` returns a cited procedure answer draft.
- `POST /api/v1/civiccourt/form-draft` returns a clerk-reviewed form draft and a `form_id` when persistence is configured.
- `GET /api/v1/civiccourt/form-draft/{form_id}` retrieves a persisted form draft when both `CIVICCOURT_WORKPAPER_DB_URL` and `CIVICCOURT_AUTH_TOKEN_ROLES` are configured.
- `POST /api/v1/civiccourt/search` returns restricted-record-aware sample search results.
- `POST /api/v1/civiccourt/hearing-prep` returns a hearing prep checklist and a `prep_id` when persistence is configured.
- `GET /api/v1/civiccourt/hearing-prep/{prep_id}` retrieves a persisted hearing prep record when both `CIVICCOURT_WORKPAPER_DB_URL` and `CIVICCOURT_AUTH_TOKEN_ROLES` are configured.
- `GET /robots.txt`, `GET /llms.txt`, `GET /api/v1/public/openapi.json` expose Agent-Ready discovery on unreleased `main`.
- `/api/v1/agent/policy`, `/api/v1/agent/tokens`, `/api/v1/agent/audit`, and `POST /api/v1/agent/mcp` expose operator-managed delegated agent access on unreleased `main` (default off; staff key required for operator controls).

## Optional Persistence And Retrieval Auth

Set `CIVICCOURT_WORKPAPER_DB_URL` to enable local SQLAlchemy-backed court form and hearing-prep workpaper records:

```bash
export CIVICCOURT_WORKPAPER_DB_URL="sqlite+pysqlite:///./civiccourt.db"
```

Set `CIVICCOURT_AUTH_TOKEN_ROLES` to a JSON object that maps bearer tokens to roles before exposing persisted retrieval:

```json
{
  "reader-token": ["workpaper_reader"],
  "clerk-admin-token": "workpaper_reader,court_clerk_admin"
}
```

Without the database variable, Townlight Courts remains deterministic and stateless. Without the auth variable, persisted retrieval endpoints return actionable `503` responses that name the missing auth configuration. With auth configured, anonymous callers receive `401` and callers without an allowed role receive `403`.

On unreleased `main`, when `CIVICCOURT_WORKPAPER_DB_URL` is configured, the two persisted POST routes (`POST /api/v1/civiccourt/form-draft` and `POST /api/v1/civiccourt/hearing-prep`) require the staff key (`X-CivicCourt-Staff-Key` matching `CIVICCOURT_STAFF_API_KEY`) with `X-CivicCourt-Role: staff`; an unconfigured staff key returns `503`, and a missing/wrong role or key returns `403`. Without the database variable, the POST routes remain stateless and public. Released `0.1.2` does not protect these persisted writes with a staff key.

## Agent-Ready Standard v1.0

Unreleased `main` implements the [ForkCommons Agent-Ready Standard v1.0](https://github.com/forkcommons/.github/blob/main/docs/AGENT-READY-STANDARD.md) at Level 3 (released `0.1.2` packages are Level 0). Discovery endpoints are `/robots.txt`, `/llms.txt`, and `/api/v1/public/openapi.json`. Operator policy is controlled by `CIVICCOURT_PUBLIC_AGENTS_ENABLED` (default on), `CIVICCOURT_AI_TRAINING_ALLOWED` (default off), `CIVICCOURT_DELEGATED_AGENTS_ENABLED` (default off), `CIVICCOURT_AGENT_RATE_LIMIT_PER_MINUTE` (default 60), and the `CIVICCOURT_AGENT_ACCESS_PATH` sidecar (default `%LOCALAPPDATA%\CivicSuite\agent-access\civiccourt.json` on Windows or `~/.local/state/townlight/agent-access/civiccourt.json` elsewhere). Operator controls are API-only on unreleased `main` and require the staff key (`CIVICCOURT_STAFF_API_KEY`, `X-CivicCourt-Staff-Key`, `X-CivicCourt-Role: staff`). Agent Bearer tokens are blocked on the persisted workpaper routes, operator controls, and API docs. See [docs/AGENT-API.md](docs/AGENT-API.md) for the full route, policy, and MCP reference.

## Documentation

- [User Manual](USER-MANUAL.md)
- [Architecture](docs/architecture.md)
- [Agent API & Discovery Guide](docs/AGENT-API.md)
- [LLM Discovery File](docs/llms.txt)
- [Landing Page](docs/index.html)
- [Release Notes](CHANGELOG.md)

## License

Code: Apache-2.0. See [LICENSE](LICENSE).
Documentation: CC BY 4.0 ([LICENSE-DOCS](LICENSE-DOCS)).
