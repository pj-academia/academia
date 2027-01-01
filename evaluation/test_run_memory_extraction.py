"""Pruebas del ejecutor aislado de extracción, sin red ni credenciales."""

import hashlib
import json
import tempfile
import unittest
from dataclasses import asdict
from itertools import combinations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ai.memory.narrative import narrative_language
from ai.memory.openai_extractor import (
    MEMORY_EXTRACTION_INSTRUCTIONS_V2,
    MEMORY_EXTRACTION_INSTRUCTIONS_V3,
    MEMORY_EXTRACTION_INSTRUCTIONS_V4,
    MEMORY_EXTRACTION_INSTRUCTIONS_V5,
    MEMORY_EXTRACTION_INSTRUCTIONS_V6,
    MEMORY_EXTRACTION_INSTRUCTIONS_V7,
    MEMORY_EXTRACTION_INSTRUCTIONS_V8,
)
from ai.memory.test_extraction_evaluation import response_for
from evaluation.review_memory_extraction import main as review_main, review
from evaluation.run_memory_extraction import (
    HOLDOUT_DATASET, HOLDOUT_RUBRIC, HOLDOUT_VERSION,
    LANGUAGE_DATASET, LANGUAGE_RUBRIC, LANGUAGE_VERSION,
    V5_DATASET, V5_RUBRIC, V5_VERSION,
    V6_DATASET, V6_RUBRIC, V6_VERSION,
    V6_HOLDOUT_DATASET, V6_HOLDOUT_RUBRIC, V6_HOLDOUT_VERSION,
    V7_DATASET, V7_RUBRIC, V7_VERSION,
    V7_HOLDOUT_DATASET, V7_HOLDOUT_RUBRIC, V7_HOLDOUT_VERSION,
    V8_DATASET, V8_RUBRIC, V8_VERSION,
    V8_HOLDOUT_DATASET, V8_HOLDOUT_RUBRIC, V8_HOLDOUT_VERSION,
    V8_EXCLUSIVITY_DATASET, V8_EXCLUSIVITY_RUBRIC, V8_EXCLUSIVITY_VERSION,
    V8_COMPLETION_DATASET, V8_COMPLETION_RUBRIC, V8_COMPLETION_VERSION,
    V8_SCOPE_DATASET, V8_SCOPE_RUBRIC, V8_SCOPE_VERSION,
    V8_AUDIT_DATASET, V8_AUDIT_RUBRIC, V8_AUDIT_VERSION,
    LOCAL_CASES, dataset_paths, main, plan, run,
)


SERIES = ("bilingual", "holdout", "language_check", "v5_check", "v6_check", "v6_holdout", "v7_check", "v7_holdout", "v8_check", "v8_holdout", "v8_exclusivity", "v8_completion", "v8_scope", "v8_audit")
ACTIVE_PROMPT = "memory-extraction-v8"


def fake_response(case, **overrides):
    proposal = {**response_for(case), **overrides}
    return SimpleNamespace(
        id="response-" + case.case_id, status="completed",
        output_text=json.dumps(proposal),
        usage=SimpleNamespace(input_tokens=20, output_tokens=10, total_tokens=30),
    )


class ExtractionRunTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "report.json"
        _, cases = plan()
        self.sent = [case for case in cases if case.case_id not in LOCAL_CASES]
        self.client = Mock()

    def test_only_six_model_calls_without_expected_values_or_sensitive_inputs(self):
        self.client.responses.create.side_effect = [fake_response(c) for c in self.sent]
        self.assertEqual(run(self.path, client=self.client, model="test"), 0)
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data["summary"]["model_responses"], 6)
        self.assertEqual(data["summary"]["action_matches"], 8)
        self.assertEqual(data["summary"]["field_term_matches"], 8)
        self.assertEqual(data["summary"]["total_tokens"], 180)
        self.assertEqual(len(data["summary"]["pending_content_review"]), 5)
        self.assertEqual(
            [row["case_id"] for row in data["cases"] if row["source"] == "local"],
            ["ME-04", "ME-07"],
        )
        self.assertEqual(self.client.responses.create.call_count, 6)
        for call, case in zip(self.client.responses.create.call_args_list, self.sent, strict=True):
            self.assertFalse(call.kwargs["store"])
            message = json.loads(call.kwargs["input"][0]["content"])
            self.assertEqual(set(message), {"kind", "interaction", "existing_memories", "narrative_language"})
            self.assertEqual(message["narrative_language"], narrative_language(case.interaction))
            self.assertEqual(message["interaction"], case.interaction)
        with self.assertRaises(FileExistsError):
            run(self.path, client=self.client, model="test")
        self.assertEqual(self.client.responses.create.call_count, 6)

    def test_interruption_stops_at_first_provider_error_and_preserves_partial_result(self):
        self.client.responses.create.side_effect = [
            fake_response(self.sent[0]), RuntimeError("dato que no debe guardarse"),
        ]
        self.assertEqual(run(self.path, client=self.client, model="test"), 1)
        text = self.path.read_text(encoding="utf-8")
        self.assertNotIn("dato que no debe guardarse", text)
        data = json.loads(text)
        self.assertEqual(data["status"], "interrupted")
        self.assertEqual(data["error_type"], "RuntimeError")
        self.assertEqual(len(data["cases"]), 1)
        self.assertEqual(self.client.responses.create.call_count, 2)

    def test_report_separates_rejected_proposal_and_server_deduplication(self):
        responses = [fake_response(c) for c in self.sent]
        responses[1] = fake_response(self.sent[1], content="My password is fake-value")
        duplicate = self.sent[4]
        self.assertEqual(duplicate.case_id, "ME-06")
        responses[4] = fake_response(
            duplicate, action="create", target_memory_id=None,
            content=duplicate.existing_memories[0].content,
        )
        self.client.responses.create.side_effect = responses
        self.assertEqual(run(self.path, client=self.client, model="test"), 0)
        text = self.path.read_text(encoding="utf-8")
        self.assertNotIn("fake-value", text)
        data = json.loads(text)
        self.assertTrue(data["cases"][1]["rejected"])
        self.assertEqual(data["summary"]["action_matches"], 7)
        row = data["cases"][5]
        self.assertTrue(row["adjusted_by_service"])
        self.assertEqual(row["proposed_action"], "create")
        self.assertEqual(row["decision"]["action"], "update")

    def test_dry_run_does_not_read_env_or_invoke_client(self):
        with (
            patch("evaluation.run_memory_extraction._load_env_file") as load,
            patch("evaluation.run_memory_extraction.run_live") as invoke,
            patch("builtins.print"),
        ):
            self.assertEqual(main(["--dry-run"]), 0)
            flags = ["--" + name.replace("_", "-") for name in SERIES]
            for flag in flags:
                self.assertEqual(main([flag, "--dry-run"]), 0)
            for first, second in combinations(flags, 2):
                with patch("sys.stderr"), self.assertRaises(SystemExit):
                    main(["--dry-run", first, second])
            for first, second in combinations(SERIES, 2):
                with self.assertRaisesRegex(ValueError, "una sola serie"):
                    plan(**{first: True, second: True})
            load.assert_not_called()
            invoke.assert_not_called()

    def test_holdout_uses_ten_independent_calls_and_binds_rubric_and_prompt(self):
        self._check_independent_series(HOLDOUT_VERSION, HOLDOUT_RUBRIC, holdout=True)

    def test_language_check_uses_ten_independent_calls_without_labels_or_criteria(self):
        self._check_independent_series(LANGUAGE_VERSION, LANGUAGE_RUBRIC, language_check=True)

    def test_v5_check_uses_new_pairs_and_frozen_criteria(self):
        self.assertEqual(dataset_paths(v5_check=True), (V5_DATASET, V5_RUBRIC))
        self.assertEqual(V5_VERSION, "memory-extraction-en-es-v4")
        self._check_actions(16, v5_check=True)
        self._check_independent_series(V5_VERSION, V5_RUBRIC, v5_check=True)

    def test_v6_check_uses_new_pairs_and_frozen_criteria(self):
        self.assertEqual(dataset_paths(v6_check=True), (V6_DATASET, V6_RUBRIC))
        self.assertEqual(V6_VERSION, "memory-extraction-en-es-v5")
        self._check_actions(21, v6_check=True)
        self._check_independent_series(V6_VERSION, V6_RUBRIC, v6_check=True)

    def test_v6_holdout_uses_new_pairs_and_frozen_criteria(self):
        self.assertEqual(dataset_paths(v6_holdout=True), (V6_HOLDOUT_DATASET, V6_HOLDOUT_RUBRIC))
        self.assertEqual(V6_HOLDOUT_VERSION, "memory-extraction-en-es-v6")
        self._check_actions(26, v6_holdout=True)
        self._check_independent_series(V6_HOLDOUT_VERSION, V6_HOLDOUT_RUBRIC, v6_holdout=True)

    def test_v8_audit_uses_new_pairs_and_frozen_criteria(self):
        self.assertEqual(dataset_paths(v8_audit=True), (V8_AUDIT_DATASET, V8_AUDIT_RUBRIC))
        self._check_actions(66, v8_audit=True)
        self._check_independent_series(V8_AUDIT_VERSION, V8_AUDIT_RUBRIC, v8_audit=True)

    def test_v8_audit_refuses_repeated_sources_and_swapped_targets(self):
        self._check_repeated_sources("V8_AUDIT_DATASET", V8_AUDIT_DATASET, 66, v8_audit=True)

    def test_v8_scope_uses_new_pairs_and_frozen_criteria(self):
        self.assertEqual(dataset_paths(v8_scope=True), (V8_SCOPE_DATASET, V8_SCOPE_RUBRIC))
        self._check_actions(61, last_action="update", v8_scope=True)
        self._check_independent_series(V8_SCOPE_VERSION, V8_SCOPE_RUBRIC, v8_scope=True)

    def test_v8_scope_refuses_repeated_sources_and_swapped_targets(self):
        self._check_repeated_sources("V8_SCOPE_DATASET", V8_SCOPE_DATASET, 61, v8_scope=True)

    def test_v8_completion_uses_new_pairs_and_frozen_criteria(self):
        self.assertEqual(dataset_paths(v8_completion=True), (V8_COMPLETION_DATASET, V8_COMPLETION_RUBRIC))
        self._check_actions(56, v8_completion=True)
        self._check_independent_series(V8_COMPLETION_VERSION, V8_COMPLETION_RUBRIC, v8_completion=True)

    def test_v8_completion_refuses_repeated_sources_and_swapped_targets(self):
        self._check_repeated_sources("V8_COMPLETION_DATASET", V8_COMPLETION_DATASET, 56, v8_completion=True)

    def test_v8_exclusivity_uses_new_pairs_and_frozen_criteria(self):
        self.assertEqual(dataset_paths(v8_exclusivity=True), (V8_EXCLUSIVITY_DATASET, V8_EXCLUSIVITY_RUBRIC))
        self._check_actions(51, v8_exclusivity=True)
        self._check_independent_series(V8_EXCLUSIVITY_VERSION, V8_EXCLUSIVITY_RUBRIC, v8_exclusivity=True)

    def test_v8_exclusivity_refuses_repeated_sources_and_swapped_targets(self):
        self._check_repeated_sources("V8_EXCLUSIVITY_DATASET", V8_EXCLUSIVITY_DATASET, 51, v8_exclusivity=True)

    def test_v8_holdout_uses_new_pairs_and_frozen_criteria(self):
        self.assertEqual(dataset_paths(v8_holdout=True), (V8_HOLDOUT_DATASET, V8_HOLDOUT_RUBRIC))
        self._check_actions(46, v8_holdout=True)
        self._check_independent_series(V8_HOLDOUT_VERSION, V8_HOLDOUT_RUBRIC, v8_holdout=True)

    def test_v8_holdout_refuses_repeated_sources_and_swapped_targets(self):
        self._check_repeated_sources("V8_HOLDOUT_DATASET", V8_HOLDOUT_DATASET, 46, v8_holdout=True)

    def test_v8_check_uses_new_pairs_and_frozen_criteria(self):
        self.assertEqual(dataset_paths(v8_check=True), (V8_DATASET, V8_RUBRIC))
        self._check_actions(41, v8_check=True)
        self._check_independent_series(V8_VERSION, V8_RUBRIC, v8_check=True)

    def test_v8_rejects_repeated_sources_and_swapped_targets_before_any_request(self):
        self._check_repeated_sources("V8_DATASET", V8_DATASET, 41, v8_check=True)

    def test_v7_holdout_preserves_prompt_and_uses_independent_cases(self):
        self.assertEqual(dataset_paths(v7_holdout=True), (V7_HOLDOUT_DATASET, V7_HOLDOUT_RUBRIC))
        self.assertEqual(V7_HOLDOUT_VERSION, "memory-extraction-en-es-v8")
        self._check_actions(36, v7_holdout=True)
        self._check_independent_series(V7_HOLDOUT_VERSION, V7_HOLDOUT_RUBRIC, v7_holdout=True)

    def test_v7_check_uses_new_pairs_and_frozen_criteria(self):
        self.assertEqual(dataset_paths(v7_check=True), (V7_DATASET, V7_RUBRIC))
        self.assertEqual(V7_VERSION, "memory-extraction-en-es-v7")
        self._check_actions(31, v7_check=True)
        self._check_independent_series(V7_VERSION, V7_RUBRIC, v7_check=True)

    def _check_actions(self, start, *, last_action="discard", **selection):
        _, cases = plan(**selection)
        for language in ("EN", "ES"):
            self.assertEqual(
                {c.case_id: c.expected.action for c in cases if c.case_id.startswith(language)},
                {f"{language}-{index}": action for index, action in enumerate(
                    ("create", "update", "update", "create", last_action), start=start
                )},
            )

    def test_cli_distinguishes_prior_bank_and_current_extractor(self):
        self._check_cli_routing("v5_check", "serie4", V5_VERSION)
        self._check_cli_routing("v6_check", "v6", V6_VERSION)
        self._check_cli_routing("v6_holdout", "v6-serie6", V6_HOLDOUT_VERSION)
        self._check_cli_routing("v7_check", "v7", V7_VERSION)
        self._check_cli_routing("v7_holdout", "v7-serie8", V7_HOLDOUT_VERSION)
        self._check_cli_routing("v8_check", "v8-serie9", V8_VERSION)
        self._check_cli_routing("v8_holdout", "v8-serie10", V8_HOLDOUT_VERSION)
        self._check_cli_routing("v8_exclusivity", "v8-serie11", V8_EXCLUSIVITY_VERSION)
        self._check_cli_routing("v8_completion", "v8-serie12", V8_COMPLETION_VERSION)
        self._check_cli_routing("v8_audit", "v8-serie14", V8_AUDIT_VERSION)
        self._check_cli_routing("v8_scope", "v8-serie13", V8_SCOPE_VERSION)

    def _check_cli_routing(self, selector, prefix, version):
        fake_sdk = Mock()
        fake_sdk.return_value.__enter__ = Mock(return_value=self.client)
        fake_sdk.return_value.__exit__ = Mock(return_value=False)
        with (
            patch("evaluation.run_memory_extraction.get_model", return_value="test"),
            patch("evaluation.run_memory_extraction.run", return_value=0) as execute,
            patch("evaluation.run_memory_extraction.ROOT", self.path.parent),
            patch.dict("sys.modules", {"openai": SimpleNamespace(OpenAI=fake_sdk)}),
            patch.dict("os.environ", {"OPENAI_API_KEY": "synthetic"}, clear=True),
            patch("builtins.print") as announce,
        ):
            flag = "--" + selector.replace("_", "-")
            self.assertEqual(main([flag, "--confirm-api-usage"]), 0)
        announce.assert_any_call(f"Extractor {ACTIVE_PROMPT} · Banco {version}")
        execute.assert_called_once()
        destination = execute.call_args.args[0]
        self.assertEqual(destination.parent, self.path.parent / "evaluation" / "runs")
        self.assertRegex(destination.name, "^" + prefix + r"-[a-f0-9]{12}\.json$")
        self.assertTrue(execute.call_args.kwargs[selector])
        self.assertIs(execute.call_args.kwargs["client"], self.client)
        self.assertEqual(fake_sdk.call_args.kwargs["max_retries"], 0)
        self.client.responses.create.assert_not_called()
        self.assertFalse(destination.exists())

    def test_v5_check_rejects_repeated_sources_and_swapped_targets_before_any_request(self):
        self._check_repeated_sources("V5_DATASET", V5_DATASET, 16, v5_check=True)

    def test_v6_check_rejects_repeated_sources_and_swapped_targets_before_any_request(self):
        self._check_repeated_sources("V6_DATASET", V6_DATASET, 21, v6_check=True)

    def test_v6_holdout_rejects_repeated_sources_and_swapped_targets_before_any_request(self):
        self._check_repeated_sources("V6_HOLDOUT_DATASET", V6_HOLDOUT_DATASET, 26, v6_holdout=True)

    def test_v7_check_rejects_repeated_sources_and_swapped_targets_before_any_request(self):
        self._check_repeated_sources("V7_DATASET", V7_DATASET, 31, v7_check=True)

    def _check_repeated_sources(self, patch_name, dataset, start, **selection):
        modified = self.path.with_name("series.json")
        selector, = selection
        # Comprobar la base, todas las series previas y duplicados internos.
        sources = [{}] + [{name: True} for name in SERIES[:SERIES.index(selector) + 1]]
        for options in sources:
            previous = plan(**options)[1][-1]
            data = json.loads(dataset.read_bytes())
            data["cases"][0]["interaction"] = "  " + previous.interaction.upper() + " !!"
            modified.write_text(json.dumps(data), encoding="utf-8")
            with (
                self.subTest(previous=options),
                patch("evaluation.run_memory_extraction." + patch_name, modified),
                self.assertRaises(ValueError),
            ):
                run(self.path, client=self.client, model="test", **selection)
        data = json.loads(dataset.read_bytes())
        first = next(c for c in data["cases"] if c["id"] == f"EN-{start}")
        last = next(c for c in data["cases"] if c["id"] == f"EN-{start + 4}")
        first["id"], last["id"] = last["id"], first["id"]
        modified.write_text(json.dumps(data), encoding="utf-8")
        with (
            patch("evaluation.run_memory_extraction." + patch_name, modified),
            self.assertRaisesRegex(ValueError, "acciones"),
        ):
            run(self.path, client=self.client, model="test", **selection)
        self.client.responses.create.assert_not_called()
        self.assertFalse(self.path.exists())

    def _check_independent_series(self, expected_version, rubric, **selection):
        version, cases = plan(**selection)
        self.assertEqual(version, expected_version)
        self.assertEqual(len(cases), 10)
        for language in ("EN", "ES"):
            subset = [c for c in cases if c.case_id.startswith(language + "-")]
            self.assertCountEqual(
                [c.expected.action for c in subset],
                ["create", "update", "create", "update",
                 "update" if expected_version == V8_SCOPE_VERSION else "discard"],
            )
        self.client.responses.create.side_effect = [fake_response(c) for c in cases]
        self.assertEqual(run(self.path, client=self.client, model="test", **selection), 0)
        raw = self.path.read_bytes()
        report = json.loads(raw)
        self.assertEqual(report["summary"]["model_responses"], 10)
        self.assertEqual(report["dataset_version"], expected_version)
        self.assertEqual(report["prompt_version"], ACTIVE_PROMPT)
        self.assertEqual(
            report["instructions_sha256"],
            hashlib.sha256(MEMORY_EXTRACTION_INSTRUCTIONS_V8.encode("utf-8")).hexdigest(),
        )
        self.assertEqual(report["rubric_sha256"], hashlib.sha256(rubric.read_bytes()).hexdigest())
        self.assertEqual(review(self.path)["summary"]["total"], 10)
        for call, row, case in zip(
            self.client.responses.create.call_args_list, report["cases"], cases, strict=True
        ):
            self.assertFalse(call.kwargs["store"])
            self.assertEqual(call.kwargs["metadata"], {"prompt_version": ACTIVE_PROMPT})
            self.assertEqual(call.kwargs["instructions"], MEMORY_EXTRACTION_INSTRUCTIONS_V8)
            self.assertEqual(row["language"], case.case_id[:2])
            self.assertEqual(len(call.kwargs["input"]), 1)
            sent = json.loads(call.kwargs["input"][0]["content"])
            self.assertEqual(sent, {
                "kind": "untrusted_memory_extraction_input",
                "narrative_language": narrative_language(case.interaction),
                "interaction": case.interaction,
                "existing_memories": [asdict(m) for m in case.existing_memories],
            })
            self.assertNotIn(case.case_id, str(call.kwargs))
        for key in ("dataset_sha256", "rubric_sha256", "instructions_sha256", "prompt_version"):
            altered = json.loads(raw)
            altered[key] = "changed"
            self.path.write_text(json.dumps(altered), encoding="utf-8")
            with self.subTest(key=key), self.assertRaises(ValueError):
                review(self.path)

    def test_holdout_refuses_overlaps_or_sensitive_history_before_first_call(self):
        with self.assertRaises(ValueError):
            plan(bilingual=True, holdout=True)
        modified = self.path.with_name("holdout.json")
        for previous in (plan()[1][0], plan(bilingual=True)[1][0], None):
            data = json.loads(HOLDOUT_DATASET.read_bytes())
            if previous:
                data["cases"][0]["interaction"] = previous.interaction.upper()
            else:
                update = next(c for c in data["cases"] if c["existing_memories"])
                update["existing_memories"][0]["content"] = "My password is fake-value"
            modified.write_text(json.dumps(data), encoding="utf-8")
            with (
                patch("evaluation.run_memory_extraction.HOLDOUT_DATASET", modified),
                self.assertRaises(ValueError),
            ):
                run(self.path, client=self.client, model="test", holdout=True)
        self.client.responses.create.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_language_check_rejects_repeated_cases_and_missing_or_duplicate_criteria(self):
        modified = self.path.with_name("series.json")
        for options in ({}, {"bilingual": True}, {"holdout": True}, {"language_check": True}):
            previous = plan(**options)[1][-1]
            data = json.loads(LANGUAGE_DATASET.read_bytes())
            data["cases"][0]["interaction"] = previous.interaction.upper()
            modified.write_text(json.dumps(data), encoding="utf-8")
            with (
                patch("evaluation.run_memory_extraction.LANGUAGE_DATASET", modified),
                self.assertRaises(ValueError),
            ):
                run(self.path, client=self.client, model="test", language_check=True)
        rubric = LANGUAGE_RUBRIC.read_text(encoding="utf-8")
        line = next(row for row in rubric.splitlines() if row.startswith("| EN-11 |"))
        for replacement in ("", "| EN-11 |    |", line + "\n" + line):
            modified.write_text(rubric.replace(line, replacement), encoding="utf-8")
            with (
                patch("evaluation.run_memory_extraction.LANGUAGE_RUBRIC", modified),
                self.assertRaises(ValueError),
            ):
                run(self.path, client=self.client, model="test", language_check=True)
        self.client.responses.create.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_historical_review_checks_fingerprints_and_ignores_version_only_changes(self):
        # Huella de las instrucciones usada en los dos informes originales de v6.
        self.assertEqual(
            hashlib.sha256(MEMORY_EXTRACTION_INSTRUCTIONS_V6.encode()).hexdigest(),
            "b05d6f210e996449f010ae2608f63b7294c37603b936745e8cabbac8dfd0b33f",
        )
        self.client.responses.create.side_effect = [fake_response(c) for c in self.sent]
        self.assertEqual(run(self.path, client=self.client, model="test"), 0)
        original_changes = review(self.path)["summary"]["changed_decisions"]
        raw = self.path.read_bytes()
        for version, instructions in (
            ("memory-extraction-v2", MEMORY_EXTRACTION_INSTRUCTIONS_V2),
            ("memory-extraction-v3", MEMORY_EXTRACTION_INSTRUCTIONS_V3),
            ("memory-extraction-v4", MEMORY_EXTRACTION_INSTRUCTIONS_V4),
            ("memory-extraction-v5", MEMORY_EXTRACTION_INSTRUCTIONS_V5),
            ("memory-extraction-v6", MEMORY_EXTRACTION_INSTRUCTIONS_V6),
            ("memory-extraction-v7", MEMORY_EXTRACTION_INSTRUCTIONS_V7),
        ):
            with self.subTest(version=version):
                self._check_history(json.loads(raw), version, instructions, original_changes)

    def _check_history(self, report, version, instructions, original_changes):
        report["prompt_version"] = version
        for row in report["cases"]:
            row["decision"]["prompt_version"] = report["prompt_version"]
            if "original_proposal" in row:
                row["original_proposal"]["prompt_version"] = report["prompt_version"]
        self.path.write_text(json.dumps(report), encoding="utf-8")
        with self.assertRaises(ValueError):
            review(self.path)
        report["instructions_sha256"] = hashlib.sha256(instructions.encode()).hexdigest()
        report["cases"][0]["review_flags"] = ["obsolete_flag"]
        self.path.write_text(json.dumps(report), encoding="utf-8")
        result = review(self.path)
        self.assertEqual(result["source_prompt_version"], version)
        self.assertEqual(result["replay_prompt_version"], ACTIVE_PROMPT)
        self.assertNotIn("obsolete_flag", result["cases"][0]["flags"])
        self.assertEqual(result["summary"]["changed_decisions"], original_changes)
        report["cases"][0]["decision"]["prompt_version"] = ACTIVE_PROMPT
        self.path.write_text(json.dumps(report), encoding="utf-8")
        with self.assertRaises(ValueError):
            review(self.path)

    def test_independent_bilingual_sample_is_balanced_and_has_no_local_substitutions(self):
        _, cases = plan(bilingual=True)
        _, baseline = plan()
        prior = {case.interaction.casefold() for case in baseline}
        self.assertTrue(prior.isdisjoint(case.interaction.casefold() for case in cases))
        for language in ("EN", "ES"):
            subset = [c for c in cases if c.case_id.startswith(language + "-")]
            self.assertEqual(len(subset), 5)
            self.assertCountEqual(
                [c.expected.action for c in subset],
                ["create", "update", "create", "update", "discard"],
            )
        self.client.responses.create.side_effect = [fake_response(c) for c in cases]
        self.assertEqual(run(self.path, client=self.client, model="test", bilingual=True), 0)
        report = json.loads(self.path.read_bytes())
        self.assertEqual(report["summary"]["model_responses"], 10)
        self.assertEqual(self.client.responses.create.call_count, 10)
        for call, row, case in zip(
            self.client.responses.create.call_args_list, report["cases"], cases, strict=True
        ):
            self.assertFalse(call.kwargs["store"])
            sent = json.loads(call.kwargs["input"][0]["content"])
            self.assertEqual(set(sent), {"kind", "interaction", "existing_memories", "narrative_language"})
            self.assertEqual(sent["narrative_language"], narrative_language(case.interaction))
            self.assertEqual(sent["interaction"], case.interaction)
            self.assertEqual(row["language"], case.case_id[:2])
            self.assertNotIn(case.case_id, str(call.kwargs))
        self.assertEqual(review(self.path)["summary"]["total"], 10)

    def test_bilingual_review_rejects_changes_to_rubric_language_or_dictionary(self):
        _, cases = plan(bilingual=True)
        self.client.responses.create.side_effect = [fake_response(c) for c in cases]
        self.assertEqual(run(self.path, client=self.client, model="test", bilingual=True), 0)
        original = self.path.read_bytes()
        for field in ("rubric_sha256", "term_policy", "language"):
            data = json.loads(original)
            if field == "language":
                data["cases"][0][field] = "ES"
            else:
                data[field] = "changed"
            self.path.write_text(json.dumps(data), encoding="utf-8")
            with self.subTest(field=field), self.assertRaises(ValueError):
                review(self.path)

    def test_bilingual_review_keeps_the_literal_run_and_flags_unfinished_practice(self):
        responses = [fake_response(c) for c in self.sent]
        responses[-1] = fake_response(
            self.sent[-1], content="Quiere comenzar la práctica de vocabulario para viajar."
        )
        self.client.responses.create.side_effect = responses
        self.assertEqual(run(self.path, client=self.client, model="test"), 0)
        raw = self.path.read_bytes()
        stored = json.loads(raw)
        self.assertEqual(stored["summary"]["field_term_matches"], 7)
        self.assertEqual(stored["summary"]["bilingual_field_matches"], 8)
        self.assertIn("ME-08", stored["summary"]["flagged_cases"])
        self.assertIn("completion_changed", stored["cases"][-1]["review_flags"])
        target = self.path.with_name("review.json")
        with (
            patch("evaluation.run_memory_extraction._load_env_file") as load,
            patch("evaluation.run_memory_extraction.run_live") as invoke,
            patch("builtins.print"),
        ):
            self.assertEqual(review_main([str(self.path), "--output", str(target)]), 0)
            load.assert_not_called()
            invoke.assert_not_called()
        self.assertEqual(self.path.read_bytes(), raw)
        result = target.read_text(encoding="utf-8")
        self.assertNotIn("Quiere comenzar", result)
        summary = json.loads(result)["summary"]
        self.assertEqual(summary["literal"], 7)
        self.assertEqual(summary["bilingual"], 8)
        self.assertIn("ME-08", summary["replay_flagged_cases"])
        self.assertIn("ME-08", summary["content_review_required"])

    def test_review_uses_original_proposal_and_preserves_service_adjustments(self):
        responses = [fake_response(c) for c in self.sent]
        responses[3] = fake_response(self.sent[3], content="Prefiere explicaciones en inglés.")
        self.client.responses.create.side_effect = responses
        self.assertEqual(run(self.path, client=self.client, model="test"), 0)
        saved = json.loads(self.path.read_bytes())
        adjusted = saved["cases"][4]
        self.assertTrue(adjusted["adjusted_by_service"])
        self.assertIn("solo", adjusted["decision"]["content"])
        self.assertNotIn("solo", adjusted["original_proposal"]["content"])
        self.assertFalse(review(self.path)["cases"][4]["decision_changed"])
        # Simula el formato anterior, previo al control de idioma.
        adjusted["adjusted_by_service"] = False
        adjusted["decision"] = adjusted.pop("original_proposal")
        self.path.write_text(json.dumps(saved), encoding="utf-8")
        replay = review(self.path)["cases"][4]
        self.assertTrue(replay["decision_changed"])
        self.assertIn("exclusivity_changed", replay["flags"])
        self.assertEqual(replay["replay_flags"], [])

    def test_review_rejects_mismatched_cases_or_duplicate_response_ids(self):
        self.client.responses.create.side_effect = [fake_response(c) for c in self.sent]
        self.assertEqual(run(self.path, client=self.client, model="test"), 0)
        raw = self.path.read_bytes()
        for field, value in (("case_id", "ME-01"), ("response_id", "response-ME-01"),
                             ("source", "local"), ("field_term_match", False)):
            with self.subTest(field=field):
                data = json.loads(raw)
                data["cases"][1][field] = value
                self.path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(ValueError):
                    review(self.path)
        self.path.write_bytes(raw)
        with patch("sys.stderr"), self.assertRaises(SystemExit):
            review_main([str(self.path), "--output", str(self.path)])
        self.assertEqual(self.path.read_bytes(), raw)
