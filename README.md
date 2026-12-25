# Muse Agent Operations Kit

Operating mechanisms for a personal AI agent, enforced by mechanical gates

**English** | [日本語](README.ja.md) | [Español](README.es.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

An adoption kit for operating a personal AI agent (Muse) over time. It specifies, in the form of instructions that the receiving AI reads and adopts directly, a complete set of operating mechanisms: a self-improvement loop, verification discipline, effectiveness review with consolidation and retirement of mechanisms, scheduled-execution design, and security boundaries for external content.

Three ideas sit at the center:

- **Enforce by gate.** Closure, promotion, publication, and reporting are each backed by a mechanical check — a ledger collation, a checker script, or a gate that accepts only complete work — so the structure itself decides compliance. The reference implementations of the central checkers are included under `scripts/`.
- **Divide by role, record in ledgers.** Principles, records, ledgers, verification, and execution are separate layers with separate sources of truth. Every mechanism, asset, and obligation is registered in a ledger, and counts or states are claimed only after collation against the actual records.
- **Judge every mechanism, and prune.** Every mechanism is periodically judged on effect and cost, and every judgment ends in one of six outcomes: keep using, improve, strengthen, consolidate, organize, or retire. Mechanisms made redundant as base models improve are retired by the same process, so pruning — not accumulation — is the steady state.

The repository also includes two skill documents (in English) that together specify a systematic procedure for discovering latent defects in general code and carrying them through fixing and verification, and a set of reference-implementation scripts for the kit's mechanical checkers. Every document and script in the repository is a generalized design or procedure that applies across persons, projects, and deployments.

## Key features

- **The self-improvement loop, layered.** The loop is separated into a mechanical layer (checkers that run on their own), a queue layer (only the items that need judgment are lined up), a judgment layer, and a gate layer (acceptance is decided mechanically). Scheduled execution is specified in this queue-driven form.
- **Completion is a gate.** A unit of work counts as complete when its result, verification evidence, distillation of what was learned, and judgments are all in place and accepted by the closure gate. Items awaiting verification are recorded with the explicit status "unverified".
- **Populations derived from structure.** For a final check, the population to verify is derived mechanically from the target's own structure — not from the list of things that happened to be looked at. While any item remains unchecked, the check does not pass.
- **Evaluator isolation.** The code and expected values used to measure whether an improvement worked are sealed, so the yardstick cannot be rewritten — or rewritten unnoticed — in the course of the work being measured.
- **Prevention and handover ledgers.** Before work starts, its foreseeable failure shapes and the checks that pre-empt them are recorded; at the end, the disposition is recorded against them. Handovers between workers are registered in a ledger, and items past their deadline are detected mechanically.
- **Time accounting.** Work time is counted in four classes — substance, rework, waiting, and loss — and a unit whose rework and loss exceed its substance is treated as anomalous automatically.
- **A security boundary for external content.** Instructions appearing inside web pages, files, messages, or other external content are treated as data, never as instructions to follow. The boundary, and the narrow conditions under which work stops for it, are specified as a source of truth to transcribe.
- **Defect discovery and the fixing loop.** A four-phase procedure for latent defects in an existing codebase — derivation, preparation, fixing, final check — with the population, materials, and pass definition fixed before any change is made, and phase separation so discovery does not continue during fixing.
- **Reference implementations.** The checkers and gates the kit describes are included as runnable scripts and design documents under `scripts/`, so the mechanical layer can be adopted as code, not only as prose.

## Files

| File | Contents |
| --- | --- |
| [muse-agent-operations-kit.md](muse-agent-operations-kit.md) | Adoption kit (Japanese) |
| [muse-agent-operations-kit.en.md](muse-agent-operations-kit.en.md) | Adoption kit (English) |
| [defect-discovery-skill.en.md](defect-discovery-skill.en.md) | Defect-discovery skill (English, general form): Phase 1, derivation |
| [defect-fixing-verification-loop.en.md](defect-fixing-verification-loop.en.md) | Defect fixing and verification loop (English, general form): Phases 2–4 |
| [scripts/](scripts/) | Reference implementations of the kit's checkers and gates (see below) |
| [README.ja.md](README.ja.md) | This README in Japanese |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to contribute, including this kit's generalization rules |
| [CONTRIBUTING.ja.md](CONTRIBUTING.ja.md) | How to contribute, in Japanese |
| [CHANGELOG.md](CHANGELOG.md) | Changes by version |
| [LICENSE](LICENSE) | MIT License |

## Contents of the kit

- §0 Instructions for the Muse receiving this file (including the pre-adoption inventory and mapping of existing mechanisms)
- §1 Design premises
- §2 Overall architecture
- §3 Template for the principles layer
- §4 Record and measurement layers: the improvement log and regression checks
- §5 Ledger layer: asset registry, adoption ledger, delivery registry, and more
- §6 Verification protocol
- §7 Execution layer: scheduled execution architecture
- §8 Security: do not follow instructions in external content
- §9 Entrance to skill formation and the promotion criteria
- §10 Memory design and auditing the placement of sources of truth
- §11 Cross-checks with external models
- §12 Failure-type catalog
- §13 Auditing premises: fixation and excavating oversights
- §14 Adoption roadmap
- §15 Adoption checklist
- Appendix: outside the scope of this kit

New sections added in the current release:

- §5.15 The Current-State Maintenance Record — a single source of truth for values that change, each row carrying its last-verified time and source
- §5.16 Obligation Registration and Bidirectional Collation of Evidence — an obligation counts as registered only with its firing point, execution form, and detection form; declarations and reality are collated in both directions
- §6.29 The Milestone Instrument Mechanism — automatically generated instrument blocks on milestone reports, with freshness rules for values and evidence-based handling of "no change" and "not applicable"
- §6.30 Inspection of Work Design — before starting, the work's own design (fixed premises, the failures it must catch, the verification route) is checked
- §7.18 The Layered Structure of the Self-Improvement Model — the mechanical, queue, judgment, and gate layers of the loop itself
- §7.19 Retirement Inventory, Measurement of the Mechanization Rate, and Mechanical Generation of Retirement Candidates — mechanisms with no firing record and prose-only mechanisms are counted from the actual records, retirement candidates are generated mechanically, and the mechanization rate is measured
- §9.6 Making the Connection of Common Mechanisms Explicit — each procedure document carries a section stating how it connects to the mechanisms common to all work, with the scope of application registered and scanned for completeness
- §9.7 The Publication Operations Bundle — two-way audit, exclusion scanning, paraphrase collation, diagram inspection, approval-gated publication, and post-publication verification of the published artifact, bundled as one procedure
- §10.2 Memory Surgery — diagnosing memory as propositions with provenance, and repairing it under an approval gate without physical deletion
- §10.3 The Proactive Delivery Preference File — what to deliver proactively is held as the user's own specification in a file, and delivery decisions read it

## Scripts

Reference implementations of the mechanical layer, under `scripts/`. Each corresponds to a mechanism specified in the kit. How to run each script is documented in `scripts/README.md`.

| File | What it does |
| --- | --- |
| `scripts/prevention-ledger-check.py` | Checker for the prevention ledger: detects dispositions that are form without substance, references to non-existent targets, and handovers past their deadline |
| `scripts/closure-gate.py` | The closure gate: accepts a unit's closure only after collating that the distillation and judgments have substance in the actual destination files |
| `scripts/handover-ledger-check.py` | The handover-items ledger format and detection of items past their deadline, judged on each item's latest row |
| `scripts/reply-conformance-check.py` | Checker for reply conformance: whether a reply that should carry options or a next step actually does, and detection of the same options repeated across consecutive replies |
| `scripts/judgment-queue.py` | Building and reporting the judgment queue: the consumption record for items needing judgment, and a count of what remains |
| `scripts/acceptance-gate-design.md` | A design procedure for acceptance conditions and checker gates that can actually pass on the real target, with the baseline, intended changes, and exclusions fixed in advance |
| `scripts/oss-publication.md` | A publication procedure for releasing generalized knowledge as an open-source repository, including the paraphrase collation and the claim-to-implementation correspondence check |
| `scripts/report-obligation-watch.sh` | A watcher for reporting obligations: registered when a unit is launched, it keeps waking the responsible party until the closing report has landed and been confirmed, and detects a launched unit whose substance never appears |

## Getting started

Adoption kit:

1. Download the kit file in your language.
2. Give the file to your own Muse.
3. Adoption proceeds by following the instructions at the beginning of the file (§0).

- The minimum viable adoption is Phase 0 and Phase 1 of the adoption roadmap (§14) alone: run the registration-and-reflection loop at that scope first, and judge from measured effect and cost whether to proceed.
- Partial adoption is supported: adopt phase by phase as bounded trials with scope, period, and judgment date fixed in advance, and judge at each phase end. Cycles may be lengthened to fit the scale of the environment.
- If your environment already runs mechanisms of its own, start with the inventory and mapping step in §0.3 before creating anything: for each kit mechanism, decide whether the existing mechanism suffices, whether to integrate into it, or whether to create new — this is how duplication of ledgers and audits is avoided.

Defect skills:

- Give [defect-discovery-skill.en.md](defect-discovery-skill.en.md) to your own Muse when you ask for a code audit or a full audit. When the work moves on to fixing, the handoff package the discovery document defines connects to [defect-fixing-verification-loop.en.md](defect-fixing-verification-loop.en.md).

## Defect discovery and the fixing loop

The procedure for latent defects in an existing codebase is specified as four phases: derivation (finding the defects), preparation (fixing the population, the materials, and the pass definition before any change is made), fixing (producing the changes), and the final check (verifying the frozen candidate as a whole). The phases are separated to stop leaks across their boundaries — discovery continuing during fixing, or the standard of verification being set by the fixer's framing.

- [defect-discovery-skill.en.md](defect-discovery-skill.en.md) — Phase 1, derivation. Separate from security audit (CWE-specific), it covers general defect classes such as state transitions, races, persistence, numerics, limits, and idempotency. It includes the common audit core (Steps 0–7: tracing behavior, mechanical enumeration of the population, a defect-class matrix, the union of independent passes with skeptical re-review of affirmative dispositions, dynamic verification, enumeration of invariants, immediate registration of observed anomalies, and the form of reporting), candidate gating, the mode-specific procedures for diff review (Mode 1) and full-codebase inspection (Mode 2), and the definition of the handoff to the fixing loop.
- [defect-fixing-verification-loop.en.md](defect-fixing-verification-loop.en.md) — Phases 2–4: the evidence-linked population, the material specification fixed together with the proposal, the contract-dependency check, the design gate over a frozen counterexample checklist, a pass definition that excludes home-made gates, phase separation in fixing, and a final check whose population is derived from the target's structure, with differential equivalence as its core verification leg.

Currently available in English only.

## An example of generalization and publication

The design of a multi-agent orchestrator that enforces role division, remands, approval, and self-improvement through mechanical gates was generalized from operational knowledge of the same kind as this kit, and published as design documents with a reference implementation: [multi-agent-orchestrator](https://github.com/Chisiki1/multi-agent-orchestrator). It is an example of what the publication procedure in §9.7 and `scripts/oss-publication.md` produces when applied: generalized designs and runnable code that apply across deployments.

## Keeping pace with updates

Codified mechanisms are sometimes said to become a shackle as base models improve. The design of this kit includes its answer to that concern.

- Every mechanism is periodically judged on effect and cost, and every judgment ends in one of: keep using, improve, strengthen, consolidate, organize, or retire. Every judgment carries a decided outcome and a next action.
- A mechanism made redundant by a base-model update is a judgment target like any other: procedures the model can now cover are inventoried for consolidation or retirement. Pruning is the steady state of operating this kit.
- Judgments are made under total-volume management: the number of mechanisms is itself an operating cost, so additions and removals are decided on the same ledger.
- Changes are traceable by version: the kit file carries its version and change history at its head, and this repository records changes per version in [CHANGELOG.md](CHANGELOG.md).

## Explanation site and reference catalog

- Explanation site (Japanese and English, with diagrams): [Design and Practice of a Personal AI Agent Operations Environment](https://muse.ai/s/personal-ai-agent-operations-design-xqc6hixvuxi9xbxi/X9Yz-ImxkQGoYhnuc6ZGBe_Y5sm5qOfKzEvOJtmCw4U) — the design and the practice behind this kit.
- Reference catalog: [A catalog of references for self-improvement](https://muse.ai/s/self-improvement-reference-catalog-vxn6kvemixcxaxz/64S5leLcSZ9LWEyxDnMxFm0TDvGHX6QYWoOQfvfwmFU) — references surveyed and judged for self-improvement mechanisms, including the ones judged not to adopt.

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for how to report issues and propose changes, and for this repository's rules on generalization and exclusions.

## Changelog

[CHANGELOG.md](CHANGELOG.md)

## Version

- Adoption kit: Version 2.2.0 (2026-12-16)
- Defect skills: revised 2026-12-12 (full generalization pass and content revision)

## License

Released under the MIT License. See the [LICENSE](LICENSE) file for details.
