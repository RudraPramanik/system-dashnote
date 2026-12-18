## ADDED Requirements

### Requirement: System doc describes the Blueprint 9 harness path
`docs/documentation/system.md` MUST document that chat and agent generation routes share one harness path for trusted tenant context, AI request-budget checks, and known denial mapping (budget / forbidden / provider unavailable). It MUST state that `/ai/chat*` and `/ai/agent*` both remain, that HITL resume/reject stay on the agent surface, and that AI budget checks MUST NOT become part of the hard `/health` gate. Soft `/health/ai` MAY document checkpointer reachability when the product exposes it, without making checkpointer a hard deploy gate.

#### Scenario: Reader finds the control-plane story on the system overview
- **WHEN** a reader opens `docs/documentation/system.md` looking for how AI requests are gated
- **THEN** they find that chat and agent share one harness path for trusted context and AI budget checks
- **AND** they find that known denials map to 429 / forbidden / 503 (or the documented SSE equivalents)
- **AND** they find that `/ai/chat*` and `/ai/agent*` both remain mounted
- **AND** they find that AI budgets are not part of hard `GET /health`

### Requirement: LLD documents Slice 9H harness design
`docs/documentation/lld.md` MUST include a low-level design section for Slice **9H** that covers trusted context bind, tool ACL and typed errors, injection hygiene (retrieved content as data), AI request budgets (fail closed over limit; fail open on Redis errors), provider degrade/cooldown with existing model fallbacks, and one control-plane abstraction over RagService and the LangGraph assistant. Chat and agent flow diagrams in LLD MUST show the harness gate rather than implying routes own budget and tenant policy inline. The section MUST state that 9H is harness hardening, not multi-agent Slice 9 and not GraphRAG Slice 8.

#### Scenario: Implementer reads LLD for harness internals
- **WHEN** an implementer opens the 9H section of `docs/documentation/lld.md`
- **THEN** they find trusted context, tool policy, injection hygiene, budgets, degrade/control plane, and fixture proof called out
- **AND** they find that chat and agent remain separate surfaces behind one harness path
- **AND** they find an explicit note that this is not multi-agent Slice 9

### Requirement: UML diagrams cover harness control-plane and degrade paths
`docs/uml/README.md` and `docs/uml/diagrams.md` MUST include Mermaid diagrams that show (1) the harness control-plane path from JWT/request context through budget gate to chat RagService or agent graph/tools, and (2) degrade or denial outcomes for over-budget and provider-unavailable (and checkpointer-down mutation fail-closed when documented). The UML index MUST link those diagrams to the corresponding LLD 9H section. Existing chat/agent diagrams MAY be updated in place or supplemented; they MUST NOT leave readers with a pre-harness-only story as the current design.

#### Scenario: Reader finds harness diagrams from the UML index
- **WHEN** a reader opens `docs/uml/README.md`
- **THEN** they find entries for harness control-plane and degrade/denial diagrams
- **AND** those entries link into `docs/uml/diagrams.md`
- **AND** the diagrams align with the LLD 9H section

### Requirement: AI and rules docs state harness laws
`docs/documentation/ai.md` MUST document the harness module path (`ai/harness` or equivalent), trusted context over model tenant fields, AI budget refusal contracts, and that fixture themes prove grade claims without a live model key. `docs/documentation/rules.md` MUST state fail-closed tenant/authorization rules for tools, Redis fail-open only for AI budget probe errors, and that routes stay thin over one harness path without a second agent framework. Both docs MUST keep chat≠agent coexistence and MUST NOT present GraphRAG or multi-agent supervisor as the default next step for this sync.

#### Scenario: Reader applies AI laws after Blueprint 9
- **WHEN** a reader follows AI laws in `ai.md` or modification laws in `rules.md`
- **THEN** they find trusted-context and budget/harness rules that match the implemented 9H path
- **AND** they find that chat and agent still coexist
- **AND** they are not directed to treat multi-agent Slice 9 as required by this documentation sync
