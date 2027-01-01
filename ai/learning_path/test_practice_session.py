"""La misión publicada debe tener preguntas suficientes y ser corregible."""

import unittest
from dataclasses import replace
from datetime import date, timedelta

from ai.learning_path.practice import (
    PracticeBankError,
    build_practice_session,
    evaluate_answers,
    load_exercise_bank,
)
from ai.learning_path.service import LearnerSnapshot, PracticeEvidence, record_mission_result


class PracticeSessionTests(unittest.TestCase):
    TODAY = date(2026, 12, 10)

    @classmethod
    def setUpClass(cls):
        cls.bank = load_exercise_bank()

    def evidence(self, topic: str, skill: str, correct: int, total: int):
        return PracticeEvidence(topic, skill, correct, total, self.TODAY)

    def test_activity_id_is_stable_and_distinguishes_public_content(self):
        ids = set()
        for level in ("A1", "A2", "B1", "B2+"):
            profile = LearnerSnapshot(level, 0, ())
            for size in (2, 3):
                mission, activity = build_practice_session(
                    profile, self.TODAY, bank=self.bank, question_count=size
                )
                ids.add(activity.activity_id)
                result = evaluate_answers(mission, {q.question_id: 0 for q in activity.questions},
                                          bank=self.bank, question_count=size)
                self.assertEqual(result.activity_id, activity.activity_id)
        self.assertEqual(len(ids), 8)
        changed = tuple(replace(x, options=x.options[::-1]) for x in self.bank)
        _, updated = build_practice_session(profile, self.TODAY, bank=changed)
        self.assertNotIn(updated.activity_id, ids)

    def test_wallet_exercise_marks_only_past_simple_after_option_rotation(self):
        snapshot = LearnerSnapshot(
            "A2", 0, (self.evidence("past simple", "grammar", 1, 3),)
        )
        mission, activity = build_practice_session(
            snapshot, self.TODAY, bank=self.bank, question_count=4
        )
        wallet = next(q for q in activity.questions if q.question_id == "PAST-A2-04")
        original = next(e for e in self.bank if e.exercise_id == wallet.question_id)
        self.assertIn("yesterday", wallet.question)
        self.assertNotEqual(wallet.options, original.options)

        answers = {q.question_id: 0 for q in activity.questions}
        for option, expected in (("lost", True), ("have lost", False)):
            with self.subTest(option=option):
                answers[wallet.question_id] = wallet.options.index(option)
                result = evaluate_answers(mission, answers, bank=self.bank, question_count=4)
                feedback = next(f for f in result.feedback if f.question_id == wallet.question_id)
                self.assertIs(feedback.correct, expected)
                self.assertEqual(wallet.options[feedback.correct_option], "lost")

    def test_chooses_covered_topic_when_top_priority_has_no_questions(self):
        snapshot = LearnerSnapshot(
            "B1",
            2,
            (
                self.evidence("phrasal verbs", "grammar", 0, 5),
                self.evidence("present perfect", "grammar", 3, 5),
            ),
        )

        mission, activity = build_practice_session(snapshot, self.TODAY, bank=self.bank)

        self.assertEqual(mission.topic, "present perfect")
        self.assertEqual(activity.topic, mission.topic)
        self.assertEqual(len(activity.questions), 3)
        self.assertEqual(len(snapshot.evidence), 2)
        self.assertIn("práctica disponible", mission.reason_es)

    def test_uses_honest_review_when_all_evidence_is_uncovered(self):
        snapshot = LearnerSnapshot(
            "B1", 4, (self.evidence("phrasal verbs", "grammar", 0, 5),)
        )

        mission, activity = build_practice_session(snapshot, self.TODAY, bank=self.bank)

        self.assertEqual(mission.topic, "tu punto de partida")
        self.assertIn("repaso", mission.title_es)
        self.assertNotIn("descubre tu punto de partida", mission.title_es)
        self.assertEqual(len(activity.questions), 3)
        self.assertEqual(snapshot.evidence[0].topic, "phrasal verbs")
        result = evaluate_answers(
            mission,
            {question.question_id: 0 for question in activity.questions},
            bank=self.bank,
        )
        self.assertEqual(result.total_answers, 3)

    def test_counts_only_questions_for_the_same_level_and_requires_full_set(self):
        present = [
            exercise
            for exercise in self.bank
            if exercise.level == "B1" and exercise.topic == "present perfect"
        ]
        reduced_bank = tuple(
            exercise
            for exercise in self.bank
            if not (exercise.level == "B1" and exercise.topic == "present perfect")
        ) + tuple(present[:2])
        snapshot = LearnerSnapshot(
            "B1", 0, (self.evidence("present perfect", "grammar", 0, 4),)
        )

        mission, activity = build_practice_session(
            snapshot, self.TODAY, bank=reduced_bank
        )

        self.assertEqual(mission.topic, "tu punto de partida")
        self.assertEqual(len(activity.questions), 3)

    def test_uses_bank_topic_spelling_without_changing_original_evidence(self):
        unusual_topic = " PAST " + " " * 140 + "SIMPLE "
        snapshot = LearnerSnapshot(
            "A2", 0, (self.evidence(unusual_topic, "grammar", 1, 3),)
        )

        mission, activity = build_practice_session(snapshot, self.TODAY, bank=self.bank)

        self.assertEqual(mission.topic, "past simple")
        self.assertEqual(activity.topic, "past simple")
        self.assertEqual(snapshot.evidence[0].topic, unusual_topic)

    def test_initial_mission_is_available_for_every_supported_level(self):
        for level in ("A1", "A2", "B1", "B2+"):
            with self.subTest(level=level):
                mission, activity = build_practice_session(
                    LearnerSnapshot(level, 0, ()), self.TODAY, bank=self.bank
                )
                self.assertEqual(mission.level, level)
                self.assertEqual(len(activity.questions), 3)

    def test_strong_results_unlock_unseen_topics_until_bank_is_exhausted(self):
        private = {item.exercise_id: item for item in self.bank}
        for level in ("A1", "A2", "B1", "B2+"):
            with self.subTest(level=level):
                snapshot = LearnerSnapshot(level, 0, ())
                topics = list(dict.fromkeys(item.topic for item in self.bank if item.level == level))
                self.assertGreaterEqual(len(topics), 2)
                seen = set()
                for day, expected in enumerate(topics):
                    today = self.TODAY + timedelta(days=day)
                    mission, activity = build_practice_session(snapshot, today, bank=self.bank)
                    self.assertEqual(mission.topic, expected)
                    self.assertEqual(mission.level, level)
                    self.assertEqual(len(snapshot.evidence), day)
                    self.assertEqual(sum(step.minutes for step in mission.steps), mission.minutes)
                    answers = {}
                    for question in activity.questions:
                        self.assertNotIn(question.question_id, seen)
                        seen.add(question.question_id)
                        item = private[question.question_id]
                        self.assertEqual(item.level, level)
                        answers[item.exercise_id] = question.options.index(item.options[item.correct_option])
                    result = evaluate_answers(mission, answers, bank=self.bank)
                    self.assertEqual(result.correct_answers, 3)
                    snapshot = record_mission_result(
                        snapshot, mission, correct_answers=result.correct_answers,
                        total_answers=result.total_answers, completed_at=today,
                    )
                review, _ = build_practice_session(
                    snapshot, self.TODAY + timedelta(days=len(topics)), bank=self.bank
                )
                self.assertIn(review.topic, topics)
                self.assertNotIn("tema nuevo", review.reason_es)

    def test_needs_for_reinforcement_or_spaced_review_take_priority(self):
        for correct, age, expected in (
            (6, 1, "tu punto de partida"),
            (7, 6, "past simple"),
            (10, 7, "tu punto de partida"),
        ):
            with self.subTest(correct=correct, age=age):
                snapshot = LearnerSnapshot("A2", 1, (
                    self.evidence("tu punto de partida", "comprehension", correct - 3, 7),
                    self.evidence("tu punto de partida", "comprehension", 3, 3),
                ))
                mission, _ = build_practice_session(
                    snapshot, self.TODAY + timedelta(days=age), bank=self.bank
                )
                self.assertEqual(mission.topic, expected)

    def test_unseen_topic_must_have_enough_questions_for_the_requested_size(self):
        bank = tuple(item for item in self.bank if item.exercise_id not in {"PAST-A2-03", "PAST-A2-04"})
        snapshot = LearnerSnapshot("A2", 1, (
            self.evidence("tu punto de partida", "comprehension", 3, 3),
        ))
        for count, expected in ((2, "past simple"), (3, "travel vocabulary")):
            with self.subTest(count=count):
                mission, activity = build_practice_session(
                    snapshot, self.TODAY, bank=bank, question_count=count
                )
                self.assertEqual(mission.topic, expected)
                self.assertEqual(len(activity.questions), count)
                if count == 2:
                    self.assertNotIn("tres", mission.steps[1].instruction_es)

    def test_reports_content_gap_instead_of_publishing_unplayable_mission(self):
        incomplete_bank = tuple(
            exercise for exercise in self.bank if exercise.topic == "past simple"
        )

        with self.assertRaisesRegex(PracticeBankError, "misión inicial"):
            build_practice_session(
                LearnerSnapshot("A1", 0, ()),
                self.TODAY,
                bank=incomplete_bank,
            )

    def test_rejects_duplicate_question_ids_in_supplied_bank(self):
        with self.assertRaisesRegex(PracticeBankError, "identificadores"):
            build_practice_session(
                LearnerSnapshot("A1", 0, ()),
                self.TODAY,
                bank=(*self.bank, self.bank[0]),
            )
        with self.assertRaisesRegex(PracticeBankError, "misión inicial"):
            build_practice_session(
                LearnerSnapshot("B1", 0, ()),
                self.TODAY,
                bank=self.bank,
                question_count=5,
            )


if __name__ == "__main__":
    unittest.main()
