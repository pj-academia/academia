"""Extracción validada, Chroma persistente y tutor entre procesos."""

import importlib.util
import unittest

from ai.tutor.memory_journey_demo import run_journey


@unittest.skipUnless(
    importlib.util.find_spec("chromadb") is not None,
    "Instala requirements-chroma.txt para la prueba entre procesos.",
)
class MemoryJourneyIntegrationTests(unittest.TestCase):
    def test_validated_extraction_reaches_only_its_student_and_deletion_blocks_source(self):
        result = run_journey()

        self.assertEqual(result["baseline"], [])
        self.assertEqual(result["extraction_action"], "create")
        self.assertEqual(result["seed_generator_calls"], 1)
        self.assertEqual(len(result["next_session"]), 1)
        self.assertEqual(result["next_session"][0]["content"], "Confunde present perfect y past simple.")
        self.assertEqual(result["after_deletion"], [])
        self.assertEqual(result["blocked_source_action"], "discard")
        self.assertEqual(result["blocked_generator_calls"], 0)
        self.assertEqual(result["other_student"], result["other_after_deletion"])


if __name__ == "__main__":
    unittest.main()
