# Changelog

## [Unreleased]

License note: versions already released keep the license they shipped with (AGPL-3.0-only); new versions are Apache-2.0 for code and CC BY 4.0 for documents.

### Added

- ForkCommons Agent-Ready Standard v1.0 surface on unreleased `main`: discovery endpoints (`/robots.txt`, `/llms.txt`, `/api/v1/public/openapi.json`), operator policy and rate-limit controls (`/api/v1/agent/policy`, `/api/v1/agent/tokens`, `/api/v1/agent/audit`), scoped delegated `tl_agent_...` Bearer tokens and the `POST /api/v1/agent/mcp` JSON-RPC endpoint with the `court_health` tool, and an `install-manifest.json` (released `0.1.2` Level 0, unreleased `main` Level 3).
- Staff-key protection (`CIVICCOURT_STAFF_API_KEY`, `X-CivicCourt-Staff-Key`, `X-CivicCourt-Role: staff`) for the persisted form-draft and hearing-prep POST routes when `CIVICCOURT_WORKPAPER_DB_URL` is configured; without the database variable the routes remain stateless and public.
- Agent API guide (`docs/AGENT-API.md`) and generated `docs/llms.txt`.
- Suite-wide release-recovery status, audit-full packet, browser QA evidence, and regression checks that keep the published v0.1.2 label provisional.

### Changed

- Bumped the Townlight Core pin to `townlight-core==1.3.0.dev6` and raised the FastAPI lower bound to `fastapi>=0.135.0,<1.0.0`.
- Hardened Agent-Ready middleware to strip odd `root_path` values literally and enforce the public OFF switch and rate limit on every public agent route, including newline-suffixed `root_path` values.
- Treated an empty `CIVICCOURT_WORKPAPER_DB_URL` as unset, returned actionable `503` responses for unreachable persistence (including malformed database URLs such as an invalid port), and rejected invalid UTF-8 text with `400` or `422` on POST routes.
- Rejected NUL characters in POST text fields with `422`, rejected malformed JSON (lone surrogates, `NaN`, `Infinity`, `-Infinity`) with `422`, and limited `case_id` to 160 characters and `form_type` to 255 characters (also when no database is configured), with standard "String should have at most ... characters" validation messages.
- Removed the app-wide `UnicodeDecodeError` exception handler so server-side decoding faults are no longer reported as client `422` validation errors; validation errors now encode raw bytes safely.
- Returned `404` for persisted workpaper retrieval IDs that are not valid UUIDs (including IDs containing NUL characters) instead of passing them to the database, and returned `422` without echoing the `input` value for deeply nested JSON validation errors (`400` for JSON nested beyond the parser limit).
- Documented the source install with the pinned Townlight Core git commit first, and clarified that staff-key protection for persisted POST routes is on unreleased `main` only (released `0.1.2` does not protect those writes).
- Updated README, user manual, architecture, landing page, public UI, and CI for the Agent-Ready surface, pinned GitHub Actions, and the current Windows 1.13.0.3 suite boundary.
- Replaced the unresolved `civiccore==0.4.0` package dependency with the published CivicCore v0.4.0 release wheel so fresh installs do not rely on a hidden CI preinstall step.
- Updated release verification to prefer `python3` before `python` and removed the WindowsApps fallback from the WSL/Ubuntu release path.

## [0.1.2] - 2026-04-29

### Added

- Bearer-token auth and role checks for persisted court form and hearing prep retrieval via `CIVICCOURT_AUTH_TOKEN_ROLES` and `civiccore.auth`.

### Changed

- Moved CivicCourt to `civiccore==0.4.0` so persisted retrieval protection consumes the published shared auth helper instead of a module-local bridge.
- Updated CI, release verification, docs, runtime tests, and public UI copy for the v0.1.2 dependency and auth boundary.

## [0.1.1] - 2026-04-28

### Added

- Optional SQLAlchemy-backed court form and hearing-prep workpaper records via `CIVICCOURT_WORKPAPER_DB_URL`.
- Court form and hearing-prep retrieval endpoints for persisted records.

### Changed

- Dependency-alignment release: moved CivicCourt to `civiccore==0.3.0` while preserving the existing v0.1.0 runtime foundation behavior.
- Updated CI, verification gates, package metadata, docs, runtime tests, landing page, and public UI labels for the v0.1.1 release.

## [0.1.0] - 2026-04-27

### Added

- CivicCourt runtime foundation with FastAPI health, root, public UI, and deterministic API endpoints.
- Procedure Q&A, court form drafts, restricted-record-aware search, and hearing preparation checklist helpers.
- Professional docs, browser QA artifacts, GitHub community templates, placeholder-import gate, release gate, and package build.
