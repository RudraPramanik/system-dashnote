## MODIFIED Requirements

### Requirement: Live red-team and judges stay off the merge gate
Live jailbreak suites, live-mode eval runs that call a real model or stack, and LLM-as-judge suites MUST be labeled operator or nightly only. Those lanes MUST NOT be required for merge. Documentation that mentions them MUST state they are non-blocking. PR CI MUST NOT gain provider API keys solely to run those suites. Automated checks that enforce this lane split MUST NOT fail solely because thin CI documentation or workflow comments mention live/judge lanes while labeling them non-blocking.

#### Scenario: Operator sees non-blocking nightly label
- **GIVEN** operator docs or workflow comments that mention live jailbreak, live eval mode, or LLM-as-judge
- **WHEN** an operator reads the lane guidance for Blueprint 9 harness proof
- **THEN** those suites are labeled operator or nightly only
- **AND** they are stated as non-blocking for merge

#### Scenario: No live keys added to PR for judges
- **GIVEN** the thin PR CI workflow
- **WHEN** an operator inspects required secrets and steps for a green harness proof
- **THEN** no live LLM provider key is required for the merge-blocking harness themes
- **AND** no new merge-required job exists whose green result depends on a live judge or jailbreak suite

#### Scenario: Lane guard allows labeled documentation in thin CI
- **GIVEN** thin PR CI workflow comments that mention live eval or judge lanes and label them operator/nightly and non-blocking
- **AND** no merge-required step invokes those lanes
- **WHEN** the automated lane-separation / fixture-only guard runs on pull request CI
- **THEN** the guard passes
- **AND** documenting the non-blocking lane does not itself block merge
