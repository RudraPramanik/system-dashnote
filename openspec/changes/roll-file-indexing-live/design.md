## Context

See proposal.md. Local `production` is dirty with the indexing release and is even with `origin/production` at `2fea21d`. CD (`.github/workflows/deploy.yml`) runs only on `workflow_dispatch` or a `v*` tag. On the VPS it fetches `origin/production`, writes `IMAGE` into `.env`, runs `migrate.sh`, `up.sh`, force-recreates `api`, `up.sh` again, then `health-check.sh`. Actions then runs `scripts/smoke_prod.py` against `SMOKE_BASE_URL`. `ship-file-indexing-production` already documented the optional bounds and the migrate-before-serve order. It did not commit or dispatch.

## Goals / Non-Goals

**Goals:**

- One commit on `production` contains the indexing release and excludes secrets.
- `workflow_dispatch` rolls that commit with the existing migrate-then-serve script.
- The Actions run is the proof: health and smoke pass.

**Non-Goals:**

- A new workflow, a `v*` tag, a frontend deploy, OCR, backfill, or hand-editing the VPS `.env` for the four bounds.
- Force push. SSH outside the workflow.

## Decisions

### 1. Dispatch, do not tag

The last live roll used `workflow_dispatch` and image tag `dispatch-<run_id>`. This release uses the same trigger and the default tag. A `v*` tag would publish a version the operator did not name. Pushing `production` is required because the VPS `git pull --ff-only origin production` must contain migration `c4d5e6f7a8b9` and the compose/runbook files the script checks out. The image itself is built from the Actions checkout of that ref.

### 2. One commit, no secrets

Stage the indexing code, migration, tests, docs, OpenSpec archive, and the production env example. Leave `.env` and `.env.production` untracked. Do not amend. Commit message states why: production can finish or fail PDF indexing instead of hanging.

### 3. Do not touch the host secret file for bounds

Code defaults match `.env.production.example`. CD already sets `IMAGE`. Adding the four keys on the box is optional and is not part of this roll.

### 4. Success is the Actions run

Apply waits until the `deploy` workflow finishes. Failure stops there. Rollback stays the existing previous-image pin. There is no backfill; stuck files are re-uploaded after the worker is on the new image.

## Risks / Trade-offs

- [VPS `git pull --ff-only` rejects a non-fast-forward] → Push only if `production` is not behind `origin/production`. Do not force.
- [Migration runs against a database that already has the columns] → `c4d5e6f7a8b9` is additive and has not shipped. A second apply of the same revision is a no-op once it is head.
- [Smoke fails after migrate] → Leave the migration in place (nullable columns). Pin the previous `IMAGE` only if the new processes are unhealthy, and do not downgrade `c4d5e6f7a8b9` while the new code is running.
- [Private GHCR pull] → The workflow already uses optional `GHCR_TOKEN`. This change does not add credentials.

## Migration Plan

1. Commit and push `production`.
2. `workflow_dispatch` the `deploy` workflow on that ref.
3. Confirm the run's health and smoke steps pass.
4. Re-upload files that never reached `files_chunks`.

## Open Questions

None that change the spec. The DashNotes frontend does not need a deploy for the API fields to exist.
