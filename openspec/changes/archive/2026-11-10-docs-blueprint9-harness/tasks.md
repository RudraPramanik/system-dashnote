## 1. System overview

- [x] 1.1 Update `docs/documentation/system.md` with a Blueprint 9 / harness overview: shared control plane for chat+agent, trusted context, AI budget denials, chat≠agent coexistence, and that AI budgets are not part of hard `/health`
- [x] 1.2 Align soft `/health/ai` prose in `system.md` with current probes (include checkpointer when exposed) without making it a hard deploy gate; link to `blueprint9.md`

## 2. LLD

- [x] 2.1 Add a Slice 9H section to `docs/documentation/lld.md` covering trust bind, tool ACL/typed errors, injection hygiene, AI budgets (fail closed over limit / fail open on Redis errors), degrade/cooldown + fallbacks, and one control plane; explicitly not multi-agent Slice 9 / not GraphRAG Slice 8
- [x] 2.2 Patch LLD chat (§4.13) and agent (§4.15) flow sketches so the harness gate appears before RagService / graph invoke; refresh layer matrix / testing notes if needed for `ai/harness` and fixture themes
- [x] 2.3 Extend the LLD UML index table with links to the new harness diagrams

## 3. UML

- [x] 3.1 Add Mermaid diagrams to `docs/uml/diagrams.md` for (1) harness control-plane path JWT → context → budget → chat or agent/tools and (2) degrade/denial outcomes (budget / provider unavailable / checkpointer-down mutations)
- [x] 3.2 Update `docs/uml/README.md` index rows for the new diagrams and point them at the LLD 9H section; lightly adjust existing RAG/agent diagrams if they still imply pre-harness-only routing

## 4. AI and rules laws

- [x] 4.1 Update `docs/documentation/ai.md` with harness module map, trusted-context / budget refusal contracts, fixture grade-proof pointer, and link to `blueprint9.md` without changing chat≠agent coexistence
- [x] 4.2 Update `docs/documentation/rules.md` with fail-closed tenant/auth tool rules, Redis fail-open for AI budget probe errors only, thin routes over one harness path, and no second agent framework

## 5. Cross-check

- [x] 5.1 Spot-check cross-links among `system.md`, `lld.md`, `ai.md`, `rules.md`, `docs/uml/`, and `blueprint9.md`; fix any dead or contradictory pre-9H wording found in those files during this sync
- [x] 5.2 Confirm no application code, Docker, or CI files were changed as part of this documentation change
