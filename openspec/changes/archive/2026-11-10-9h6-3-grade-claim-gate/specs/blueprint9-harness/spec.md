## ADDED Requirements

### Requirement: Operator status encodes the grade-claim gate
`docs/documentation/blueprint9.md` MUST include an operator-visible status note for Blueprint 9 grades that a reader can interpret as either (a) grades not claimed yet / in progress, or (b) security B+, cost B+, and orchestration A- claimed because the four harness fixture themes pass, with file names or the focused catalog command. The note MUST NOT leave a bare achieved-grade sentence without that proof pointer. It MUST NOT mark Blueprint 8 Tier 0 hire-ready from harness work alone.

#### Scenario: Reader finds claim-or-in-progress status
- **GIVEN** `docs/documentation/blueprint9.md` after this change
- **WHEN** an operator looks for whether B+/A- are claimed
- **THEN** they find an explicit status note
- **AND** that note is either in-progress without achieved-grade assertions or claims with the theme proof pointer

#### Scenario: Grade targets table is not a silent claim
- **GIVEN** the existing “Grade targets” table that lists toward B+/A-
- **WHEN** an operator reads it beside the status note
- **THEN** they can tell targets from claimed achievement
- **AND** claimed achievement, if present, cites the fixture themes
