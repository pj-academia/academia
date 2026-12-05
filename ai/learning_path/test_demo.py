import io
import json
import unittest
from contextlib import redirect_stdout

from ai.learning_path.demo import main, run_demo


class LearningPathDemoTests(unittest.TestCase):
    def test_demo_shows_a_result_changing_the_next_mission(self):
        report = run_demo()

        self.assertEqual(report.initial_mission.mission.topic, "past simple")
        self.assertEqual(report.initial_mission.result_correct_answers, 5)
        self.assertEqual(report.next_mission.mission.topic, "travel vocabulary")
        self.assertEqual(report.evidence_count_after_completion, 3)

    def test_json_mode_is_machine_readable(self):
        output = io.StringIO()

        with redirect_stdout(output):
            exit_code = main(["--json"])

        payload = json.loads(output.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertEqual(payload["initial_mission"]["mission"]["topic"], "past simple")
        self.assertEqual(payload["next_mission"]["mission"]["topic"], "travel vocabulary")


if __name__ == "__main__":
    unittest.main()
