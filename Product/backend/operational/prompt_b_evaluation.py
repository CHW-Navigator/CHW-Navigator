"""Recorded and opt-in live evaluation support for Prompt B."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
import json
from pathlib import Path
from typing import Any

from .capability_scan import (
    build_capability_scan_request,
    evaluate_candidate_needs,
    manual_digest,
    scan_capability_needs,
)


NOT_RUN_METRIC = {"score": None, "threshold": 1.0, "status": "not_run"}


def _summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Case pass rate plus candidate-level diagnostics; null means unmeasured."""
    evaluated = [row for row in results if row["status"] != "not_run"]
    scored = [row for row in evaluated if row["false_certainty_count"] is not None]
    passed = sum(row["status"] == "pass" for row in evaluated)
    return {
        "case_count": len(results),
        "evaluated_case_count": len(evaluated),
        "passed_case_count": passed if evaluated else None,
        "accuracy": passed / len(evaluated) if evaluated else None,
        "invalid_case_count": len(evaluated) - len(scored) if evaluated else None,
        "false_certainty_scored_case_count": len(scored),
        "false_certainty_count": sum(row["false_certainty_count"] for row in scored) if scored else None,
    }


def _report(results: list[dict[str, Any]], run_kind: str) -> dict[str, Any]:
    not_run = run_kind == "not_run"
    groups = sorted({row["group"] for row in results})
    report = {
        "evidence_level": "E0" if not_run else "E2",
        "run_kind": run_kind,
        "clinical_use_permitted": False,
        "deployment_permitted": False,
        "limitations": [
            "Synthetic evaluator results do not approve clinical use, registry entries or deployment.",
            "Recorded outputs are test data, not live-model quality evidence.",
            "An adapter run needs independently retained model identity, requests, responses and timestamps before it can support a live-model claim.",
        ],
        "status": "not_run" if not_run else (
            "pass" if all(row["status"] == "pass" for row in results) else "fail"
        ),
        "metrics": {
            **_summary(results),
            "groups": {group: _summary([row for row in results if row["group"] == group]) for group in groups},
        },
        "cases": results,
    }
    if not_run:
        report["reason"] = "no live-model adapter supplied"
    return report


def _require_cases(cases: list[dict[str, Any]]) -> None:
    if not cases:
        raise ValueError("Prompt B evaluation cases must be a non-empty array")
    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("Prompt B evaluation case IDs must be unique")
    for case in cases:
        group = case.get("group", "ungrouped")
        if not isinstance(group, str) or not group.strip():
            raise ValueError("Prompt B evaluation group must be a non-empty string")


def load_evaluation_cases(path: Path) -> list[dict[str, Any]]:
    """Load sealed cases and materialize their source-digest placeholders."""
    cases = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(cases, list) or not cases:
        raise ValueError("Prompt B evaluation cases must be a non-empty array")
    _require_cases(cases)
    materialized = deepcopy(cases)
    for case in materialized:
        digest = manual_digest(case["manual"])
        for candidate in case["recorded_output"]["candidates"]:
            if candidate["provenance"].get("source_digest") != "$SOURCE_DIGEST":
                raise ValueError(f"{case.get('id', '<unknown>')} has an unsealed source digest")
            candidate["provenance"]["source_digest"] = digest
    return materialized


def run_prompt_b_evaluation(
    cases: list[dict[str, Any]],
    invoke_model: Callable[[dict[str, Any]], str | dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run live evaluation, or explicitly report that it was not run."""
    _require_cases(cases)
    if invoke_model is None:
        return _report(
            [
                {
                    "id": case["id"],
                    "group": case.get("group", "ungrouped"),
                    "status": "not_run",
                    "false_certainty_count": None,
                    "metrics": {
                        name: dict(NOT_RUN_METRIC)
                        for name in ("precision", "recall", "grounding", "unsupported_inference", "ambiguity")
                    },
                }
                for case in cases
            ],
            "not_run",
        )

    results: list[dict[str, Any]] = []
    for case in cases:
        request = build_capability_scan_request(case["manual"])
        raw = invoke_model(request)
        result = evaluate_candidate_needs(case["manual"], raw, case["expected"])
        results.append({"id": case["id"], "group": case.get("group", "ungrouped"), **result})
    return _report(results, "adapter_run")


def recorded_evaluation(cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate committed outputs without calling a model."""
    _require_cases(cases)
    results = [
        {
            "id": case["id"],
            "group": case.get("group", "ungrouped"),
            **evaluate_candidate_needs(case["manual"], case["recorded_output"], case["expected"]),
        }
        for case in cases
    ]
    return _report(results, "recorded_synthetic_replay")


def invoke_case(
    case: dict[str, Any], invoke_model: Callable[[dict[str, Any]], str | dict[str, Any]]
) -> dict[str, Any]:
    """Direct, importable invocation path used by adapters and tests."""
    return scan_capability_needs(case["manual"], invoke_model)
