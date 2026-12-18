## 1. Production env contract

- [x] 1.1 Append `PDF_MAX_PAGES=30`, `PDF_PARSE_TIMEOUT_SECONDS=45`, `FILE_INDEX_MAX_CHARS=80000`, and `EMBEDDING_BATCH_TIMEOUT_SECONDS=20` to `.env.production.example`. Note that an existing VPS `.env` may omit them and the process keeps these defaults.
- [x] 1.2 Confirm `docker-compose.prod.yml` `api` and `worker` `environment:` blocks do not set those four keys. Leave `DEBUG=false` as it is.

## 2. Runbook

- [x] 2.1 Add a release subsection to `docs/deployment/runbook.md`: `migrate.sh` (`alembic upgrade head`, including `c4d5e6f7a8b9`) before recreating `api` and `worker` together, then `health-check.sh`. State that `/health` stays Postgres and Redis, that omitted bound keys use code defaults, that pre-release files are not backfilled (re-upload), and that `/ai/chat*` and `/ai/agent*` stay separate. Do not embed secrets.

## 3. Tests

- [x] 3.1 Add a test that `Settings` defaults match those four values, that `.env.production.example` contains them, and that `docker-compose.prod.yml` does not assign them.
- [x] 3.2 Add a test that Alembic revision `c4d5e6f7a8b9` revises `a1b2c3d4e5f6` and adds nullable `indexing_status` and `indexing_error` with no server default.
- [x] 3.3 Run `python -m pytest tests/config tests/files -q` for the new tests and `openspec validate ship-file-indexing-production --strict`.
