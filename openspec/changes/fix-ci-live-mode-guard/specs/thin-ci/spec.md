## ADDED Requirements

### Requirement: Thin CI static guard ignores non-executable live mentions
The automated thin-CI static guard that proves PR CI stays fixture-only MUST treat documentation and workflow comments that label live eval, jailbreak, or LLM-as-judge lanes as non-blocking as allowed. The guard MUST fail only when the workflow would invoke those lanes as merge-blocking steps (or otherwise require live provider keys for green merge). A substring match against the entire workflow file that fails solely because a comment contains `--mode live` (or similar documentation phrasing) MUST NOT be considered a valid failure of this guard.

#### Scenario: Comment documenting non-blocking live mode does not fail CI
- **GIVEN** `.github/workflows/ci.yml` contains a comment stating that `run_eval --mode live` (or live jailbreak / LLM-as-judge) is operator or nightly only and not a merge requirement
- **AND** the workflow's executable steps run fixture evals only and do not invoke live mode
- **WHEN** the thin CI static guard runs as part of the merge-blocking pytest job
- **THEN** the guard passes
- **AND** CI does not fail solely because the comment text contains `--mode live`

#### Scenario: Executable live eval step still fails the guard
- **GIVEN** a thin CI workflow step that runs `evals/run_eval.py --mode live` (or an equivalent live/judge merge-blocking invocation)
- **WHEN** the thin CI static guard runs
- **THEN** the guard fails
- **AND** the merge-blocking check stays red until live/judge is removed from required steps
