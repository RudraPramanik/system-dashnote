## Context

See proposal.md — Why. Thin CI already runs `evals/run_eval.py --mode fixture` only. The failing check is `test_ci_fixture_eval_has_no_langfuse_judge` in `tests/observability/test_compat_gate.py`, which reads all of `.github/workflows/ci.yml` and asserts `"--mode live" not in ci`. A header comment added for Blueprint 9H.6.2 documents that live mode is operator/nightly-only; that substring trips the assert. Specs already allow (and require) labeling live/judge as non-blocking when mentioned.

## Goals / Non-Goals

**Goals:**
- Make the fixture-only / no-live-judge guard match intent: block executable live/judge merge steps, allow documenting that those lanes are non-blocking.
- Restore green thin CI so production → stage (PR #35) can merge without changing deploy or runtime behavior.

**Non-Goals:**
- Redesigning CD / `deploy.yml`, VPS SSH, or branch strategy.
- Moving live evals onto PR CI or adding provider keys to Actions.
- Broad YAML parsing library; keep the guard small and local to the existing test module.
- Rewriting unrelated compat-gate assertions (Langfuse / RAGAS / quality) except where the same comment-false-positive pattern applies.

## Decisions

1. **Primary fix: harden the guard, not silence the comment**  
   Prefer changing `test_ci_fixture_eval_has_no_langfuse_judge` so it inspects executable workflow content (or strips `#` comments) before asserting absence of `--mode live`.  
   **Why:** Specs already require comments to label live as non-blocking when mentioned; deleting the comment would fight the docs contract.  
   **Alternative considered:** Reword the `ci.yml` comment to avoid the substring only — unblocks merge faster but leaves the guard fragile for the next helpful comment. May still do a tiny comment tweak as optional belt-and-suspenders after the test fix.

2. **How to strip / scope the check**  
   Minimal approach: strip full-line and trailing `# ...` YAML comments from the workflow text (or join only `run:` step bodies) before asserting `"--mode live" not in …`. Keep asserting fixture step presence and absence of langfuse/ragas/quality runner names on the same scoped text.  
   **Why:** No new dependency; matches “executable steps” semantics without a full Actions YAML AST.  
   **Alternative considered:** Only assert negative patterns against lines under `run:` — slightly stronger against sneaky `run: … --mode live`, slightly more brittle to multiline YAML folding. Prefer comment-strip first; if easy in the same edit, also ensure no `run:` line invokes live mode.

3. **Keep positive fixture assertion**  
   Continue requiring `evals/run_eval.py --mode fixture` (or equivalent) in the workflow so the guard still proves the L0 lane is present.

4. **Verification path**  
   Local: `python -m pytest tests/observability/test_compat_gate.py -q` (and full thin pytest if convenient). Remote: push/update PR #35 head so GitHub Actions re-runs; expect `test` then `build` green.

## Risks / Trade-offs

- **[Risk] Comment-strip misses an unusual YAML form that still runs live** → Mitigation: also fail if any non-comment `run:` content contains `--mode live` / `run_eval.py --mode live`; keep fixture-step positive assert.
- **[Risk] Over-scoping the guard and missing a real regression** → Mitigation: do not remove the Langfuse/RAGAS/quality bans; only change how live-mode absence is evaluated.
- **[Trade-off] Tiny comment reword alone is smaller diff but weaker long-term** → Prefer guard fix as the mergeable definition of done.

## Migration Plan

1. Land guard fix on `production` (or the PR branch that feeds #35).
2. Re-run / wait for CI on PR #35; merge to `stage` when green.
3. No rollback beyond reverting the test change; runtime/deploy unchanged.

## Open Questions

None — comment-strip vs run-step-only is an implementation detail within Decision 2; either satisfies the specs if executable live steps still fail.
