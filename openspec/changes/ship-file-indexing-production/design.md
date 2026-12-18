## Context

See proposal.md. Production already deploys with `docker-compose.prod.yml`: `migrate` runs `alembic upgrade head`, then `up.sh` starts `api` and `worker` from `env_file: .env`. Prod `environment:` sets only `DEBUG=false` on api and worker. `Settings` already defaults the four file-indexing bounds. `.env.production.example` and the runbook do not mention this release.

## Goals / Non-Goals

**Goals:**

- Operators can ship `c4d5e6f7a8b9` with the current scripts, in the right order, without editing compose.
- The production env example shows the optional bounds. Missing keys keep code defaults.

**Non-Goals:**

- Dispatching GitHub CD, SSH to the VPS, or committing the host `.env`.
- New workflow files, OCR, backfill, or changes to `/ai/chat*` and `/ai/agent*`.

## Decisions

### 1. Reuse migrate.sh then up.sh

No new deploy script. The runbook gains a short release subsection: pull or set `IMAGE`, run `migrate.sh`, then `up.sh`, then `health-check.sh`. Api and worker recreate together so neither serves the new columns before the migration. Rollback stays the existing image pin; do not downgrade `c4d5e6f7a8b9` while the new code is running. A forward fix is preferred. The additive columns can stay if the app is rolled back.

### 2. Document bounds only in the env example

Append the four keys to `.env.production.example` with the same numbers as `Settings`. Do not add them to `docker-compose.prod.yml` `environment:`. An existing VPS `.env` that omits them is valid. `GET /health` is unchanged.

### 3. Recovery is re-upload

The runbook states there is no backfill job. A file that never landed in `files_chunks` is recovered by uploading it again after the worker is on this release.

## Risks / Trade-offs

- [Operator recreates containers before migrate] → Runbook order is migrate, then up. The new processes expect the columns.
- [Host `.env` is not updated] → Code defaults match the example. No boot failure.
- [Rollback of the app with the columns present] → Old code ignores unknown columns. Downgrading the migration while the new code runs will 500. Runbook says prefer a forward fix.

## Migration Plan

1. Merge this documentation with the indexing code.
2. On the VPS or via the existing `workflow_dispatch` / `v*` CD: `migrate.sh`, then `up.sh`, then `health-check.sh`.
3. Re-upload files that never indexed. Do not expect old rows to flip to `ready`.

## Open Questions

None that change the spec. Live CD dispatch stays an operator step after the commit is on the branch CD builds.
