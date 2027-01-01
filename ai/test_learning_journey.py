"""Comprueba el paso del diagnóstico a la práctica y al tutor con Chroma real."""

import importlib.util
import unittest
from uuid import uuid4

from ai.learning_journey_demo import simulate_days
from ai.memory.chroma_store import ChromaMemoryStore


@unittest.skipUnless(importlib.util.find_spec("chromadb"), "Requiere requirements-chroma.txt")
class LearningJourneyTests(unittest.TestCase):
    def test_all_placement_scores_can_reach_both_review_and_new_material(self):
        import chromadb
        from chromadb.config import Settings

        client = chromadb.EphemeralClient(Settings(anonymized_telemetry=False))
        name = "test-journey-" + uuid4().hex
        store = ChromaMemoryStore.from_client(client, collection_name=name)
        self.addCleanup(client.delete_collection, name)
        levels = ["A1"] * 4 + ["A2"] * 3 + ["B1"] * 3 + ["B2+"] * 3
        for score, level in enumerate(levels):
            for hits in (1, 3):
                with self.subTest(score=score, hits=hits):
                    row = simulate_days(score, hits, store)
                    self.assertEqual((row["score"], row["level"]), (score, level))
                    self.assertEqual((row["hits"], row["count"]), (hits, 3))
                    self.assertIn(f"{hits}/3", row["summary"])
                    self.assertEqual(row["initial_topic"] == row["next_topic"], hits == 1)
        self.assertEqual(store.collection.count(), 0)
