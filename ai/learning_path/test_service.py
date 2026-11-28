import unittest
from datetime import date

from ai.learning_path.service import (
    LearningPathError,
    LearnerSnapshot,
    PracticeEvidence,
    build_daily_mission,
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

    def test_rejects_invalid_evidence_and_snapshot(self):
        with self.assertRaises(LearningPathError):
            PracticeEvidence("past simple", "grammar", 4, 3, self.TODAY)
        with self.assertRaises(LearningPathError):
            LearnerSnapshot("C1", 0, ())
        with self.assertRaises(LearningPathError):
            LearnerSnapshot("A1", -1, ())


if __name__ == "__main__":
    unittest.main()
