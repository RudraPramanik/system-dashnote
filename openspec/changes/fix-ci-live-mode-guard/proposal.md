## Why

PR #35 (`production` → `stage`) is blocked by thin CI: `test_ci_fixture_eval_has_no_langfuse_judge` fails because a header comment in `.github/workflows/ci.yml` documents that `run_eval --mode live` is operator/nightly-only. The workflow already runs fixture mode only; the guard's naive substring check treats that documentation as a live-eval step and fails merge.

## What Changes

- Tighten the thin-CI / CI-lanes contract so "no live eval on PR CI" means **no merge-blocking step invokes live mode**, not "the substring `--mode live` must never appear in `ci.yml`" (including comments that correctly label live as non-blocking).
- Fix the compat-gate test (`tests/observability/test_compat_gate.py`) so comments (and other non-executable mentions) that label live/judge lanes as non-blocking do not fail CI.
- Keep the real protections: fixture eval step required; no Langfuse judge, RAGAS, or quality/live runner as required merge steps.
- Unblock the production → stage merge path once the guard passes (no deploy/CD pipeline redesign in this change).

## Capabilities

### New Capabilities

- (none)

### Modified Capabilities

- `thin-ci`: Clarify that workflow comments MAY mention live/judge lanes as non-blocking, and that the CI guard MUST distinguish documentation from executable steps so those comments do not fail the merge gate.
- `ai-harness-ci-lanes`: Align the lane-separation requirement with the same guard semantics (block live/judge as merge requirements; allow labeled documentation mentions in the thin workflow file).

## Impact

- `tests/observability/test_compat_gate.py` — adjust live/judge substring assertions.
- Possibly a one-line comment reword in `.github/workflows/ci.yml` only if needed as belt-and-suspenders; preferred fix is the test/guard semantics.
- GitHub Actions PR CI for `production` → `stage` (PR #35) and any future PRs carrying the same comment.
- No API, runtime, deploy.yml, or VPS secret changes.
