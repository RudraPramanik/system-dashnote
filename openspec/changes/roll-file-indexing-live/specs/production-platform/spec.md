## ADDED Requirements

### Requirement: Bounded file indexing is live via dispatch CD
The bounded file-indexing release MUST reach the production VPS only by committing it on the `production` branch, pushing that branch, and running the existing `deploy` workflow with `workflow_dispatch`. A push to `production` alone MUST NOT deploy. The workflow MUST build a GHCR image from that commit, set `IMAGE` on the VPS, run `scripts/deploy/migrate.sh` so Alembic includes revision `c4d5e6f7a8b9` before `api` and `worker` serve that image, then pass `scripts/deploy/health-check.sh` and `scripts/smoke_prod.py`. The commit MUST NOT contain `.env`, `.env.production`, or other secret files. The VPS `.env` MAY omit `PDF_MAX_PAGES`, `PDF_PARSE_TIMEOUT_SECONDS`, `FILE_INDEX_MAX_CHARS`, and `EMBEDDING_BATCH_TIMEOUT_SECONDS`; omission MUST NOT fail boot or `GET /health`. `GET /health` MUST stay limited to Postgres and Redis. Chat and agent routes MUST remain. This release MUST NOT add a `v*` tag and MUST NOT add a branch-push deploy trigger.

#### Scenario: Secrets stay off the production commit
- **GIVEN** the local indexing release is ready to commit
- **WHEN** the `production` commit is created
- **THEN** it MUST include migration `c4d5e6f7a8b9` and the bounded worker
- **AND** it MUST NOT include `.env` or `.env.production`

#### Scenario: Branch push does not roll the VPS
- **GIVEN** the indexing commit is pushed to `origin/production`
- **WHEN** nobody runs `workflow_dispatch` and nobody pushes a `v*` tag
- **THEN** the VPS MUST keep its previous image

#### Scenario: Dispatch migrates before the new processes serve
- **GIVEN** production Postgres does not yet have `indexing_status`
- **WHEN** `workflow_dispatch` runs for this commit
- **THEN** `migrate.sh` MUST apply Alembic through `c4d5e6f7a8b9` before the new `api` and `worker` serve traffic
- **AND** a successful run MUST leave `GET /health` succeeding
- **AND** smoke MUST pass

#### Scenario: Omitted bound keys do not fail the roll
- **GIVEN** the VPS `.env` omits the four file-indexing bound keys
- **WHEN** the dispatched image starts
- **THEN** the processes MUST boot with the documented defaults
- **AND** `GET /health` MUST NOT fail because those keys are absent
