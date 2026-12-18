## ADDED Requirements

### Requirement: File indexing release uses the existing production deploy path
Shipping the bounded file-indexing columns and worker bounds MUST use `scripts/deploy/migrate.sh` then `scripts/deploy/up.sh` on `docker-compose.prod.yml`. `migrate.sh` MUST run `alembic upgrade head` so revision `c4d5e6f7a8b9` is applied before the API and worker processes that read `indexing_status` and `indexing_error` serve traffic. The production env example MUST document `PDF_MAX_PAGES` (30), `PDF_PARSE_TIMEOUT_SECONDS` (45), `FILE_INDEX_MAX_CHARS` (80000), and `EMBEDDING_BATCH_TIMEOUT_SECONDS` (20). Those keys MUST NOT be set in `docker-compose.prod.yml` `environment:` blocks. When a production `.env` omits them, the process MUST keep the same defaults and MUST still boot. `GET /health` MUST stay limited to Postgres and Redis. The runbook MUST say files that never reached the files vector collection before this release are not backfilled and MUST be re-uploaded. `POST /ai/chat`, `POST /ai/chat/stream`, `POST /ai/agent`, and `POST /ai/agent/stream` MUST all remain.

#### Scenario: Migrate runs before the new processes serve
- **GIVEN** a production host whose database does not yet have `indexing_status`
- **WHEN** an operator follows the runbook release sequence
- **THEN** `migrate.sh` applies Alembic through `c4d5e6f7a8b9` before `api` and `worker` are recreated
- **AND** the scripts MUST NOT contain database passwords or API keys

#### Scenario: Omitted bounds keep defaults
- **GIVEN** a production `.env` that does not set the four file-indexing bound keys
- **WHEN** the API or worker process starts
- **THEN** page budget, parse deadline, index character cap, and embedding batch timeout MUST match the documented defaults
- **AND** `GET /health` MUST NOT fail because those keys are absent

#### Scenario: Compose does not override the bounds
- **WHEN** an operator reads `docker-compose.prod.yml`
- **THEN** `api` and `worker` MUST still take application settings from `env_file`
- **AND** MUST NOT set `PDF_MAX_PAGES`, `PDF_PARSE_TIMEOUT_SECONDS`, `FILE_INDEX_MAX_CHARS`, or `EMBEDDING_BATCH_TIMEOUT_SECONDS` in `environment:`

#### Scenario: Stuck files are re-uploaded
- **GIVEN** a file uploaded before this release that has no vectors in the files collection
- **WHEN** an operator reads the runbook for this release
- **THEN** the runbook MUST say that row is not backfilled
- **AND** MUST say re-upload is how that file becomes searchable
- **AND** MUST NOT tell the client to send `workspace_id` on `/ai/*`
