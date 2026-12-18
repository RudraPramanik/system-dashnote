## Purpose

Thin PR CI (Slice 8X.1 / 7P.7): inventory-driven GitHub Actions that run pytest then Docker build without production secrets, with Dockerfile Python/apt parity and an unbroken local Compose path.

## Requirements

### Requirement: CI readiness inventory precedes workflow authoring
The implementer MUST produce a written CI readiness inventory before creating `.github/workflows/ci.yml` (unless the operator explicitly expands scope). The inventory MUST cover at least: `tests/conftest.py` env setdefaults and stubs, `pytest.ini` pythonpath/testpaths settings, Dockerfile base image and apt packages and requirements install path, which requirements file CI SHALL pip-install, whether GitHub Actions postgres/redis service containers are needed, a local or cited `pytest` baseline, and secrets that MUST NOT be required for green CI. The inventory MUST end with a READY or BLOCKED verdict.

#### Scenario: Inventory blocks YAML when pytest is largely red
- **GIVEN** local or cited `python -m pytest -q` is largely failing
- **WHEN** the inventory is completed
- **THEN** the verdict is BLOCKED (or READY only with an explicit documented allowlist)
- **AND** the implementer MUST NOT proceed to claim CI success by mass-skipping tests

#### Scenario: Inventory decides service containers
- **GIVEN** the inventory examines how tests obtain DB/Redis
- **WHEN** the report is finished
- **THEN** it states READY-without-services, NEED postgres, NEED redis, or NEED both
- **AND** it cites evidence rather than defaulting to both services

### Requirement: Thin PR CI runs pytest then Docker build without production secrets
The repository MUST provide a GitHub Actions workflow (preferred path `.github/workflows/ci.yml`) that runs on pull requests and on pushes to the default branch. The workflow MUST execute a pytest job and a Docker image build job that depends on the test job succeeding. The workflow MUST NOT require production VPS credentials, SSH deploy keys, or live LLM/Qdrant API keys for a green result. Job env for tests MUST align with inventory/conftest safe placeholders and MUST include `PYTHONPATH: src` as belt-and-suspenders alongside `pytest.ini`.

#### Scenario: PR CI green without prod secrets
- **GIVEN** a pull request whose tests pass under fixture/stub-friendly env
- **WHEN** the thin CI workflow executes
- **THEN** pytest completes successfully without production host or live AI provider secrets
- **AND** the Docker build job runs only after the test job succeeds
- **AND** the build does not require BuildKit secrets for LLM keys

#### Scenario: No deploy in thin CI
- **GIVEN** the thin CI workflow file
- **WHEN** an operator inspects jobs and steps
- **THEN** there is no SSH deploy, no production registry login requiring prod credentials, and no CD job

### Requirement: CI Python and apt match the Dockerfile
The CI test job MUST use a Python version matching the repository Dockerfile base image tag and MUST install the same apt packages as the Dockerfile apt-get layer when those packages are needed for tests (inventory-driven). As of current grounding, that means Python 3.12 for `python:3.12-slim` and `libmagic1` when present in the Dockerfile. CI MUST NOT invent a different Python minor “for convenience.”

#### Scenario: setup-python matches Dockerfile
- **GIVEN** the Dockerfile `FROM` line uses `python:3.12-slim`
- **WHEN** the CI workflow configures `setup-python`
- **THEN** the configured version is 3.12 (or the Dockerfile’s then-current major.minor)
- **AND** the workflow does not hard-require 3.11 solely because a review doc said so

#### Scenario: Apt parity for libmagic
- **GIVEN** the Dockerfile installs `libmagic1`
- **WHEN** the CI test job needs system libraries for imports or native deps
- **THEN** the job installs `libmagic1` (and any other packages from that Dockerfile apt layer)
- **AND** does not invent an unrelated apt stack

### Requirement: Local docker compose remains unbroken
Implementing thin CI MUST NOT edit `docker-compose.yml` in ways that break local `docker compose up` for the full stack (db, redis, qdrant, api, worker, nginx). Application source and conftest MUST NOT be rewritten for CI convenience unless a minimal fix is required for honest green tests and documented in the change.

#### Scenario: Local compose path intact after CI lands
- **GIVEN** thin CI has been added
- **WHEN** an operator runs the existing local compose workflow
- **THEN** the full local stack definition remains usable as before
- **AND** CI-only concerns live in the GitHub Actions workflow (and optional short docs), not in a broken compose file

### Requirement: Platform tracker marks 7P.7 when thin CI is complete
When pytest and Docker build succeed on CI without production secrets, `docs/documentation/production.md` MUST mark step 7P.7 (CI) as done.

#### Scenario: Tracker updated at gate close
- **GIVEN** the thin CI gate is green (pytest + docker build, no prod secrets)
- **WHEN** the implementer closes Slice 8X.1 / 7P.7
- **THEN** `production.md` shows 7P.7 as complete

### Requirement: PR CI runs fixture evals without live LLM keys
The thin PR CI workflow MUST include a job or step that executes the golden eval harness in fixture mode (e.g. `python evals/run_eval.py --mode fixture` with `PYTHONPATH=src` as needed). That step MUST NOT require live LLM provider keys, production VPS credentials, or SSH. Failure of fixture evals MUST fail the CI check.

#### Scenario: Fixture evals gate the PR
- **GIVEN** a pull request that breaks a fixture golden assertion
- **WHEN** thin CI runs
- **THEN** the fixture-eval step exits non-zero
- **AND** the workflow does not call live LLM APIs to evaluate those fixtures

#### Scenario: Green CI still needs no prod secrets
- **GIVEN** fixture goldens and unit tests pass
- **WHEN** thin CI completes
- **THEN** green status still does not depend on production host secrets or live AI keys

### Requirement: Harness fixture themes stay on thin PR CI without live keys
Thin PR CI MUST keep the Blueprint 9 harness fixture themes inside the merge-blocking pytest job (or an equivalent merge-blocking fixture step that needs no live LLM keys). The workflow MUST NOT add live LLM provider keys, production VPS credentials, or SSH so that harness grade proof can pass. Live jailbreak suites and LLM-as-judge jobs MUST NOT be added as required checks for merge.

#### Scenario: Harness themes covered by blocking pytest
- **GIVEN** thin CI runs `python -m pytest` (with its documented ignores) on pull requests
- **WHEN** the four designated harness fixture themes exist under `tests/ai/`
- **THEN** those themes are collected and executed by that blocking pytest job
- **AND** the job does not require a live LLM API key for them

#### Scenario: Nightly judges are not merge-required
- **GIVEN** an operator considers adding a live jailbreak or LLM-as-judge GitHub job
- **WHEN** they evaluate merge requirements for thin CI
- **THEN** such a job MUST NOT be a required merge check
- **AND** thin CI documentation or workflow comments MUST keep live/judge lanes labeled non-blocking if mentioned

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
