## Context

See proposal.md — Why. Blueprint 9 runtime and fixture proof already exist (`src/ai/harness/*`, `tests/ai/test_harness_*.py`, `openspec/specs/ai-harness-*`). Canonical architecture docs (`system.md`, `lld.md`, `ai.md`, `rules.md`, `docs/uml/`) still describe the pre-9H chat/agent path. Operator blueprints under `docs/documentation/blueprint9.md` and `blueprint/slice9_*.md` stay the 9H index; this change syncs human architecture docs to that reality.

## Goals / Non-Goals

**Goals:**

- Make architecture docs match the implemented harness without rewriting Blueprint 9 operator files.
- Keep one narrative across system overview → LLD → UML → AI/rules laws.
- Preserve existing doc structure and cross-link style from prior `canonical-docs` syncs.

**Non-Goals:**

- No harness runtime, route, Docker, or CI changes.
- No new frontend docs beyond optional one-line pointers if a cross-link already exists.
- No GraphRAG (Slice 8) or multi-agent (Slice 9) productization docs as part of this sync.
- No wholesale rewrite of `system.md` / `lld.md` unrelated sections.

## Decisions

1. **Extend `canonical-docs` instead of a new capability**  
   Architecture-doc accuracy already lives under `canonical-docs`. Adding 9H documentation requirements there keeps one contract for “docs match the product.”  
   *Alternative:* new `blueprint9-architecture-docs` capability — rejected as duplicate taxonomy.

2. **Doc ownership split**  
   - `system.md` — short harness overview + denial/health notes beside the router table.  
   - `lld.md` — new §4.x (e.g. 4.19) for 9H internals; patch §4.13 / §4.15 flows to show the control-plane gate.  
   - `docs/uml/` — add diagrams 13+ (control plane + degrade/denials); update README index and LLD UML table.  
   - `ai.md` / `rules.md` — laws and module map only; link to `blueprint9.md` for phase order.  
   *Alternative:* put all detail only in `ai.md` — rejected; LLD/UML are the design/diagram homes readers already use.

3. **Source of truth for behavior**  
   When wording conflicts, prefer existing `openspec/specs/ai-harness-*` and `blueprint9.md` grade status over inventing new contracts in prose. Docs describe; they do not redefine denial codes.

4. **Diagrams stay Mermaid in `diagrams.md`**  
   Match the current UML house style (no new PlantUML toolchain).

5. **Design artifact is in scope**  
   Cross-cutting multi-file documentation with an architecture pattern (control plane) benefits from explicit decisions before apply.

## Risks / Trade-offs

- **[Risk] Docs drift again after the next harness tweak** → Mitigation: requirements stay behavioral (“shared harness path”, denial classes) rather than listing every file forever; link to `blueprint9.md` for phase status.  
- **[Risk] Over-documenting internal module names** → Mitigation: name the harness package once; keep flows at sequence/component level.  
- **[Trade-off] Updating chat/agent UML vs only adding new diagrams** → Prefer add + light edit of existing RAG/agent sequences so old diagrams do not contradict the new gate.  
- **[Risk] Readers confuse 9H with Slice 9** → Mitigation: explicit “not multi-agent Slice 9” callouts in LLD and system overview.

## Migration Plan

1. Apply doc edits in the order: `system.md` → `lld.md` → UML → `ai.md` / `rules.md` → optional cross-links.  
2. No deploy or rollback beyond reverting markdown.  
3. After apply, spot-check links from UML README ↔ LLD ↔ `blueprint9.md`.

## Open Questions

None for planning — apply can choose the exact LLD section number (4.19 vs insert) as long as the UML index points at it.
