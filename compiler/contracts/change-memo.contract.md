# Change Memo Contract

This document describes the JSON memo accepted by the compiler's
change-control workflow. The executable source of truth is
`src/chw_navigator/change_control_models.py`; this page is an authoring aid,
not a second validator.

A memo records a human-reviewed description of a proposed delta. It is not
executable clinical logic, an approval, or a replacement for the authored
variable catalog, predicate catalog, DMN tables, phrase bank, compiled
Clinical IR, or tests.

## Required shape

Unknown fields are rejected. A valid memo has this shape:

```json
{
  "metadata": {},
  "clinical_intent": "",
  "new_or_changed_inputs": [],
  "new_predicates_needed": [],
  "changed_classifications": [],
  "changed_actions": [],
  "priority_rules": [],
  "missingness_rules": [],
  "stockout_device_rules": [],
  "safety_invariants": [],
  "counseling_messages": [],
  "follow_up": [],
  "data_capture_reporting": [],
  "sunset_review_condition": "",
  "unresolved_questions": []
}
```

`metadata` must contain:

- `memo_version` (integer)
- `change_id` (string)
- `title` (string)
- `change_type`: one of `add_module`, `modify_module`, `add_option`,
  `retire_rule`, `add_commodity`, `add_test`, or `modify_context`
- `effective_date` (string)
- non-empty `applies_to` (array of strings)
- non-empty `source_provenance` (array of strings)

The compiler also requires non-empty `clinical_intent`, `priority_rules`,
`missingness_rules`, `safety_invariants`, and `sunset_review_condition`.
Other list fields may be empty when they do not apply.

## Authoring guidance

- State the intended change and source provenance without encoding it directly
  as executable logic.
- Identify affected inputs, predicates, classifications, actions, and message
  changes separately so review can compare each layer.
- Describe precedence, missing or invalid input behavior, and device or stock
  constraints explicitly.
- Put non-negotiable safety properties in `safety_invariants` and open matters
  in `unresolved_questions`. The workflow treats unresolved clinical ambiguity
  as a review blocker unless a separate human process waives it.
- Include follow-up and data/reporting implications when relevant, and name a
  condition for revisiting or retiring the change.

Examples: `../examples/change_memos/pneumonia_covid_no_test.memo.json` and
`../examples/change_memos/pneumonia_rr_cutoff_plus1.memo.json`.

## Review boundary

The change-review builder consumes a validated memo together with baseline and
updated Clinical IR. It can produce comparison artifacts, but it does not make
clinical, governance, release, or deployment decisions. See
[`../CHANGE_CONTROL.md`](../CHANGE_CONTROL.md) for the review workflow.
