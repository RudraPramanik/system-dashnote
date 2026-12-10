## Why

9H.6.1–9H.6.2 already land four no-secrets harness fixture themes on the merge-blocking thin CI pytest path. Blueprint 9 still forbids bare security B+, cost B+, and orchestration A- talk-track wording until **9H.6.3** (`docs/documentation/blueprint/slice9_eval.md`, indexed by `slice9_H.md`): an operator-facing status note that either claims those grades **with** the passing theme file/command beside them, or stays “in progress” without those grades. Product README does not currently state these grades; the claim home is `blueprint9.md`.

## What Changes

- **9H.6.3** — Grade-claim gate:
  - Add or update an operator status section on `docs/documentation/blueprint9.md` so a reader sees either “grades not claimed yet / in progress” **or** “claimed because these checks pass” with the catalog path (`tests/ai/test_harness_fixture_themes.py`) and focused command.
  - Security B+, cost B+, and orchestration A- MUST NOT appear as bare product assertions without that pointer.
  - Before claiming, re-run the four themes without a live LLM key; if red, keep or downgrade status to in-progress and do not ship the claim.
  - Leave product README alone unless it already states these grades (it does not today).
  - Do not mark Blueprint 8 Tier 0 hire-ready from harness work alone.
- Keep `/ai/chat*` and `/ai/agent*` both mounted. No second agent framework. No new CI workflow. No live jailbreak suite.
- **Out of scope:** new harness runtime; Alembic; compose; Qdrant writes; Slice 8; Slice 9; billing; inventing numeric metrics beyond the existing grade labels; making nightly judges a merge gate.

## Capabilities

### New Capabilities

- `ai-harness-grade-claims`: Operator-facing rule that Blueprint 9 security B+, cost B+, and orchestration A- may be claimed only when the four harness fixture themes are cited as passing; otherwise status stays in progress without those grade assertions.

### Modified Capabilities

- `blueprint9-harness`: Add the 9H.6.3 status/claim-gate requirement on `blueprint9.md` (claim with theme pointer, or in-progress without bare B+/A-).
- `ai-harness-fixture-themes`: Clarify that Blueprint 9 status may cite the four designated themes as the grade proof; the themes capability itself still does not invent grades.

## Impact

- Docs: primarily `docs/documentation/blueprint9.md`; thin status cross-link in `slice9_eval.md` / `evals/README.md` if they still say “waits for 9H.6.3.” No product README edit expected.
- Code / CI: no runtime change. Proof = re-run `python -m pytest tests/ai/test_harness_fixture_themes.py -q`.
- APIs: `/ai/chat*` and `/ai/agent*` both remain. Blueprint 8 hire path unchanged.
- Blueprint map: **9H.6.3 only** (final Blueprint 9 substep).
