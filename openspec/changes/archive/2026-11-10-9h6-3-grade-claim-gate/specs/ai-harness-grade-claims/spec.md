## Purpose

Defines the Blueprint 9 operator rule that security B+, cost B+, and orchestration A- may be asserted only when the four harness fixture themes are cited as the passing proof, otherwise status stays in progress without those grades.

## ADDED Requirements

### Requirement: Grade claims require a theme pointer
Operator-facing text that asserts Blueprint 9 security B+, cost B+, or orchestration A- as achieved for this product MUST name the four harness fixture themes’ catalog (file and/or focused command) as the proof. A bare “we are B+” / “we are A-” sentence without that pointer is forbidden. Target tables that describe aspirational “toward” grades without claiming current achievement MAY remain when clearly labeled as targets.

#### Scenario: Claim includes proof path
- **GIVEN** an operator status note that claims security B+, cost B+, and orchestration A-
- **WHEN** a reader inspects the claim
- **THEN** they see a pointer to `tests/ai/test_harness_fixture_themes.py` or the focused pytest command for those four themes
- **AND** the claim does not stand alone without that pointer

#### Scenario: Bare grade sentence is forbidden
- **GIVEN** draft docs that say the product “is B+” or “is A-” with no theme proof
- **WHEN** the grade-claim gate is applied
- **THEN** that sentence is removed or rewritten
- **AND** either a theme pointer is added or the status stays in progress

### Requirement: Red fixtures block the claim
If the four designated harness fixture themes do not pass without a live LLM key, the operator status MUST NOT claim security B+, cost B+, or orchestration A-. Status MUST stay “in progress” (or equivalent) without those grade assertions until the themes pass.

#### Scenario: Failing themes keep status in progress
- **GIVEN** one or more designated theme checks fail
- **WHEN** the grade-claim gate is evaluated
- **THEN** blueprint status does not claim B+ or A- as achieved
- **AND** no live LLM key is required to justify withholding the claim

### Requirement: Hire path stays on Blueprint 8
Claiming Blueprint 9 harness grades MUST NOT mark Blueprint 8 Tier 0 hire-ready by itself. `/ai/chat*` and `/ai/agent*` MUST both remain.

#### Scenario: Harness grades do not flip hire gate
- **WHEN** Blueprint 9 grade status is updated under this capability
- **THEN** Blueprint 8 remains the ship and hire default
- **AND** chat and agent routes both still exist
