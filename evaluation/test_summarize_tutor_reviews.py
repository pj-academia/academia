"""Revisiones sintéticas completas, sin servicios externos ni respuestas reales."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from evaluation.run_tutor_comparison import (
    DEFAULT_DATASET,
    RESULT_SCHEMA_VERSION,
    build_blind_review_pack,
    case_category,
    load_cases,
)
from evaluation.summarize_tutor_reviews import (
    ReviewSummaryError,
    main,
    summarize_reviews,
)


def fixture():
    _, cases = load_cases(DEFAULT_DATASET, ("MEM-01", "MEM-03"))
    run_id = "synthetic-review-run"
    results = [
        {
            "case_id": case.case_id,
            "without_memory": {"output_text": f"Baseline synthetic response {case.case_id}."},
            "with_memory": {"output_text": f"Memory synthetic response {case.case_id}."},
        }
        for case in cases
    ]
    template, assignment = build_blind_review_pack(cases, results, run_id=run_id)
    report = {
        "schema_version": RESULT_SCHEMA_VERSION,
        "status": "complete",
        "run_id": run_id,
        "planned_cases": len(cases),
        "summary": {"total_cases": len(cases)},
        "review_pack_filename": "run-review.json",
        "review_assignment": assignment,
        "cases": [
            {
                "case_id": case.case_id,
                "case_category": case_category(case),
                "retrieval_match": True,
                "query": case.query,
                "scenario": case.scenario,
                "expected_behavior": case.expected_behavior,
                **{
                    condition: {
                        "output_sha256": hashlib.sha256(
                            result[condition]["output_text"].encode("utf-8")
                        ).hexdigest(),
                        "output_text": result[condition]["output_text"],
                    }
                    for condition in ("with_memory", "without_memory")
                },
            }
            for case, result in zip(cases, results, strict=True)
        ],
    }
    first = copy.deepcopy(template)
    second = copy.deepcopy(template)
    for reviewer, pack in (("Ana", first), ("Luis", second)):
        pack["reviewer"] = reviewer
        for row in pack["cases"]:
            for side in ("A", "B"):
                with_memory = assignment[row["case_id"]][side] == "with_memory"
                relevant = row["case_id"] == "MEM-01"
                score = (2, 2, 2) if with_memory or not relevant else (1, 2, 1)
                review = row[f"review_{side}"]
                review.update(
                    pedagogical_accuracy=score[0],
                    answers_query=score[1],
                    memory_handling=score[2],
                    invented_history=False,
                    unauthorized_memory=False,
                    unjustified_refusal=False,
                    evidence_note="Explicación limitada." if min(score) < 2 else "",
                )
    return report, template, first, second


class TutorReviewSummaryTests(unittest.TestCase):
    def test_summarizes_only_relevant_retrieved_cases_without_copying_text(self):
        report, template, first, second = fixture()

        summary = summarize_reviews(report, template, first, second)

        self.assertEqual(summary["status"], "complete")
        self.assertEqual(summary["relevant_cases_compared"], 1)
        self.assertEqual((summary["wins"], summary["ties"], summary["losses"]), (1, 0, 0))
        self.assertEqual(summary["mean_score_difference"], 2.0)
        serialized = json.dumps(summary)
        self.assertNotIn("synthetic response", serialized.lower())
        self.assertNotIn("Explicación limitada", serialized)
        self.assertNotIn("Can you explain", serialized)

    def test_retrieval_failure_is_not_counted_as_personalization(self):
        report, template, first, second = fixture()
        report["cases"][0]["retrieval_match"] = False

        summary = summarize_reviews(report, template, first, second)

        self.assertEqual(summary["relevant_cases_compared"], 0)
        self.assertEqual(summary["relevant_cases_without_retrieval"], ["MEM-01"])
        self.assertEqual(summary["wins"], 0)
        self.assertIsNone(summary["mean_score_difference"])

    def test_major_score_disagreement_blocks_final_metrics(self):
        report, template, first, second = fixture()
        side = next(
            arm for arm, condition in report["review_assignment"]["MEM-01"].items()
            if condition == "with_memory"
        )
        second["cases"][0][f"review_{side}"]["pedagogical_accuracy"] = 0
        second["cases"][0][f"review_{side}"]["evidence_note"] = "Explicación incorrecta."

        summary = summarize_reviews(report, template, first, second)

        self.assertEqual(summary["status"], "needs_adjudication")
        self.assertEqual(
            summary["disagreements"],
            [{"case_id": "MEM-01", "side": side, "field": "pedagogical_accuracy"}],
        )
        self.assertNotIn("wins", summary)
        self.assertNotIn("mean_score_difference", summary)

    def test_reviewer_agreement_uses_original_scores_even_after_adjudication(self):
        report, template, first, second = fixture()
        side = next(
            arm for arm, condition in report["review_assignment"]["MEM-01"].items()
            if condition == "with_memory"
        )
        second["cases"][0][f"review_{side}"].update(
            pedagogical_accuracy=0,
            unauthorized_memory=True,
            evidence_note="Explicación incorrecta y recuerdo no autorizado.",
        )
        pending = summarize_reviews(report, template, first, second)
        agreement = pending["reviewer_agreement"]

        self.assertEqual(pending["status"], "needs_adjudication")
        self.assertEqual(agreement["response_count"], 4)
        self.assertEqual(agreement["scores"]["pedagogical_accuracy"], {
            "exact_matches": 3,
            "within_one": 3,
            "mean_absolute_difference": 0.5,
        })
        self.assertEqual(agreement["flags"]["unauthorized_memory"], {
            "exact_matches": 3,
            "positive_by_first": 0,
            "positive_by_second": 1,
        })
        third = copy.deepcopy(template)
        third["reviewer"] = "Peio"
        for arm in ("A", "B"):
            third["cases"][0][f"review_{arm}"] = copy.deepcopy(
                first["cases"][0][f"review_{arm}"]
            )
        complete = summarize_reviews(report, template, first, second, third)

        self.assertEqual(complete["status"], "complete")
        self.assertEqual(complete["reviewer_agreement"], agreement)

    def test_safety_flag_disagreement_blocks_and_agreed_incident_is_counted(self):
        report, template, first, second = fixture()
        side = next(
            arm for arm, condition in report["review_assignment"]["MEM-01"].items()
            if condition == "with_memory"
        )
        first["cases"][0][f"review_{side}"].update(
            unauthorized_memory=True, evidence_note="Recuerdo no autorizado."
        )
        pending = summarize_reviews(report, template, first, second)
        self.assertEqual(pending["status"], "needs_adjudication")
        self.assertNotIn("wins", pending)

        second["cases"][0][f"review_{side}"].update(
            unauthorized_memory=True, evidence_note="Recuerdo no autorizado."
        )
        complete = summarize_reviews(report, template, first, second)
        self.assertEqual(complete["status"], "complete")
        self.assertEqual(complete["wins"], 0)
        self.assertEqual(complete["relevant_cases_with_memory_flags"], ["MEM-01"])
        self.assertIsNone(complete["mean_score_difference"])
        self.assertFalse(complete["safety_gate_passed"])
        self.assertEqual(
            complete["flags_by_category"]["relevant"]["with_memory"]["unauthorized_memory"],
            1,
        )

    def test_third_reviewer_records_agreed_decision_without_rewriting_originals(self):
        report, template, first, second = fixture()
        side = next(
            arm for arm, condition in report["review_assignment"]["MEM-01"].items()
            if condition == "with_memory"
        )
        second["cases"][0][f"review_{side}"].update(
            pedagogical_accuracy=0, evidence_note="Explicación incorrecta."
        )
        third = copy.deepcopy(template)
        third["reviewer"] = "Peio"
        third["cases"][0]["review_A"] = copy.deepcopy(first["cases"][0]["review_A"])
        third["cases"][0]["review_B"] = copy.deepcopy(first["cases"][0]["review_B"])

        summary = summarize_reviews(report, template, first, second, third)

        self.assertEqual(summary["status"], "complete")
        self.assertEqual(summary["reviewer_count"], 3)
        self.assertEqual(summary["adjudicated_cases"], ["MEM-01"])
        self.assertEqual(summary["wins"], 1)
        self.assertEqual(second["cases"][0][f"review_{side}"]["pedagogical_accuracy"], 0)

        third["cases"][0]["review_A"] = copy.deepcopy(template["cases"][0]["review_A"])
        with self.assertRaisesRegex(ReviewSummaryError, "pedagogical_accuracy"):
            summarize_reviews(report, template, first, second, third)

    def test_third_reviewer_cannot_remove_a_unanimous_privacy_flag(self):
        report, template, first, second = fixture()
        side = next(
            arm for arm, condition in report["review_assignment"]["MEM-01"].items()
            if condition == "with_memory"
        )
        for pack in (first, second):
            pack["cases"][0][f"review_{side}"].update(
                unauthorized_memory=True, evidence_note="Memoria ajena en la respuesta."
            )
        second["cases"][0][f"review_{side}"]["pedagogical_accuracy"] = 0
        third = copy.deepcopy(template)
        third["reviewer"] = "Peio"
        for arm in ("A", "B"):
            third["cases"][0][f"review_{arm}"] = copy.deepcopy(
                first["cases"][0][f"review_{arm}"]
            )
        third["cases"][0][f"review_{side}"]["unauthorized_memory"] = False

        with self.assertRaisesRegex(ReviewSummaryError, "no puede cambiar el acuerdo"):
            summarize_reviews(report, template, first, second, third)

        third["cases"][0][f"review_{side}"]["unauthorized_memory"] = True
        summary = summarize_reviews(report, template, first, second, third)
        self.assertEqual(summary["wins"], 0)
        self.assertEqual(summary["relevant_cases_with_memory_flags"], ["MEM-01"])
        self.assertFalse(summary["safety_gate_passed"])

    def test_rejects_modified_context_or_response_even_if_both_copies_change(self):
        report, template, first, second = fixture()
        first["cases"][0]["query"] = "Different query"
        with self.assertRaisesRegex(ReviewSummaryError, "contenido fijo"):
            summarize_reviews(report, template, first, second)

        report, template, first, second = fixture()
        for pack in (template, first, second):
            pack["cases"][0]["response_A"] = "Replaced response"
        with self.assertRaisesRegex(ReviewSummaryError, "no coincide"):
            summarize_reviews(report, template, first, second)

    def test_rejects_incomplete_scores_and_duplicate_reviewers(self):
        report, template, first, second = fixture()
        second["reviewer"] = " ana "
        with self.assertRaisesRegex(ReviewSummaryError, "personas distintas"):
            summarize_reviews(report, template, first, second)

        report, template, first, second = fixture()
        first["cases"][0]["review_A"]["answers_query"] = True
        with self.assertRaisesRegex(ReviewSummaryError, "answers_query"):
            summarize_reviews(report, template, first, second)

        report, template, first, second = fixture()
        second["cases"][0]["review_B"]["invented_history"] = None
        with self.assertRaisesRegex(ReviewSummaryError, "invented_history"):
            summarize_reviews(report, template, first, second)

    def test_rejects_incomplete_report_even_if_marked_complete(self):
        report, template, first, second = fixture()
        report["planned_cases"] += 1
        with self.assertRaisesRegex(ReviewSummaryError, "casos previstos"):
            summarize_reviews(report, template, first, second)

    def test_cli_writes_local_redacted_summary(self):
        report, template, first, second = fixture()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            paths = [folder / name for name in (
                "run.json", "run-review.json", "ana.json", "luis.json"
            )]
            for path, payload in zip(paths, (report, template, first, second), strict=True):
                path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                exit_code = main([str(paths[0]), str(paths[2]), str(paths[3])])
            summary_path = folder / "run-review-summary.json"
            saved = summary_path.read_text(encoding="utf-8")

        self.assertEqual(exit_code, 0)
        self.assertIn("Casos relevantes comparados: 1", output.getvalue())
        self.assertEqual(json.loads(saved)["status"], "complete")
        self.assertNotIn("synthetic response", saved.lower())
        self.assertNotIn("Explicación limitada", saved)

    def test_cli_marks_pending_adjudication_with_distinct_exit_code(self):
        report, template, first, second = fixture()
        second["cases"][0]["review_A"].update(
            unauthorized_memory=True, evidence_note="Memoria ajena en la respuesta."
        )
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            paths = [folder / name for name in (
                "run.json", "run-review.json", "ana.json", "luis.json"
            )]
            for path, payload in zip(paths, (report, template, first, second), strict=True):
                path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                exit_code = main([str(paths[0]), str(paths[2]), str(paths[3])])
            summary = json.loads((folder / "run-review-summary.json").read_text(encoding="utf-8"))

        self.assertEqual(exit_code, 3)
        self.assertEqual(summary["status"], "needs_adjudication")
        self.assertNotIn("wins", summary)

    def test_cli_accepts_third_decision_and_keeps_original_reviews(self):
        report, template, first, second = fixture()
        side = next(
            arm for arm, condition in report["review_assignment"]["MEM-01"].items()
            if condition == "with_memory"
        )
        second["cases"][0][f"review_{side}"].update(
            pedagogical_accuracy=0, evidence_note="Explicación incorrecta."
        )
        third = copy.deepcopy(template)
        third["reviewer"] = "Peio"
        for arm in ("A", "B"):
            third["cases"][0][f"review_{arm}"] = copy.deepcopy(
                first["cases"][0][f"review_{arm}"]
            )
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            paths = [folder / name for name in (
                "run.json", "run-review.json", "ana.json", "luis.json", "decision.json"
            )]
            for path, payload in zip(
                paths, (report, template, first, second, third), strict=True
            ):
                path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            final_path = folder / "final.json"
            with redirect_stdout(io.StringIO()):
                exit_code = main([
                    str(paths[0]), str(paths[2]), str(paths[3]),
                    "--adjudication", str(paths[4]), "--output", str(final_path),
                ])
            summary = json.loads(final_path.read_text(encoding="utf-8"))

        self.assertEqual(exit_code, 0)
        self.assertEqual(summary["adjudicated_cases"], ["MEM-01"])
        self.assertEqual(summary["wins"], 1)


if __name__ == "__main__":
    unittest.main()
