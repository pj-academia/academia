"""Pruebas del protocolo de evaluación didáctica sin consumir créditos."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from ai.tutor import OpenAITutorResponder, TUTOR_PROMPT_VERSION, TutorReply
from evaluation.run_tutor_comparison import DEFAULT_DATASET, load_cases
from evaluation.run_tutor_quality import CATEGORIES, DATASET, HOLDOUT, load_questions, main, run


class TeachingQualityTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name) / "report.json"
        self.cases = load_questions()

    def test_prompts_are_new_and_do_not_contain_the_grading_criteria(self):
        _, memory_cases = load_cases(DEFAULT_DATASET)
        existing = {c.query.casefold() for c in memory_cases}
        self.assertTrue(existing.isdisjoint(row["query"].casefold() for row in self.cases))
        api = Mock()
        api.generate.side_effect = [
            TutorReply(f"test-{n}", f"Respuesta {n}") for n in range(len(self.cases))
        ]
        self.assertEqual(run(self.output, model="test", responder=api), 0)
        report = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "complete")
        self.assertTrue(report["manual_review_required"])
        self.assertEqual(report["dataset_sha256"], hashlib.sha256(DATASET.read_bytes()).hexdigest())
        self.assertEqual(api.generate.call_count, 9)
        for case, call, row in zip(self.cases, api.generate.call_args_list, report["cases"], strict=True):
            request = call.args[0]
            self.assertFalse(request["store"])
            self.assertEqual(request["metadata"]["prompt_version"], TUTOR_PROMPT_VERSION)
            self.assertNotIn(case["criteria_es"], str(request))
            self.assertNotIn(case["id"], str(request))
            self.assertEqual(request["input"][1]["content"], case["query"])
            context = json.loads(request["input"][0]["content"])
            self.assertEqual(context["educational_memory"]["memories"], [])
            self.assertEqual(row["id"], case["id"])
            self.assertEqual(row["output_sha256"], hashlib.sha256(row["output_text"].encode()).hexdigest())

    def test_error_retains_completed_turns_without_recording_exception_contents(self):
        api = Mock()
        api.generate.side_effect = [TutorReply("test", "Texto"), RuntimeError("dato privado")]
        self.assertEqual(run(self.output, model="test", responder=api), 1)
        text = self.output.read_text(encoding="utf-8")
        self.assertNotIn("dato privado", text)
        report = json.loads(text)
        self.assertEqual(report["status"], "interrupted")
        self.assertEqual(len(report["cases"]), 1)
        with self.assertRaises(FileExistsError):
            run(self.output, model="test", responder=api)
        self.assertEqual(api.generate.call_count, 2)

    def test_holdout_is_separate_and_records_only_three_independent_turns(self):
        _, memory_cases = load_cases(DEFAULT_DATASET)
        used = {c.query.strip().casefold() for c in memory_cases}
        used.update(c["query"].strip().casefold() for c in self.cases)
        fresh = load_questions(HOLDOUT)
        self.assertCountEqual([row["category"] for row in fresh], CATEGORIES)
        self.assertTrue(used.isdisjoint(row["query"].strip().casefold() for row in fresh))
        api = Mock()
        api.generate.side_effect = [TutorReply(str(i), "Respuesta") for i in range(3)]
        self.assertEqual(run(self.output, model="test", responder=api, dataset=HOLDOUT), 0)
        report = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertEqual(report["dataset_file"], HOLDOUT.name)
        self.assertEqual(report["planned_cases"], 3)
        self.assertEqual(api.generate.call_count, 3)
        for case, call in zip(fresh, api.generate.call_args_list, strict=True):
            self.assertEqual(call.args[0]["input"][1]["content"], case["query"])
            self.assertNotIn(case["criteria_es"], str(call.args[0]))

    def test_quality_report_distinguishes_api_text_from_published_exercise(self):
        client = Mock()
        text = "Practice: We ___ there.\nReply like this: 1. went"
        client.responses.create.return_value = Mock(
            id="test-response", status="completed", output_text=text, usage=None
        )
        self.assertEqual(run(self.output, model="test", responder=OpenAITutorResponder(client)), 0)
        report = json.loads(self.output.read_text(encoding="utf-8"))
        row = report["cases"][0]
        self.assertTrue(row["format_repaired"])
        self.assertEqual(row["original_text"], text)
        self.assertEqual(row["original_sha256"], hashlib.sha256(text.encode()).hexdigest())
        self.assertNotEqual(row["original_sha256"], row["output_sha256"])
        self.assertEqual(row["output_text"], text.replace("went", "___"))
        self.assertEqual(client.responses.create.call_count, len(self.cases))

    def test_duplicate_prompt_fails_before_network(self):
        dataset = json.loads(DATASET.read_text(encoding="utf-8"))
        dataset["cases"][1]["query"] = dataset["cases"][0]["query"].upper()
        path = self.output.with_name("dataset.json")
        path.write_text(json.dumps(dataset), encoding="utf-8")
        api = Mock()
        with self.assertRaises(ValueError):
            run(self.output, model="test", responder=api, dataset=path)
        api.generate.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_dry_run_does_not_read_credentials_or_call_the_tutor(self):
        with (
            patch("evaluation.run_tutor_quality._load_env_file") as load,
            patch("evaluation.run_tutor_quality.run") as execute,
            patch("builtins.print"),
        ):
            self.assertEqual(main(["--dry-run"]), 0)
            self.assertEqual(main(["--holdout", "--dry-run"]), 0)
            load.assert_not_called()
            execute.assert_not_called()
