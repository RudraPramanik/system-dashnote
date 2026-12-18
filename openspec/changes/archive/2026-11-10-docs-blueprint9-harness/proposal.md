## Why

Blueprint 9 (9H.1–9H.6) is implemented and proven in code and fixture CI, but the canonical architecture docs still describe the pre-harness AI path. Readers of `system.md`, `lld.md`, `ai.md`, `rules.md`, and `docs/uml/` can miss the control plane, trusted context, budgets, degrade modes, and grade-proof fixtures — so the docs no longer match the product we just verified.

## What Changes

- Update `docs/documentation/system.md` so the AI surface documents the harness path: thin chat/agent routes, `HarnessContext`, request budgets, typed denials, and soft `/health/ai` including checkpointer when relevant.
- Update `docs/documentation/lld.md` with a dedicated low-level section for Slice **9H** (trust bind → policy/injection → budgets → degrade/control plane → fixture themes), and refresh chat/agent flows so they show the control-plane gate instead of only the pre-9H path.
- Update `docs/uml/README.md` and `docs/uml/diagrams.md` with Mermaid diagrams for the harness control plane and degrade/budget paths, and wire them from LLD.
- Update related canonical docs under `docs/documentation/` (`ai.md`, `rules.md`, and cross-links as needed) so AI laws and import/modification rules mention `ai/harness/*`, fail-closed tenant rules, Redis fail-open for AI budgets, and chat≠agent coexistence unchanged.
- Keep Blueprint 9 operator files (`blueprint9.md`, `blueprint/slice9_*.md`) as the ship-hardening index; this change syncs **architecture** docs to that already-complete path — it does not re-implement harness code.
- No runtime API or behavior changes.

## Capabilities

### New Capabilities

- *(none)*

### Modified Capabilities

- `canonical-docs`: Require system, LLD, UML, AI, and rules docs to describe the implemented Blueprint 9 harness (trusted context, tool ACL/injection hygiene, AI budgets, degrade + one control plane, fixture grade proof) without inventing multi-agent Slice 9 or GraphRAG as defaults.

## Impact

- Docs only: `docs/documentation/system.md`, `lld.md`, `ai.md`, `rules.md`, optionally light cross-links in `observe.md` / related indexes; `docs/uml/README.md`, `docs/uml/diagrams.md`.
- OpenSpec main spec `openspec/specs/canonical-docs/spec.md` gains delta requirements after archive.
- No application code, routers, Docker, or API contract changes.
- Existing runtime specs (`ai-harness-*`, `blueprint9-harness`) remain the behavior source of truth; this change makes human architecture docs consistent with them.
