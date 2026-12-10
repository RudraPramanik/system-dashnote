## 1. Harden the thin-CI fixture-only guard

- [x] 1.1 Update `test_ci_fixture_eval_has_no_langfuse_judge` in `tests/observability/test_compat_gate.py` so `--mode live` (and equivalent live/judge bans) are checked against comment-stripped / executable workflow text, not raw file text that includes documentation comments
- [x] 1.2 Keep the positive assert that fixture evals are present (`evals/run_eval.py --mode fixture`) and keep bans on Langfuse judge / RAGAS / quality runners as merge steps
- [x] 1.3 Ensure an executable `run:` that invokes `--mode live` would still fail the guard (regression against a real live step)

## 2. Verify and unblock merge

- [x] 2.1 Run `python -m pytest tests/observability/test_compat_gate.py -q` locally and confirm green with the existing `ci.yml` header comment intact
- [ ] 2.2 Push the fix onto the `production` PR head for #35 (or update the open PR) and confirm GitHub Actions `test` then `build` succeed
- [ ] 2.3 Merge PR #35 (`production` → `stage`) once checks are green
