## Context

See proposal.md for why. 9H.6.1 catalog: `tests/ai/test_harness_fixture_themes.py`. 9H.6.2 placed it on thin CI pytest and labeled live/judge non-blocking. Product README has no B+/A- harness grade sentences. `blueprint9.md` already has aspirational “Grade targets” (toward B+/A-) and deferred-claim language (“waits for 9H.6.3”, “Do not claim … until themes pass”).

## Goals / Non-Goals

**Goals:**

- One clear operator status on `blueprint9.md`: claim-with-proof **or** in-progress.
- Re-verify the four themes before claiming; fail closed to in-progress if red.
- Refresh stale “this file is planning / runtime later” framing where it contradicts shipped 9H.1–9H.6.2 work, without rewriting the whole blueprint.

**Non-Goals:**

- New runtime or CI jobs.
- Product README edits (no grades there today).
- Blueprint 8 hire-ready flip.
- Inventing new numeric scorecards.
- Live jailbreak / judge merge gates.

## Decisions

### 1. Claim home is `blueprint9.md` only

**Choice:** Put the 9H.6.3 status paragraph on `docs/documentation/blueprint9.md`. Leave product README untouched. Optionally update one-line deferrals in `slice9_eval.md` and `evals/README.md` that still say “waits for 9H.6.3.”

**Why:** Blueprint fallback explicitly prefers blueprint9 status when README never stated the grades.

**Alternatives:** Add a README AI section claim (rejected — invents a surface that does not exist). Claim only in OpenSpec main specs (rejected — operators read blueprint9).

### 2. Prefer claim-with-proof when themes are green

**Choice:** On apply, run `python -m pytest tests/ai/test_harness_fixture_themes.py -q`. If all four pass, write status that **claims** security B+, cost B+, and orchestration A- **because** those themes pass, naming the catalog file and focused command. If any fail, write in-progress status and do not claim.

**Why:** Validation gate allows either shape; themes and CI lanes already exist. Claiming without a fresh green run would violate the error boundary.

**Alternatives:** Always leave “in progress” forever (rejected — never closes Blueprint 9). Claim without re-running (rejected — can contradict red fixtures).

### 3. Keep “Grade targets” table; separate “Grade status”

**Choice:** Leave the aspirational From/Toward table. Add a distinct **Grade status** (or equivalent) subsection so targets are not mistaken for silent achievement claims.

**Why:** Spec requires readers to tell targets from claimed achievement.

### 4. Stale planning banner

**Choice:** Soften or replace the top “This file is planning. … Runtime harness code is a later change” sentence so it no longer implies runtime is unfinished, while keeping Blueprint 8 as hire default and non-goals intact.

**Why:** 9H.1–9H.5 runtime and 9H.6.1–9H.6.2 proof already shipped; leaving the banner unedited after claiming grades would confuse operators.

## Risks / Trade-offs

- [Themes flake red on apply] → Status stays in-progress; do not invent a claim.
- [Talk-track still says bare B+] → Status paragraph is the single source; update evals README deferral lines.
- [Hire path confusion] → Explicitly restate Blueprint 8 remains hire/ship default in the status note.
- [Over-claim vs honest workspace-assistant grades] → Keep existing “honest targets for this notes workspace assistant” framing; do not upgrade to enterprise platform language.

## Migration Plan

1. Re-run the four theme checks.
2. Edit `blueprint9.md` status (+ thin cross-link cleanups).
3. No Alembic, compose, or deploy. Rollback = revert the status paragraph.

## Open Questions

None — claim home, green-vs-red rule, and README non-edit are locked.
