## Why

`bound-pdf-file-indexing` adds nullable `files` columns and optional worker bounds, but the production contract still omits those knobs and does not say that this release must migrate before the API and worker roll. A VPS that recreates containers first will 500 on the new columns. The existing CD path (`migrate.sh` then `up.sh`) is the deploy; it is not wired for this release in the operator docs or `.env.production.example` (`docs/deployment/runbook.md`, `docs/documentation/system.md`).

## What Changes

- The production env example MUST list `PDF_MAX_PAGES`, `PDF_PARSE_TIMEOUT_SECONDS`, `FILE_INDEX_MAX_CHARS`, and `EMBEDDING_BATCH_TIMEOUT_SECONDS` at the same defaults as `Settings`. Omitting them on an existing VPS `.env` MUST keep those defaults. They MUST NOT be hardcoded in `docker-compose.prod.yml` `environment:`.
- The runbook MUST tell operators to run `scripts/deploy/migrate.sh` (`alembic upgrade head`, including `c4d5e6f7a8b9`) before recreating `api` and `worker` together. Hard `GET /health` stays Postgres and Redis. Qdrant and the embedding provider stay soft.
- The runbook MUST say files that never reached `files_chunks` before this release are not backfilled; re-upload is the recovery. Chat (`/ai/chat*`) and the agent (`/ai/agent*`) stay separate and keep searching `files_chunks`.
- Assumption: this change does not SSH, tag, or dispatch GitHub CD. It makes that existing path safe to run.

## Capabilities

### New Capabilities

<!-- None. -->

### Modified Capabilities

- `production-platform`: The bounded file-indexing release ships on the current migrate-then-roll path, with the four optional bounds documented for production env and no compose overrides.

## Impact

- Docs: `docs/deployment/runbook.md` release note. `.env.production.example` gains the four keys. `docker-compose.prod.yml` stays env_file-only for them (`DEBUG=false` override unchanged).
- Code: no new routes, no embedding-dimension change, no second retrieval path. Migration `c4d5e6f7a8b9` is already in the tree; `migrate.sh` already runs `alembic upgrade head`.
- Tenancy: unchanged. Status columns are workspace-scoped file metadata. Soft AI/Qdrant failure must not fail `/health` or block boot.
- Non-goals: live VPS SSH, a new workflow, OCR, collapsing `/ai/chat*` into `/ai/agent*`, backfill of stuck rows, note `indexing_status`.
