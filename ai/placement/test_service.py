import copy
import json
import tempfile
import unittest
from pathlib import Path

from ai.placement.service import (
    PlacementAnswerError,
    evaluate_answers,
    load_test,
    public_test,
)


TEST_PATH = Path(__file__).resolve().parents[2] / "content" / "placement-test-v1.json"


class PlacementServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test = load_test(TEST_PATH)
        cls.correct_answers = {
            item["id"]: item["correct_option"] for item in cls.test["items"]
        }

    def load_modified(self, change):
        altered = copy.deepcopy(self.test)
        change(altered)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "placement.json"
            path.write_text(json.dumps(altered), encoding="utf-8")
            return load_test(path)

    def test_public_test_does_not_expose_answers_or_explanations(self):
        exposed = public_test(self.test)

        self.assertEqual(len(exposed["items"]), 12)
        for item in exposed["items"]:
            self.assertNotIn("correct_option", item)
            self.assertNotIn("explanation_es", item)
            self.assertNotIn("target_band", item)
            self.assertNotIn("skill", item)

    def test_all_correct_answers_produce_b2_plus(self):
        result = evaluate_answers(self.test, self.correct_answers)

        self.assertEqual(result.score, 12)
        self.assertEqual(result.level, "B2+")
        self.assertEqual(
            result.score_by_band,
            (("A1", 3, 3), ("A2", 3, 3), ("B1", 3, 3), ("B2", 3, 3)),
        )
        self.assertIn("10-12 aciertos corresponden a B2+", result.explanation_es)

    def test_result_explains_score_and_evidence_by_band(self):
        answers = {
            item["id"]: (
                item["correct_option"]
                if index < 7
                else (item["correct_option"] + 1) % len(item["options"])
            )
            for index, item in enumerate(self.test["items"])
        }

        result = evaluate_answers(self.test, answers)

        self.assertEqual(result.level, "B1")
        self.assertEqual(
            result.score_by_band,
            (("A1", 3, 3), ("A2", 3, 3), ("B1", 1, 3), ("B2", 0, 3)),
        )
        self.assertIn("7 de 12", result.explanation_es)
        self.assertIn("B2 0/3", result.explanation_es)
        self.assertIn("no evalúa comprensión auditiva ni expresión oral", result.explanation_es)

    def test_no_correct_answers_produce_a1(self):
        wrong_answers = {
            item["id"]: (item["correct_option"] + 1) % len(item["options"])
            for item in self.test["items"]
        }

        result = evaluate_answers(self.test, wrong_answers)

        self.assertEqual(result.score, 0)
        self.assertEqual(result.level, "A1")

    def test_incomplete_or_invalid_answers_are_rejected(self):
        incomplete_answers = dict(self.correct_answers)
        incomplete_answers.pop("PT-12")

        with self.assertRaises(PlacementAnswerError):
            evaluate_answers(self.test, incomplete_answers)

        invalid_answers = dict(self.correct_answers)
        invalid_answers["PT-01"] = 99
        with self.assertRaises(PlacementAnswerError):
            evaluate_answers(self.test, invalid_answers)

    def test_scoring_must_cover_every_possible_result_exactly_once(self):
        def missing(test):
            test["scoring"].pop("7-9")

        def overlap(test):
            test["scoring"]["3-6"] = test["scoring"].pop("4-6")

        def malformed(test):
            test["scoring"]["seven-nine"] = test["scoring"].pop("7-9")

        def beyond_total(test):
            test["scoring"]["10-13"] = test["scoring"].pop("10-12")

        for change in (missing, overlap, malformed, beyond_total):
            with self.subTest(change=change.__name__):
                with self.assertRaises(ValueError):
                    self.load_modified(change)

    def test_scoring_rejects_unsupported_or_reversed_levels(self):
        def unsupported(test):
            test["scoring"]["7-9"] = "C1"

        def reversed_levels(test):
            test["scoring"]["4-6"] = "B1"
            test["scoring"]["7-9"] = "A2"

        for change in (unsupported, reversed_levels):
            with self.subTest(change=change.__name__):
                with self.assertRaises(ValueError):
                    self.load_modified(change)

    def test_loader_rejects_incomplete_test_and_boolean_answer_key(self):
        def missing_item(test):
            test["items"].pop()

        def boolean_answer(test):
            test["items"][0]["correct_option"] = True

        for change in (missing_item, boolean_answer):
            with self.subTest(change=change.__name__):
                with self.assertRaises(ValueError):
                    self.load_modified(change)

    def test_questions_must_climb_through_four_three_item_bands(self):
        self.assertEqual(
            [item["target_band"] for item in self.test["items"]],
            ["A1"] * 3 + ["A2"] * 3 + ["B1"] * 3 + ["B2"] * 3,
        )

        def mislabeled_band(test):
            test["items"][3]["target_band"] = "A1"

        def out_of_order(test):
            test["items"][2], test["items"][6] = test["items"][6], test["items"][2]

        for change in (mislabeled_band, out_of_order):
            with self.subTest(change=change.__name__):
                with self.assertRaisesRegex(ValueError, "bloque"):
                    self.load_modified(change)

    def test_question_bank_covers_planned_skills_at_each_band(self):
        skills_by_band = {
            band: {item["skill"] for item in self.test["items"] if item["target_band"] == band}
            for band in ("A1", "A2", "B1", "B2")
        }

        self.assertEqual(skills_by_band["A1"], {"grammar", "vocabulary", "comprehension"})
        self.assertIn("comprehension", skills_by_band["A2"])
        self.assertEqual(skills_by_band["B1"], {"grammar", "vocabulary", "comprehension"})
        self.assertTrue({"grammar", "vocabulary"}.issubset(skills_by_band["B2"]))

    def test_questions_require_supported_skill_explanation_and_distinct_options(self):
        def invalid_skill(test):
            test["items"][0]["skill"] = "listening"

        def malformed_skill(test):
            test["items"][0]["skill"] = []

        def missing_explanation(test):
            test["items"][0]["explanation_es"] = "  "

        def duplicate_options(test):
            first = test["items"][0]["options"][0]
            test["items"][0]["options"][1] = " " + first.upper() + "  "

        for change in (invalid_skill, malformed_skill, missing_explanation, duplicate_options):
            with self.subTest(change=change.__name__):
                with self.assertRaises(ValueError):
                    self.load_modified(change)


if __name__ == "__main__":
    unittest.main()
