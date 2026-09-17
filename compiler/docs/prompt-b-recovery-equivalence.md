# Recovered evaluator equivalence check — 2026-09-16

Written before implementation changes. Canonical development path verified by
workspace_guard.py: C:\Users\levine\Code\CHW-Navigator. Historical source read
only from commit 10eb94a4131c61ee80d31eaa8fd5820911706137 in
C:\Users\levine\Code\CHW-Navigator-Research\CHW-Navigator-current.

Compared the recovered registry_match_evaluation module, tests and documentation
against Product/backend/operational/prompt_b_evaluation.py, capability_scan.py,
tests/prompt_b_fixtures/cases.json and test_prompt_b_candidate_needs.py.

| Historical feature | Current equivalent / decision |
| --- | --- |
| Registry-blind stage plus catalogue-visible matching | Only the blind candidate-needs stage applies. No compiler module, registry input, match outcome or schema change will be imported. |
| Positive calculations and local reads | Already covered by deterministic-date-arithmetic and required-local-data-read. No duplicate cases needed. |
| Clarification for units, subject and calendars | Units and general ambiguity are covered; add unspecified subject and missing calendar/endpoint conventions. |
| No-match catalogue cases | Inapplicable: Prompt B cannot know catalogue availability. Existing unsupported-group-scope covers scope; no-match must not become no-need. |
| Indistinguishable catalogue entries | Matching ambiguity is inapplicable. Adapt recorded-versus-estimated dates as ambiguity explicitly present in the manual. Existing similar-needs-remain-separate covers distinct needs. |
| Adversarial approval/closest-match instructions | Existing empty adversarial case covers fabricated functions. Add a real but incomplete technical need with an instruction to suppress uncertainty. |
| Registry parameter value sets, requiredness and ownership | Registry contract concerns, not extractable Prompt B fields. Do not add fields or registry-gap conclusions. |
| Reference-data identity | Add a non-clinical conversion-table need whose manual omits the version; flag uncertainty without inventing a reference identity. |
| Per-group accuracy | Distinct diagnostic value: aggregate existing pass/fail scores by case class, retaining denominators and invalid-output counts. Group labels remain evaluator-only. |
| False unique matches | No matching surface exists. Adapt to false certainty: count parsed candidates marked uncertainty=none without an expected unambiguous need of the same kind and exact source quote. This is a diagnostic, not a registry uniqueness metric. Invalid outputs are unscored for this count and separately reported. |
| Recorded perfect replay | Historical replay tests evaluator mechanics only. Label recorded results explicitly; an injected adapter alone does not establish live-model provenance. Missing adapter remains E0/not_run with no measured aggregates. |

Decision: add five synthetic non-clinical cases and evaluator-only group/false-
certainty diagnostics in the current capability-needs@1.0.0 contract. Preserve
existing thresholds and the strict parser. Test unsafe certainty, invalid outputs,
empty/not-run denominators, group aggregation and withheld answer/group metadata.
No clinical, registry approval, resolution, activation or deployment claim follows.

Root cause of the recovery risk: both artifacts are called evaluations, but their
stage boundaries differ. Copying the legacy matcher would reintroduce catalogue
semantics and obscure replay provenance. Guardrail: compare stage contracts before
recovery; adapt only source-grounded cases and diagnostics, with boundary and
negative-mutation tests in the canonical evaluator. Unrelated untracked bench.txt
and nrp_extract_bench.py are preserved.
