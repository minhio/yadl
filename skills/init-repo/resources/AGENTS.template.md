# Repository Constitution

> Keep this root file strictly `<80` lines. Never add formatting/style prose that linters enforce; move subsystem-only rules to `src/<subsystem>/AGENTS.md`.

## Stack & Architecture
- **Runtime & Frameworks:** {{STACK_SUMMARY}}
- **Task / Spec Source:** {{TASK_SOURCE}} (active work in `specs/`; shipped receipts archived in `specs/archive/`)
{{DIRECTORY_MAP}}

## Repo Memory Map (Progressive Disclosure)
- **Topic lookup when present:** `.agents/knowledge/INDEX.md` for relevant terms and paths. Verify against live sources.
- **System Topology & Boundaries:** `docs/architecture.md`
- **Settled Architectural Decisions (ADRs):** `docs/decisions/README.md` (read index first; open `docs/decisions/NNN-*.md` on demand)
- **Non-Obvious Runtime / 3P Landmines:** `docs/gotchas.md`
- **Source-of-Truth Rule:** Shipped specs in `specs/archive/` are historical receipts—always trust live code/types and `docs/decisions/` over old specs.

## Canonical Commands
- **Typecheck:** `{{CMD_TYPECHECK}}`
- **Lint / Format Check:** `{{CMD_LINT}}`
- **Scoped Test:** `{{CMD_TEST_SCOPED}}`
- **Full Verification Gate:** `{{CMD_VERIFY}}`
- **Dev Server & Local URL (if UI):** `{{CMD_DEV}}` -> `{{LOCAL_DEV_URL}}`
- **UI / E2E Smoke Check (if UI):** `{{CMD_UI_SMOKE}}`

## Domain Glossary
{{DOMAIN_GLOSSARY}}

## Hard Invariants (Never Violate)
1. **Contracts & Grounded SDKs:** Validate external inputs at boundaries via shared schemas; verify 3P SDK signatures against installed types/official docs before coding.
2. **No Type, Lint, or Test Tampering:** Never use untyped escapes (`any`, `@ts-ignore`, `nolint`) or weaken/delete pre-existing test assertions without explicit spec authorization.
3. **Boundary-Only Mocks:** Test behavior at public module seams; mock **only** external boundaries (network, clock, randomness).
4. **Auth, Tenancy & Operability:** Enforce caller auth + tenant scoping on every query; put explicit timeouts and PII-safe structured error handling on all external calls.
5. **UI Consistency & Branch Hygiene:** Reuse existing UI primitives/tokens before inventing styles; never commit secrets or push directly to `{{DEFAULT_BRANCH}}`.

## Definition of Done
1. `{{CMD_VERIFY}}` exits `0`.
2. UI changes pass live browser QA (desktop + `375px` mobile, keyboard focus, applicable success/empty/loading/error/unauthorized states, `0` console/page errors).
3. Non-trivial changes (`spec` → `ship`) map AC IDs to evidence, pass independent two-axis review in a fresh read-only session, update affected guidance and include a Production Rollout Checklist.
