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
    DEFAULT_DATASET,
    EmbeddingLookup,
    build_blind_review_pack,
    build_summary,
    load_cases,
    main,
    run_case,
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

    def generate(self, request: dict[str, object]) -> TutorReply:
        self.calls += 1
        if self.calls == self.fail_on_call:
            raise RuntimeError("fallo simulado después de una respuesta")
        context = json.loads(request["input"][0]["content"])
        memories = context["educational_memory"]["memories"]
        return TutorReply(
            response_id=f"fake-response-{self.calls}",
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


@unittest.skipIf(chromadb is None, "chromadb opcional no instalado")
class RunnerPersistenceTests(unittest.TestCase):
    def run_with_fake_api(
        self,
        output: Path,
        *,
        fail_on_call: int | None = None,
        include_output_text: bool = False,
    ) -> int:
        fake_openai = ModuleType("openai")
        fake_openai.OpenAI = lambda: object()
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
        original_openai = sys.modules.get("openai")
        sys.modules["openai"] = fake_openai
        try:
            with (
                patch.dict(os.environ, environment),
                patch(
                    "evaluation.run_tutor_comparison.OpenAIEmbeddingProvider",
                    FakeBatchEmbeddingProvider,
                ),
                patch(
                    "evaluation.run_tutor_comparison.OpenAITutorResponder",
                    lambda client: FakeResponder(fail_on_call=fail_on_call),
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
            self.assertNotIn("expected_behavior", report["cases"][0])


if __name__ == "__main__":
    unittest.main()
