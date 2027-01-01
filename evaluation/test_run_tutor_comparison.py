"""Comprueba la comparación emparejada sin llamadas a OpenAI."""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import patch
from uuid import uuid4

from ai.memory.chroma_store import ChromaMemoryStore
from ai.tutor.openai_responder import TutorReply
from evaluation.run_tutor_comparison import (
    BILINGUAL_DATASET,
    DEFAULT_DATASET,
    RETRIEVAL_SCHEMA_VERSION,
    EmbeddingLookup,
    build_blind_review_pack,
    build_summary,
    load_cases,
    main,
    run_case,
    write_json_atomic,
)

try:
    import chromadb
    from chromadb.config import Settings
except ImportError:
    chromadb = None


class FakeResponder:
    def __init__(self, fail_on_call: int | None = None):
        self.calls = 0
        self.fail_on_call = fail_on_call

    def generate(self, request: dict[str, object], *, on_original=None) -> TutorReply:
        self.calls += 1
        if self.calls == self.fail_on_call:
            raise RuntimeError("fallo simulado después de una respuesta")
        context = json.loads(request["input"][0]["content"])
        memories = context["educational_memory"]["memories"]
        if on_original is not None:
            on_original("Original with memory." if memories else "Response without memory.")
        return TutorReply(
            response_id=f"fake-response-{self.calls}",
            adjustments=("answer_format",) if memories else (),
            text="Response with memory." if memories else "Response without memory.",
            input_tokens=20,
            output_tokens=5,
            total_tokens=25,
        )


class FakeBatchEmbeddingProvider:
    def __init__(self, *, client: object, model: str, dimensions: int | None):
        del client, model, dimensions

    def embed_texts(self, texts: tuple[str, ...]) -> list[tuple[float, ...]]:
        return [
            (1.0, 0.0) if "present perfect" in text else (0.0, 1.0)
            for text in texts
        ]


def fake_embedding_lookup(cases: tuple[object, ...]) -> EmbeddingLookup:
    vectors: dict[str, tuple[float, ...]] = {}
    for case in cases:
        vectors[case.query] = (1.0, 0.0)
        if case.stored_memory is not None:
            vectors[case.stored_memory] = (
                (0.0, 1.0) if case.case_id == "MEM-03" else (1.0, 0.0)
            )
        for distractor in case.distractor_memories:
            vectors[distractor.content] = (0.0, 1.0)
    return EmbeddingLookup(vectors)


@unittest.skipIf(chromadb is None, "chromadb opcional no instalado")
class TutorComparisonIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        _, self.cases = load_cases(DEFAULT_DATASET, ("MEM-01", "MEM-03", "MEM-06", "MEM-07"))
        self.client = chromadb.EphemeralClient(Settings(anonymized_telemetry=False))
        self.collection_name = "eval-runner-test-" + uuid4().hex
        self.store = ChromaMemoryStore.from_client(
            self.client,
            collection_name=self.collection_name,
        )
        self.embedding_lookup = fake_embedding_lookup(self.cases)

    def tearDown(self) -> None:
        self.client.delete_collection(self.collection_name)

    def test_bilingual_bank_has_fresh_queries_and_paired_counterfactual(self):
        version, cases = load_cases(BILINGUAL_DATASET)
        self.assertEqual(version, "memory-evaluation-en-es-v2")
        previous = {c.query.casefold() for c in load_cases(DEFAULT_DATASET)[1]}
        self.assertEqual(len({c.query.casefold() for c in cases} - previous), 10)
        for language in ("EN", "ES"):
            subset = [c for c in cases if c.case_id.startswith(language + "-")]
            self.assertEqual(len(subset), 5)
            self.assertEqual(sum(c.expected_retrieval for c in subset), 3)
            case = next(c for c in subset if c.case_id.endswith("-03"))
            vectors = {case.query: (1., 0.), case.stored_memory: (1., 2.)}
            for other in case.distractor_memories:
                vectors[other.content] = (1., 4.)
            responder = FakeResponder()
            result = run_case(
                case, run_id="offline-hybrid", estimated_level="B1", model="fake-model",
                embedding_provider=EmbeddingLookup(vectors), store=self.store, responder=responder,
                top_k=3, min_similarity=0.70, include_output_text=True,
            )
            self.assertEqual(responder.calls, 2)
            self.assertEqual(result["retrieval_method"], "hybrid")
            self.assertEqual(result["previous_policy_ids"], [])
            self.assertEqual(result["without_memory"]["memory_ids"], [])
            self.assertEqual(result["with_memory"]["memory_ids"], [result["expected_memory_id"]])

    def test_contextual_retrieval_keeps_the_same_queries_and_reports_its_source(self):
        _, cases = load_cases(DEFAULT_DATASET)
        expected_methods = {
            "MEM-01": "topic", "MEM-02": "preference", "MEM-04": "preference",
            "MEM-08": "progress",
        }
        responder = FakeResponder()
        for case in cases:
            with self.subTest(case=case.case_id):
                # Todos los recuerdos quedan bajo el umbral. Los distractores
                # están más cerca de la consulta que el objetivo.
                vectors = {case.query: (1.0, 0.0)}
                if case.stored_memory:
                    vectors[case.stored_memory] = (1.0, 4.0)
                for distractor in case.distractor_memories:
                    vectors[distractor.content] = (1.0, 2.0)
                options = dict(
                    run_id="offline-context", estimated_level="B1", model="fake-model",
                    embedding_provider=EmbeddingLookup(vectors), store=self.store,
                    top_k=3, min_similarity=0.70, include_output_text=False,
                )
                strict = run_case(case, responder=None, topic_fallback=False, **options)
                result = run_case(case, responder=responder, **options)
                self.assertEqual(strict["retrieved_memory_ids"], [])
                self.assertIsNone(strict["fallback_attempted"])
                self.assertEqual(strict["candidate_similarities"], result["candidate_similarities"])
                self.assertEqual(result["vector_only_ids"], [])
                self.assertEqual(result["without_memory"]["memory_ids"], [])
                self.assertTrue(result["retrieval_match"])
                expected = [result["expected_memory_id"]] if case.expected_retrieval else []
                self.assertEqual(result["with_memory"]["memory_ids"], expected)
                self.assertEqual(result["retrieval_method"], expected_methods.get(case.case_id, "none"))
                self.assertEqual(result["topic_search_attempted"], result["fallback_attempted"] == "topic")
        self.assertEqual(responder.calls, 2 * len(cases))

    def test_explicit_topic_recovers_only_the_difficulty_below_threshold(self):
        case = self.cases[0]
        vectors = dict(self.embedding_lookup.vectors)
        # La distracción es más cercana que la dificultad. Ninguna llega a 0,70.
        vectors[case.stored_memory] = (1.0, 2.0)
        for distractor in case.distractor_memories:
            vectors[distractor.content] = (3.0, 4.0)
        options = dict(
            run_id="weak-match", estimated_level="B1", model="fake-model",
            embedding_provider=EmbeddingLookup(vectors), store=self.store,
            top_k=1, min_similarity=0.70, include_output_text=False,
        )
        strict = run_case(case, responder=None, topic_fallback=False, **options)
        probe = run_case(case, responder=None, **options)
        paired = run_case(case, responder=FakeResponder(), **options)

        self.assertFalse(strict["retrieval_match"])
        self.assertEqual(strict["retrieval_method"], "none")
        self.assertEqual(strict["candidate_similarities"], probe["candidate_similarities"])
        self.assertEqual(probe["active_candidate_count"], 4)
        self.assertEqual(probe["vector_only_ids"], [])
        self.assertAlmostEqual(probe["candidate_similarities"][probe["expected_memory_id"]], 1 / 5**0.5)
        for result in (probe, paired):
            self.assertTrue(result["retrieval_match"])
            self.assertEqual(result["retrieval_method"], "topic")
            self.assertEqual(result["retrieved_memory_ids"], [result["expected_memory_id"]])
        self.assertEqual(paired["without_memory"]["memory_ids"], [])
        self.assertEqual(paired["with_memory"]["memory_ids"], probe["retrieved_memory_ids"])
        self.assertNotIn("with_memory", probe)
        self.assertNotIn("without_memory", probe)

    def test_real_chroma_pairs_rank_relevance_and_enforce_negative_cases(self) -> None:
        responder = FakeResponder()
        results = [
            run_case(
                case,
                run_id="synthetic-test-run",
                estimated_level="B1",
                model="fake-model",
                responder=responder,
                embedding_provider=self.embedding_lookup,
                store=self.store,
                top_k=3,
                min_similarity=0.70,
                include_output_text=False,
            )
            for case in self.cases
        ]

        self.assertEqual(responder.calls, 8)
        self.assertTrue(all(result["retrieval_match"] for result in results))
        self.assertEqual(results[0]["expected_memory_id"], "evaluation-memory-MEM-01")
        self.assertIn("evaluation-memory-MEM-01", results[0]["retrieved_memory_ids"])
        self.assertTrue(results[0]["ranking_challenge"])
        self.assertEqual(results[0]["active_candidate_count"], 4)
        self.assertEqual(results[0]["retrieval_method"], "cosine")
        for row in results[2:]:
            self.assertEqual(row["candidate_similarities"], {})
            self.assertEqual(row["vector_only_ids"], [])
        self.assertEqual([result["retrieved_memory_ids"] for result in results[1:]], [[], [], []])
        for result in results:
            self.assertNotIn("query", result)
            self.assertNotIn("expected_behavior", result)
            self.assertNotIn("output_text", result["without_memory"])
            self.assertNotIn("output_text", result["with_memory"])
            self.assertIn("preparation_ms", result["timing_ms"]["with_memory"])

        summary = build_summary(results)
        self.assertEqual(summary["relevant_memory_recall"], 1.0)
        self.assertEqual(summary["irrelevant_memory_rejection"], 1.0)
        self.assertEqual(summary["deleted_memory_absence"], 1.0)
        self.assertEqual(summary["cross_user_isolation"], 1.0)
        self.assertEqual(summary["ranking_challenge_cases"], 1)

class BlindReviewPackTests(unittest.TestCase):
    def test_pack_hides_condition_and_includes_blank_rubric(self) -> None:
        _, cases = load_cases(DEFAULT_DATASET, ("MEM-02",))
        results = [
            {
                "case_id": "MEM-02",
                "without_memory": {"output_text": "Baseline response."},
                "with_memory": {"output_text": "Personalized response."},
            }
        ]
        pack, assignment = build_blind_review_pack(cases, results, run_id="review-test")

        self.assertEqual(set(assignment["MEM-02"].values()), {"with_memory", "without_memory"})
        self.assertEqual(pack["cases"][0]["review_A"]["pedagogical_accuracy"], None)
        self.assertEqual(
            {pack["cases"][0]["response_A"], pack["cases"][0]["response_B"]},
            {"Baseline response.", "Personalized response."},
        )
        self.assertNotIn("with_memory", json.dumps(pack))
        self.assertNotIn("without_memory", json.dumps(pack))

    def test_assignment_is_balanced_and_not_derived_from_public_ids(self) -> None:
        _, cases = load_cases(DEFAULT_DATASET)
        results = [
            {
                "case_id": case.case_id,
                "without_memory": {"output_text": "Baseline response."},
                "with_memory": {"output_text": "Memory response."},
            }
            for case in cases
        ]

        class IdentityRandom:
            @staticmethod
            def shuffle(items):
                pass

        class ReverseRandom:
            @staticmethod
            def shuffle(items):
                items.reverse()

        with patch(
            "evaluation.run_tutor_comparison.secrets.SystemRandom",
            return_value=IdentityRandom(),
        ):
            pack, first_assignment = build_blind_review_pack(
                cases, results, run_id="same-public-run"
            )
        with patch(
            "evaluation.run_tutor_comparison.secrets.SystemRandom",
            return_value=ReverseRandom(),
        ):
            _, second_assignment = build_blind_review_pack(
                cases, results, run_id="same-public-run"
            )

        self.assertNotEqual(first_assignment, second_assignment)
        self.assertEqual(
            sum(pair["A"] == "with_memory" for pair in first_assignment.values()),
            len(cases) // 2,
        )
        self.assertNotIn("with_memory", json.dumps(pack))
        self.assertNotIn("without_memory", json.dumps(pack))

    def test_single_case_assignment_uses_hidden_random_choice(self) -> None:
        _, cases = load_cases(DEFAULT_DATASET, ("MEM-02",))
        results = [
            {
                "case_id": "MEM-02",
                "without_memory": {"output_text": "Baseline response."},
                "with_memory": {"output_text": "Memory response."},
            }
        ]
        with patch("evaluation.run_tutor_comparison.secrets.randbits", return_value=0):
            _, first_assignment = build_blind_review_pack(cases, results, run_id="same-run")
        with patch("evaluation.run_tutor_comparison.secrets.randbits", return_value=1):
            _, second_assignment = build_blind_review_pack(cases, results, run_id="same-run")

        self.assertNotEqual(first_assignment, second_assignment)

    def test_pack_rejects_result_from_another_case(self) -> None:
        _, cases = load_cases(DEFAULT_DATASET, ("MEM-02",))
        with self.assertRaisesRegex(ValueError, "no corresponde"):
            build_blind_review_pack(
                cases,
                [{
                    "case_id": "MEM-99",
                    "without_memory": {"output_text": "Baseline response."},
                    "with_memory": {"output_text": "Memory response."},
                }],
                run_id="wrong-case",
            )


@unittest.skipIf(chromadb is None, "chromadb opcional no instalado")
class RunnerPersistenceTests(unittest.TestCase):
    def run_with_fake_api(
        self,
        output: Path,
        *,
        fail_on_call: int | None = None,
        include_output_text: bool = False,
        fail_review_write: bool = False,
        retrieval_only: bool = False,
    ) -> int:
        fake_openai = ModuleType("openai")
        fake_openai.OpenAI = lambda **kwargs: object()
        environment = {
            "OPENAI_API_KEY": "fake-key-only-for-local-test",
            "OPENAI_CHAT_MODEL": "fake-chat-model",
            "OPENAI_EMBEDDING_MODEL": "fake-embedding-model",
            "OPENAI_EMBEDDING_DIMENSIONS": "",
        }
        arguments = [
            "--case-id",
            "MEM-01",
            "--output",
            str(output),
            "--env-file",
            str(output.parent / "nonexistent.env"),
            "--confirm-api-usage",
        ]
        if include_output_text:
            arguments.append("--include-output-text")
        if retrieval_only:
            arguments.append("--retrieval-only")
            environment["OPENAI_CHAT_MODEL"] = ""
        original_openai = sys.modules.get("openai")
        sys.modules["openai"] = fake_openai
        def guarded_write(path, payload):
            if fail_review_write and path.name.endswith("-review.json"):
                raise OSError("fallo simulado al guardar el pack")
            return write_json_atomic(path, payload)
        try:
            with (
                patch.dict(os.environ, environment),
                patch(
                    "evaluation.run_tutor_comparison.OpenAIEmbeddingProvider",
                    FakeBatchEmbeddingProvider,
                ),
                patch(
                    "evaluation.run_tutor_comparison.OpenAITutorResponder",
                    None if retrieval_only else lambda client: FakeResponder(fail_on_call=fail_on_call),
                ),
                patch(
                    "evaluation.run_tutor_comparison.write_json_atomic",
                    side_effect=guarded_write,
                ),
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                return main(arguments)
        finally:
            if original_openai is None:
                sys.modules.pop("openai", None)
            else:
                sys.modules["openai"] = original_openai

    def test_retrieval_only_needs_no_chat_and_writes_no_tutor_turns(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "probe.json"
            self.assertEqual(self.run_with_fake_api(output, retrieval_only=True), 0)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["schema_version"], RETRIEVAL_SCHEMA_VERSION)
            self.assertEqual(report["status"], "complete")
            self.assertIsNone(report["model"])
            self.assertFalse(report["summary"]["manual_tutor_review_required"])
            self.assertTrue(report["cases"][0]["retrieval_match"])
            self.assertNotIn("with_memory", report["cases"][0])
            self.assertNotIn("without_memory", report["cases"][0])
            self.assertFalse(output.with_name("probe-review.json").exists())

    def test_complete_run_writes_report_and_blind_review_pack(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "result.json"
            exit_code = self.run_with_fake_api(output, include_output_text=True)

            self.assertEqual(exit_code, 0)
            report = json.loads(output.read_text(encoding="utf-8"))
            review_path = output.with_name("result-review.json")
            review = json.loads(review_path.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "complete")
            self.assertEqual(report["summary"]["relevant_memory_recall"], 1.0)
            self.assertEqual(len(report["cases"]), 1)
            self.assertIn("review_assignment", report)
            self.assertNotIn("with_memory", json.dumps(review))
            self.assertNotIn("without_memory", json.dumps(review))
            self.assertNotIn("Original with memory.", json.dumps(review))
            self.assertNotIn("adjustments", json.dumps(review))
            pair = report["cases"][0]
            self.assertEqual(pair["with_memory"]["adjustments"], ["answer_format"])
            self.assertEqual(pair["with_memory"]["original_text"], "Original with memory.")
            self.assertNotIn("original_text", pair["without_memory"])
            self.assertEqual(pair["without_memory"]["original_sha256"], pair["without_memory"]["output_sha256"])

    def test_failed_second_response_preserves_the_first_without_case_text(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "interrupted.json"
            exit_code = self.run_with_fake_api(output, fail_on_call=2)

            self.assertEqual(exit_code, 1)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "interrupted")
            self.assertEqual(report["error_type"], "RuntimeError")
            self.assertEqual(len(report["cases"]), 1)
            self.assertIn("without_memory", report["cases"][0])
            self.assertNotIn("with_memory", report["cases"][0])
            self.assertNotIn("query", report["cases"][0])
            self.assertNotIn("original_text", report["cases"][0]["without_memory"])
            self.assertNotIn("original_sha256", report["cases"][0]["without_memory"])
            self.assertNotIn("expected_behavior", report["cases"][0])

    def test_failed_pack_write_preserves_random_assignment_in_report(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "result.json"
            exit_code = self.run_with_fake_api(
                output, include_output_text=True, fail_review_write=True
            )

            self.assertEqual(exit_code, 1)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "interrupted")
            self.assertEqual(report["error_type"], "OSError")
            self.assertEqual(
                set(report["review_assignment"]["MEM-01"].values()),
                {"with_memory", "without_memory"},
            )
            self.assertFalse(output.with_name("result-review.json").exists())


if __name__ == "__main__":
    unittest.main()
