import unittest
from datetime import date

from ai.learning_path.service import (
    LearningPathError,
    LearnerSnapshot,
    PracticeEvidence,
    build_daily_mission,
    record_mission_result,
)


class DailyMissionTests(unittest.TestCase):
    TODAY = date(2026, 11, 28)

    def evidence(
        self,
        topic: str,
        skill: str,
        correct: int,
        total: int,
        practiced: date,
    ) -> PracticeEvidence:
        return PracticeEvidence(topic, skill, correct, total, practiced)

    def test_prioritizes_the_topic_with_low_accuracy(self):
        snapshot = LearnerSnapshot(
            estimated_level="A2",
            current_streak_days=2,
            evidence=(
                self.evidence("past simple", "grammar", 1, 5, date(2026, 11, 27)),
                self.evidence("travel vocabulary", "vocabulary", 9, 10, date(2026, 11, 13)),
            ),
        )

        mission = build_daily_mission(snapshot, self.TODAY)

        self.assertEqual(mission.topic, "past simple")
        self.assertEqual(mission.skill, "grammar")
        self.assertEqual(mission.minutes, 7)
        self.assertEqual([step.minutes for step in mission.steps], [1, 4, 2])
        self.assertIn("margen de mejora", mission.reason_es)

    def test_prioritizes_spaced_review_when_accuracy_is_solid(self):
        snapshot = LearnerSnapshot(
            estimated_level="B1",
            current_streak_days=5,
            evidence=(
                self.evidence("conditionals", "grammar", 8, 10, date(2026, 11, 27)),
                self.evidence("work vocabulary", "vocabulary", 9, 10, date(2026, 11, 14)),
            ),
        )

        mission = build_daily_mission(snapshot, self.TODAY)

        self.assertEqual(mission.topic, "work vocabulary")
        self.assertIn("consolidarlo", mission.reason_es)

    def test_aggregates_multiple_records_for_the_same_topic(self):
        snapshot = LearnerSnapshot(
            estimated_level="A2",
            current_streak_days=0,
            evidence=(
                self.evidence("present perfect", "grammar", 1, 2, date(2026, 11, 10)),
                self.evidence(" present perfect ", "grammar", 1, 3, date(2026, 11, 25)),
                self.evidence("food", "vocabulary", 3, 3, date(2026, 11, 1)),
            ),
        )

        mission = build_daily_mission(snapshot, self.TODAY)

        self.assertEqual(mission.topic, "present perfect")
        self.assertIn("2026-11-28:grammar:present-perfect", mission.mission_id)

    def test_returns_a_safe_first_mission_without_evidence(self):
        mission = build_daily_mission(
            LearnerSnapshot("A1", 0, ()),
            self.TODAY,
        )

        self.assertEqual(mission.minutes, 6)
        self.assertEqual(mission.topic, "tu punto de partida")
        self.assertEqual(mission.mission_id, "2026-11-28:start:placement")

    def test_completed_mission_becomes_evidence_for_the_next_recommendation(self):
        snapshot = LearnerSnapshot(
            estimated_level="A2",
            current_streak_days=2,
            evidence=(
                self.evidence("past simple", "grammar", 3, 5, date(2026, 11, 27)),
                self.evidence("travel vocabulary", "vocabulary", 9, 10, date(2026, 11, 14)),
            ),
        )
        first_mission = build_daily_mission(snapshot, self.TODAY)

        updated_snapshot = record_mission_result(
            snapshot,
            first_mission,
            correct_answers=5,
            total_answers=5,
            completed_at=self.TODAY,
        )
        next_mission = build_daily_mission(updated_snapshot, date(2026, 11, 29))

        self.assertEqual(first_mission.topic, "past simple")
        self.assertEqual(len(snapshot.evidence), 2)
        self.assertEqual(len(updated_snapshot.evidence), 3)
        self.assertEqual(updated_snapshot.current_streak_days, 2)
        self.assertEqual(next_mission.topic, "travel vocabulary")

    def test_rejects_results_for_a_different_level_or_invalid_counts(self):
        snapshot = LearnerSnapshot("A2", 0, ())
        wrong_level_mission = build_daily_mission(LearnerSnapshot("B1", 0, ()), self.TODAY)
        valid_mission = build_daily_mission(snapshot, self.TODAY)

        with self.assertRaises(LearningPathError):
            record_mission_result(
                snapshot,
                wrong_level_mission,
                correct_answers=1,
                total_answers=1,
                completed_at=self.TODAY,
            )
        with self.assertRaises(LearningPathError):
            record_mission_result(
                snapshot,
                valid_mission,
                correct_answers=2,
                total_answers=1,
                completed_at=self.TODAY,
            )

    def test_rejects_invalid_evidence_and_snapshot(self):
        with self.assertRaises(LearningPathError):
            PracticeEvidence("past simple", "grammar", 4, 3, self.TODAY)
        with self.assertRaises(LearningPathError):
            LearnerSnapshot("C1", 0, ())
        with self.assertRaises(LearningPathError):
            LearnerSnapshot("A1", -1, ())


if __name__ == "__main__":
    unittest.main()
