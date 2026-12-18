## 1. Commit the release

- [x] 1.1 On branch `production`, confirm `git status` does not list `.env` or `.env.production`, and that the branch is not behind `origin/production`.
- [x] 1.2 Stage the indexing release: worker and parser bounds, migration `c4d5e6f7a8b9`, file API fields, tests, runbook §3.1, `.env.production.example`, compose comments, and the OpenSpec specs for this release. Leave secret files unstaged.
- [x] 1.3 Commit that set with a message that says production PDF indexing finishes or fails instead of hanging. Do not amend and do not skip hooks.

## 2. Push and dispatch

- [ ] 2.1 Push `production` to `origin` with a fast-forward only. Do not force-push. Do not create a `v*` tag.
- [ ] 2.2 Run `workflow_dispatch` on `.github/workflows/deploy.yml` for ref `production`, with the default image tag. Do not add a branch-push trigger.

## 3. Prove the roll

- [ ] 3.1 Wait for that Actions run. A pass MUST include migrate, health-check, and `scripts/smoke_prod.py`. Record the run URL.
- [ ] 3.2 If the run fails, stop and report the failing step. Do not downgrade `c4d5e6f7a8b9` while the new image is the one that was started.
