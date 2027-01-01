"""Comprobaciones con datos ficticios. Se ejecutan sin clave ni llamadas de red."""

import unittest
from unittest.mock import Mock

from ai.credentials import contains_credential
from ai.embeddings.openai_provider import OpenAIEmbeddingProvider
from ai.memory.chroma_store import ChromaMemoryStore
from ai.memory.extraction import (
    MEMORY_EXTRACTION_PROMPT_VERSION,
    ExistingMemory,
    MemoryExtractionError,
    MemoryExtractionService,
    parse_memory_extraction,
)
from ai.memory.openai_extractor import OpenAIMemoryExtractionGenerator
from ai.memory.retrieval import MemoryRecord
from ai.memory.service import MemoryContextService
from ai.tutor.openai_responder import OpenAITutorResponder
from ai.tutor.service import TutorTurnService


class CredentialTests(unittest.TestCase):
    example = "Mi contraseña es ejemplo-ficticio."

    def test_password_vocabulary_without_values_is_allowed(self):
        for value in (self.example, "My password is demo", "OPENAI_API_KEY = ejemplo",
                      "sk-" + "x" * 25, "Mi contrasen\u0303a: ejemplo"):
            self.assertTrue(contains_credential(value))
        for query in ("¿Cómo se dice contraseña?", "I forgot my password.",
                      "Please explain the term API key.", "The key is on the table."):
            self.assertFalse(contains_credential(query))

    def test_discard_before_extraction_including_old_context(self):
        gen = Mock()
        service = MemoryExtractionService(gen)
        old = ExistingMemory("old", "progress", self.example)
        for row in (service.propose(self.example),
                    service.propose("Study more", existing_memories=(old,))):
            self.assertEqual(row.action, "discard")
            self.assertNotIn("ejemplo-ficticio", str(row))
        gen.generate.assert_not_called()

    def test_provider_cannot_put_a_credential_in_memory_or_the_reason(self):
        for field in ("content", "topic", "reason"):
            proposal = dict(action="create", target_memory_id=None, memory_type="progress",
                            content="Practica vocabulario.", topic="English", reason="Práctica.",
                            importance=1, confidence=0.8)
            proposal[field] = self.example
            with self.assertRaises(MemoryExtractionError) as failure:
                parse_memory_extraction(proposal)
            self.assertNotIn("ejemplo-ficticio", str(failure.exception))
        collection = Mock(configuration={"hnsw": {"space": "cosine"}})
        memory = MemoryRecord("one", "user", "progress", self.example, (1.0, 0.0))
        with self.assertRaises(ValueError):
            ChromaMemoryStore(collection).upsert_memory(memory, user_id="user")
        collection.upsert.assert_not_called()

    def test_rejects_before_retrieval_and_embedding_even_inside_batch(self):
        provider, store, client = Mock(), Mock(), Mock()
        service = MemoryContextService(provider, store)
        with self.assertRaises(ValueError):
            service.recall(self.example, user_id="demo")
        with self.assertRaises(ValueError):
            OpenAIEmbeddingProvider(client, "test").embed_texts(["hello", self.example])
        client.embeddings.create.assert_not_called()
        provider.embed_text.assert_not_called()
        store.retrieve.assert_not_called()

    def test_rejects_before_tutor_or_direct_responses_call(self):
        context, client = Mock(), Mock()
        tutor = TutorTurnService(context, model="test")
        for message, preferences in ((self.example, ()), ("Hello", (self.example,))):
            with self.assertRaises(ValueError):
                tutor.prepare(message, user_id="student", estimated_level="B1",
                              preferences=preferences)
        context.recall.assert_not_called()
        with self.assertRaises(ValueError):
            OpenAITutorResponder(client).generate({
                "model": "test", "store": False, "instructions": "Tutor",
                "input": [{"role": "user", "content": self.example}],
            })
        with self.assertRaises(ValueError):
            OpenAIMemoryExtractionGenerator(client, "test").generate(
                self.example, existing_memories=(), prompt_version=MEMORY_EXTRACTION_PROMPT_VERSION
            )
        client.responses.create.assert_not_called()
