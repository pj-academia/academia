"""Recuperación de preferencias y resultados con Chroma temporal y vectores locales."""

import importlib.util
import unittest
from unittest.mock import Mock
from uuid import uuid4

from ai.memory.chroma_store import ChromaMemoryStore
from ai.memory.retrieval import MemoryRecord
from ai.memory.service import EmbeddingProvider, MemoryContextPolicy, MemoryContextService


@unittest.skipUnless(
    importlib.util.find_spec("chromadb") is not None,
    "Instala requirements-chroma.txt para ejecutar la integración real.",
)
class ContextIntentTests(unittest.TestCase):
    EXPLAIN = "¿Me puedes explicar cómo se usa although?"
    SWITCH = "Please respond in English from now on."
    STUDY = "What should I study next?"
    REVIEW = "¿Qué debería repasar ahora?"
    STYLE = "Prefiere explicaciones breves en español."
    SCORE = "Obtuvo 7 de 10 en un ejercicio de lectura."

    def setUp(self):
        import chromadb
        from chromadb.config import Settings

        client = chromadb.EphemeralClient(Settings(anonymized_telemetry=False))
        name = "test-intents-" + uuid4().hex
        self.store = ChromaMemoryStore.from_client(client, collection_name=name)
        self.addCleanup(client.delete_collection, name)
        self.provider = Mock(spec=EmbeddingProvider)
        self.provider.embed_text.return_value = (1.0, 0.0)
        self.service = MemoryContextService(self.provider, self.store)

    def save(self, key, kind, text, *, owner="ana", vector=(1.0, 3.0)):
        record = MemoryRecord(
            memory_id=key, user_id=owner, memory_type=kind, content=text, embedding=vector
        )
        self.store.upsert_memory(record, user_id=owner)

    def test_explanation_and_language_change_reuse_one_vector_and_only_style(self):
        # La preferencia temática tiene mayor coseno que el estilo de explicación.
        self.save("topic", "preference", "Prefiere practicar vocabulario de cocina.", vector=(2.0, 5.0))
        self.save("style", "preference", self.STYLE)
        self.save("score", "progress", self.SCORE)
        for query in (self.EXPLAIN, self.SWITCH):
            with self.subTest(query=query):
                self.provider.reset_mock()
                context = self.service.recall(query, user_id="ana")
                self.provider.embed_text.assert_called_once_with(query)
                self.assertEqual([item.memory_id for item in context.items], ["style"])
                self.assertAlmostEqual(context.items[0].similarity, 1 / 10**0.5)

    def test_next_step_uses_one_score_and_skips_habits_and_preferences(self):
        self.save("habit", "progress", "Practica vocabulario de cocina los lunes.", vector=(2.0, 5.0))
        self.save("style", "preference", self.STYLE)
        self.save("quiz", "progress", "Scored 3/8 on a listening quiz.")
        self.save("reading", "progress", self.SCORE, vector=(1.0, 4.0))
        for query in (self.STUDY, self.REVIEW):
            with self.subTest(query=query):
                context = self.service.recall(query, user_id="ana")
                self.assertEqual([item.memory_id for item in context.items], ["quiz"])

    def test_unrelated_preferences_and_unscored_activity_are_not_evidence(self):
        self.save("topic", "preference", "Prefiere practicar vocabulario de cocina.")
        self.save("habit", "progress", "Practica vocabulario de cocina los lunes.")
        for query in (self.EXPLAIN, self.SWITCH, self.STUDY):
            with self.subTest(query=query):
                self.assertEqual(self.service.recall(query, user_id="ana").items, ())

    def test_invalid_scores_cannot_guide_study_but_a_zero_grade_can(self):
        for score in ("12 de 10", "0 de 0"):
            with self.subTest(score=score):
                self.save("score", "progress", f"Obtuvo {score} en un ejercicio de lectura.")
                self.assertEqual(self.service.recall(self.REVIEW, user_id="ana").items, ())
        self.save("score", "progress", "Obtuvo 0 de 10 en un ejercicio de lectura.")
        context = self.service.recall(self.REVIEW, user_id="ana")
        self.assertEqual([item.memory_id for item in context.items], ["score"])

    def test_greetings_skip_stored_style_and_scores(self):
        self.save("style", "preference", self.STYLE)
        self.save("score", "progress", self.SCORE)
        for query in ("¡Buenos días!", "Hello there!"):
            self.assertEqual(self.service.recall(query, user_id="ana").items, ())

    def test_type_filter_strict_policy_and_context_budget_remain_binding(self):
        self.save("style", "preference", self.STYLE)
        self.save("score", "progress", self.SCORE)
        strict = MemoryContextService(
            self.provider, self.store, policy=MemoryContextPolicy(topic_fallback=False)
        )
        small = MemoryContextService(
            self.provider, self.store, policy=MemoryContextPolicy(max_context_chars=80)
        )
        for query, allowed, excluded in (
            (self.EXPLAIN, "preference", "progress"),
            (self.REVIEW, "progress", "preference"),
        ):
            with self.subTest(query=query):
                context = self.service.recall(query, user_id="ana", memory_types={allowed})
                self.assertEqual([item.memory_type for item in context.items], [allowed])
                blocked = self.service.recall(query, user_id="ana", memory_types={excluded})
                self.assertEqual(blocked.items, ())
                self.assertEqual(strict.recall(query, user_id="ana").items, ())
                self.assertEqual(small.recall(query, user_id="ana").items, ())

    def test_deletion_and_isolation_even_when_learners_share_a_logical_id(self):
        for query, kind, text in (
            (self.SWITCH, "preference", self.STYLE),
            (self.STUDY, "progress", self.SCORE),
        ):
            with self.subTest(kind=kind):
                self.save(kind, kind, text, owner="leo")
                self.assertEqual(self.service.recall(query, user_id="ana").items, ())
                self.save(kind, kind, text)
                self.assertEqual(len(self.service.recall(query, user_id="ana").items), 1)
                self.store.delete_memory(kind, user_id="ana")
                self.assertEqual(self.service.recall(query, user_id="ana").items, ())
                self.assertEqual(len(self.service.recall(query, user_id="leo").items), 1)

    def test_hybrid_finds_unlisted_topic_and_keeps_real_cosine(self):
        self.save("focus", "progress", "Mezcla borrow y lend al pedir libros.", vector=(1., 2.))
        self.save("near", "progress", "Confunde borrow con rent.", vector=(2., 3.))
        self.save("foreign", "progress", "Confunde borrow y lend.", owner="leo", vector=(1., 0.))
        self.save("style", "preference", self.STYLE)
        traces = []
        service = MemoryContextService(self.provider, self.store, on_retrieval=traces.append)
        for query in ("Explain borrow and lend.", "¿Qué diferencia hay entre borrow y lend?"):
            ctx = service.recall(query, user_id="ana")
            self.assertEqual([x.memory_id for x in ctx.items], ["focus"])
            self.assertAlmostEqual(ctx.items[0].similarity, 1 / 5**0.5)
            self.assertTrue(traces[-1].hybrid_used)
            self.assertFalse(traces[-1].vector_ids)
        self.assertEqual(self.provider.embed_text.call_count, 2)
        self.assertEqual(service.recall("borrow and lend", user_id="ana", memory_types={"preference"}).items, ())
        self.store.delete_memory("focus", user_id="ana")
        self.assertEqual(service.recall("borrow and lend", user_id="ana").items, ())

    def test_hybrid_abstains_for_ties_low_cosine_and_vector_only(self):
        self.save("weak", "progress", "Confunde borrow y lend.", vector=(1., 4.))
        query = "borrow versus lend"
        self.assertEqual(self.service.recall(query, user_id="ana").items, ())
        self.save("one", "progress", "Confunde borrow y lend.", vector=(1., 2.))
        strict = MemoryContextService(self.provider, self.store, policy=MemoryContextPolicy(topic_fallback=False))
        self.assertEqual(strict.recall(query, user_id="ana").items, ())
        self.save("two", "progress", "Dudas con borrow y lend.", vector=(1., 2.))
        self.assertEqual(self.service.recall(query, user_id="ana").items, ())
