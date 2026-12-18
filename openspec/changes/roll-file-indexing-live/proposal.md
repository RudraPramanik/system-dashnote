## Why

Bounded PDF indexing and the production contract for it exist only in the local `production` working tree. `origin/production` is still `2fea21d`, and the VPS is still the previous GHCR image. Uploads on `https://api.aisystem.world` can hang, and `indexing_status` is not a column there. The last green CD path is `workflow_dispatch` on `.github/workflows/deploy.yml` (migrate, then up, then health and smoke). That path has not run for this release.

## What Changes

- Commit the local indexing release on `production` and push it to `origin/production`. The commit MUST include the worker bounds, migration `c4d5e6f7a8b9`, tests, runbook §3.1, and `.env.production.example`. It MUST NOT include `.env`, `.env.production`, or other secret files.
- Dispatch the existing `deploy` workflow on the `production` ref. Do not add a branch-push trigger and do not create a `v*` tag. Assumption: `workflow_dispatch` with the default `dispatch-<run_id>` image tag, matching the last live run.
- A successful run MUST leave `GET /health` green after `migrate.sh` has applied `c4d5e6f7a8b9` and `api` plus `worker` have been recreated from that image. The four bound keys stay optional on the VPS `.env`. Files that never indexed are still recovered by re-upload.
- The DashNotes Next.js app is out of scope. `/ai/chat*` and `/ai/agent*` stay separate.

## Capabilities

### New Capabilities

<!-- None. -->

### Modified Capabilities

- `production-platform`: The bounded file-indexing release reaches the live VPS through the existing dispatch-only CD path, with secrets kept off git and migrate-before-serve preserved.

## Impact

- Git: one commit on `production`, then `git push origin production`. No force push.
- CD: `gh workflow run` (or equivalent) of `deploy.yml` against `production`. The workflow already pulls that branch on the VPS, sets `IMAGE`, runs `migrate.sh`, then `up.sh`, then health and `scripts/smoke_prod.py`.
- Runtime: production Postgres gains nullable `indexing_status` and `indexing_error`. API and worker start serving the bounded indexer. No VPS `.env` edit is required for the four bounds.
- Non-goals: a new workflow, a version tag, OCR, backfill, SSH outside CD, frontend deploy, editing host secrets.
