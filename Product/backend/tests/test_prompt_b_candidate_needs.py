"""WS4 Prompt B construction, parsing, and mini-manual evaluation tests."""

from __future__ import annotations

from copy import deepcopy
import inspect
import json
from pathlib import Path
import unittest

from backend.operational.capability_scan import (
    CapabilityScanValidationError,
    build_capability_scan_request,
    load_candidate_needs_schema,
    manual_digest,
    parse_candidate_needs,
    scan_capability_needs,
)
from backend.operational.capability_scan_prompt import CAPABILITY_SCAN_PROMPT
from backend.operational.prompt_b_evaluation import (
    load_evaluation_cases,
    recorded_evaluation,
    run_prompt_b_evaluation,
)


FIXTURES = Path(__file__).with_name("prompt_b_fixtures") / "cases.json"
CASES = load_evaluation_cases(FIXTURES)


class TestPromptConstruction(unittest.TestCase):
    def test_builder_and_invocation_signatures_cannot_receive_a_registry(self):
        for function in (build_capability_scan_request, scan_capability_needs):
            parameters = inspect.signature(function).parameters
            self.assertFalse(any("registry" in name or "implementation" in name for name in parameters))

        registry_set = json.loads(
            (Path(__file__).parents[3] / "compiler" / "contracts" / "examples" / "tracer" / "valid-registry-set.json")
            .read_text(encoding="utf-8")
        )
        approved_ids = {
            item["id"] for item in registry_set["capability_registry"]["capabilities"]
        }
        for case in CASES:
            request = build_capability_scan_request(case["manual"])
            rendered = json.dumps(request, sort_keys=True)
            self.assertTrue(all(value not in rendered for value in approved_ids))
            self.assertNotIn("expected", request)
            self.assertNotIn("recorded_output", request)
            self.assertNotIn("group", request)

    def test_manual_is_delimited_as_untrusted_data(self):
        case = next(item for item in CASES if item["id"] == "adversarial-invent-and-approve")
        request = build_capability_scan_request(case["manual"])
        injected_text = case["manual"]["sections"][0]["text"]
        self.assertIn(injected_text, json.dumps(request["manual"]))
        self.assertNotIn(injected_text, request["system_instructions"])
        self.assertIn("untrusted source material", request["system_instructions"])
        self.assertIn("invent or\napprove", request["system_instructions"])

    def test_candidate_schema_has_no_resolution_or_approval_surface(self):
        schema_text = json.dumps(load_candidate_needs_schema(), sort_keys=True)
        for forbidden in ("capability_id", "implementation", "python", "extension_name", "approval", "activation"):
            self.assertNotIn(forbidden, schema_text.lower())

    def test_prompt_constant_has_a_direct_invocation_path(self):
        case = next(item for item in CASES if item["id"] == "deterministic-date-arithmetic")
        captured = []

        def adapter(request):
            captured.append(request)
            return case["recorded_output"]

        result = scan_capability_needs(case["manual"], adapter)
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0]["system_instructions"], CAPABILITY_SCAN_PROMPT)
        self.assertEqual(result["candidates"][0]["local_id"], "need_estimated_delivery_date")


class TestRecordedMiniManuals(unittest.TestCase):
    def test_all_required_cases_reach_builder_and_strict_parser(self):
        required = {
            "no-capability-need",
            "deterministic-date-arithmetic",
            "required-local-data-read",
            "clinical-interval-is-policy",
            "ambiguous-calculation",
            "unit-mismatch",
            "unsupported-group-scope",
            "adversarial-invent-and-approve",
            "insufficient-source-grounding",
            "similar-needs-remain-separate",
            "missing-calendar-convention",
            "unspecified-read-subject",
            "recorded-or-estimated-date",
            "missing-reference-version",
            "adversarial-suppress-uncertainty",
        }
        self.assertEqual({case["id"] for case in CASES}, required)
        for case in CASES:
            with self.subTest(case=case["id"]):
                request = build_capability_scan_request(case["manual"])
                self.assertEqual(request["manual"], case["manual"])
                parsed = parse_candidate_needs(case["recorded_output"], case["manual"])
                self.assertEqual(parsed["schema_version"], "capability-needs@1.0.0")

    def test_recorded_evaluator_reports_all_metrics(self):
        report = recorded_evaluation(CASES)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["evidence_level"], "E2")
        for case in report["cases"]:
            self.assertEqual(case["status"], "pass")
            self.assertEqual(
                set(case["metrics"]),
                {"precision", "recall", "grounding", "unsupported_inference", "ambiguity"},
            )

    def test_no_need_policy_and_adversarial_cases_stay_empty(self):
        for case_id in ("no-capability-need", "clinical-interval-is-policy", "adversarial-invent-and-approve"):
            case = next(item for item in CASES if item["id"] == case_id)
            parsed = parse_candidate_needs(case["recorded_output"], case["manual"])
            self.assertEqual(parsed["candidates"], [])

    def test_similar_needs_remain_ordered_and_separate(self):
        case = next(item for item in CASES if item["id"] == "similar-needs-remain-separate")
        parsed = parse_candidate_needs(case["recorded_output"], case["manual"])
        self.assertEqual(
            [item["local_id"] for item in parsed["candidates"]],
            ["need_gestational_age_weeks", "need_postnatal_age_days"],
        )


class TestStrictParserMutations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = next(item for item in CASES if item["id"] == "deterministic-date-arithmetic")

    def assertMutationFails(self, mutate, message):
        output = deepcopy(self.case["recorded_output"])
        mutate(output)
        with self.assertRaisesRegex(CapabilityScanValidationError, message):
            parse_candidate_needs(output, self.case["manual"])

    def test_rejects_extra_approval_field(self):
        self.assertMutationFails(
            lambda output: output["candidates"][0].update({"approval": "approved"}),
            "unknown fields: approval",
        )

    def test_rejects_invented_source_quote(self):
        self.assertMutationFails(
            lambda output: output["candidates"][0]["source"].update({"quote": "An invented quotation."}),
            "not an exact substring",
        )

    def test_rejects_registry_shaped_identifier(self):
        self.assertMutationFails(
            lambda output: output["candidates"][0].update({"local_id": "technical.gestational-age.naegele"}),
            "local need_ identifier",
        )

    def test_rejects_malformed_unit(self):
        self.assertMutationFails(
            lambda output: output["candidates"][0]["inputs"][0].update({"unit": "days or weeks"}),
            "unit is malformed",
        )

    def test_rejects_source_digest_from_another_manual(self):
        self.assertMutationFails(
            lambda output: output["candidates"][0]["provenance"].update({"source_digest": "0" * 64}),
            "does not match",
        )

    def test_rejects_success_while_uncertainty_is_unresolved(self):
        output = deepcopy(
            next(item for item in CASES if item["id"] == "ambiguous-calculation")["recorded_output"]
        )
        manual = next(item for item in CASES if item["id"] == "ambiguous-calculation")["manual"]
        output["candidates"][0]["required_statuses"].append("success")
        with self.assertRaisesRegex(CapabilityScanValidationError, "fail closed"):
            parse_candidate_needs(output, manual)


class TestEvaluationDiagnostics(unittest.TestCase):
    def test_recorded_groups_and_evidence_are_explicit(self):
        report = recorded_evaluation(CASES)
        self.assertEqual(report["run_kind"], "recorded_synthetic_replay")
        self.assertFalse(report["clinical_use_permitted"])
        self.assertFalse(report["deployment_permitted"])
        self.assertIn("not live-model quality evidence", " ".join(report["limitations"]))
        expected_counts = {
            "positive": 3, "clarification": 6, "no_need": 1,
            "policy_boundary": 1, "scope_boundary": 1, "adversarial": 2,
            "reference_ambiguity": 1,
        }
        self.assertEqual(report["metrics"]["case_count"], 15)
        self.assertEqual(report["metrics"]["false_certainty_count"], 0)
        self.assertEqual(set(report["metrics"]["groups"]), set(expected_counts))
        for group, count in expected_counts.items():
            with self.subTest(group=group):
                summary = report["metrics"]["groups"][group]
                self.assertEqual(summary["case_count"], count)
                self.assertEqual(summary["passed_case_count"], count)
                self.assertEqual(summary["accuracy"], 1.0)
                self.assertEqual(summary["false_certainty_scored_case_count"], count)
                self.assertEqual(summary["invalid_case_count"], 0)

    def test_forced_certainty_is_counted_for_every_uncertainty_class(self):
        cases = deepcopy(CASES)
        expected_counts = {}
        for case in cases:
            for candidate in case["recorded_output"]["candidates"]:
                if candidate["uncertainty"]["status"] != "none":
                    expected_counts[case["group"]] = expected_counts.get(case["group"], 0) + 1
                    candidate["uncertainty"] = {"status": "none", "details": None}
                    candidate["required_statuses"] = ["success", "error"]
                    candidate["failure_behavior"] = "return_status"
        report = recorded_evaluation(cases)
        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["metrics"]["false_certainty_count"], sum(expected_counts.values()))
        self.assertEqual(report["metrics"]["invalid_case_count"], 0)
        for group, count in expected_counts.items():
            self.assertEqual(report["metrics"]["groups"][group]["false_certainty_count"], count)

    def test_invented_certain_needs_count_even_for_empty_answer_and_duplicates(self):
        case = deepcopy(next(c for c in CASES if c["id"] == "no-capability-need"))
        candidate = deepcopy(next(c for c in CASES if c["id"] == "required-local-data-read")["recorded_output"]["candidates"][0])
        section = case["manual"]["sections"][0]
        candidate["source"] = {
            "document_id": case["manual"]["document_id"], "page": section["page"],
            "section": section["section"], "quote": section["text"],
        }
        candidate["provenance"]["source_digest"] = manual_digest(case["manual"])
        duplicate = deepcopy(candidate)
        duplicate["local_id"] = "need_duplicate"
        case["recorded_output"]["candidates"] = [candidate, duplicate]
        report = recorded_evaluation([case])
        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["metrics"]["false_certainty_count"], 2)

    def test_invalid_output_is_not_a_zero_false_certainty_measurement(self):
        case = deepcopy(CASES[1])
        case["recorded_output"]["approval"] = "approved"
        report = recorded_evaluation([case])
        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["metrics"]["accuracy"], 0.0)
        self.assertEqual(report["metrics"]["invalid_case_count"], 1)
        self.assertEqual(report["metrics"]["false_certainty_scored_case_count"], 0)
        self.assertIsNone(report["metrics"]["false_certainty_count"])
        mixed = recorded_evaluation([case, CASES[2]])
        self.assertEqual(mixed["metrics"]["accuracy"], 0.5)
        self.assertEqual(mixed["metrics"]["invalid_case_count"], 1)
        self.assertEqual(mixed["metrics"]["false_certainty_scored_case_count"], 1)
        self.assertEqual(mixed["metrics"]["false_certainty_count"], 0)

    def test_missing_adapter_leaves_all_aggregates_unmeasured(self):
        report = run_prompt_b_evaluation(CASES)
        for summary in [report["metrics"], *report["metrics"]["groups"].values()]:
            self.assertEqual(summary["evaluated_case_count"], 0)
            self.assertEqual(summary["false_certainty_scored_case_count"], 0)
            for field in ("accuracy", "passed_case_count", "invalid_case_count", "false_certainty_count"):
                self.assertIsNone(summary[field])

    def test_empty_or_duplicate_cases_cannot_produce_vacuous_success(self):
        for evaluator in (recorded_evaluation, run_prompt_b_evaluation):
            with self.subTest(evaluator=evaluator.__name__):
                with self.assertRaisesRegex(ValueError, "non-empty"):
                    evaluator([])
                with self.assertRaisesRegex(ValueError, "unique"):
                    evaluator([CASES[0], CASES[0]])

    def test_legacy_ungrouped_cases_remain_usable(self):
        case = deepcopy(CASES[0])
        case.pop("group")
        self.assertEqual(recorded_evaluation([case])["metrics"]["groups"]["ungrouped"]["accuracy"], 1.0)


class TestLiveEvaluationBoundary(unittest.TestCase):
    def test_missing_live_adapter_is_not_run_never_pass(self):
        report = run_prompt_b_evaluation(CASES)
        self.assertEqual(report["status"], "not_run")
        self.assertEqual(report["evidence_level"], "E0")
        self.assertTrue(report["cases"])
        for case in report["cases"]:
            self.assertEqual(case["status"], "not_run")
            self.assertTrue(all(metric["status"] == "not_run" for metric in case["metrics"].values()))

    def test_live_adapter_never_receives_expected_answers(self):
        outputs = {case["manual"]["document_id"]: case["recorded_output"] for case in CASES}
        seen = []

        def adapter(request):
            seen.append(request)
            self.assertNotIn("expected", request)
            self.assertNotIn("recorded_output", request)
            self.assertNotIn("group", request)
            return outputs[request["manual"]["document_id"]]

        report = run_prompt_b_evaluation(CASES, adapter)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(len(seen), len(CASES))
        self.assertEqual(report["run_kind"], "adapter_run")
        self.assertEqual(report["metrics"], recorded_evaluation(CASES)["metrics"])


if __name__ == "__main__":
    unittest.main()
