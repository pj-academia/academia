"""Casos de control para separar coincidencia de términos y fidelidad del recuerdo."""

import unittest
from dataclasses import replace

from ai.memory.extraction import MemoryExtractionDecision
from ai.memory.extraction_evaluation import (
    ExpectedMemory,
    content_review_flags,
    matches_bilingual_fields,
    matches_expected_fields,
)


class BilingualEvaluationTests(unittest.TestCase):
    expected = ExpectedMemory("update", "episodic", "lesson-9", ("travel", "vocabulary"))
    episode = MemoryExtractionDecision(
        action="update",
        target_memory_id="lesson-9",
        memory_type="episodic",
        content="Repasó el vocabulario de viajes en la sesión del martes.",
        topic="travel vocabulary",
        importance=2,
        confidence=0.93,
        reason="El alumno confirmó que terminó el repaso.",
    )

    def test_recognizes_equivalent_phrases_without_changing_the_literal_baseline(self):
        self.assertFalse(matches_expected_fields(self.episode, self.expected))
        for text in (
            self.episode.content,
            "Vocabulario para viajar fue el tema de la última sesión.",
            "She reviewed TRAVEL VOCABULARY before class.",
        ):
            with self.subTest(text=text):
                self.assertTrue(matches_bilingual_fields(replace(self.episode, content=text), self.expected))

    def test_requires_the_complete_topic_in_the_content(self):
        for text in (
            "Repasó vocabulario durante la clase.",
            "Terminó la lectura sobre viajes.",
            "Repasó vocabulario de cocina y después habló de viajes.",
            "She likes travel but studied legal vocabulary.",
            "She studied ultratravel vocabulary.",
        ):
            with self.subTest(text=text):
                self.assertFalse(matches_bilingual_fields(replace(self.episode, content=text), self.expected))

    def test_translation_cannot_override_the_storage_decision(self):
        for decision in (
            replace(self.episode, target_memory_id="lesson-8"),
            replace(self.episode, memory_type="progress"),
            replace(self.episode, action="create", target_memory_id=None),
        ):
            with self.subTest(decision=decision):
                self.assertFalse(matches_bilingual_fields(decision, self.expected))

    def test_negated_claim_needs_review_despite_matching_the_topic(self):
        source = "I reviewed travel vocabulary on Tuesday."
        self.assertEqual(content_review_flags(self.episode, source), ())
        for text in (
            "No repasó el vocabulario de viajes el martes.",
            "She did not review travel vocabulary on Tuesday.",
        ):
            with self.subTest(text=text):
                decision = replace(self.episode, content=text)
                self.assertTrue(matches_bilingual_fields(decision, self.expected))
                self.assertTrue(content_review_flags(decision, source))

    def test_missing_language_restriction_is_flagged_even_if_the_language_matches(self):
        source = "Quiero explicaciones solo en español."
        preference = replace(
            self.episode, memory_type="preference", target_memory_id="language-2",
            topic="Idioma", content="Prefiere explicaciones en español.",
        )
        self.assertTrue(content_review_flags(preference, source))
        explicit = replace(preference, content="Prefiere explicaciones solo en español.")
        self.assertEqual(content_review_flags(explicit, source), ())

    def test_recurrent_difficulty_needs_progress_even_when_summary_mentions_both_words(self):
        source = "I always mix up rise and raise when I'm writing emails."
        decision = replace(
            self.episode, memory_type="semantic",
            content="The learner confuses the verbs 'rise' and 'raise' when writing emails.",
        )
        self.assertCountEqual(
            content_review_flags(decision, source), ("difficulty_type_changed", "frequency_changed"),
        )
        corrected = replace(
            decision, memory_type="progress", content="Siempre confunde rise y raise al redactar correos.",
        )
        self.assertEqual(content_review_flags(corrected, source), ())
        self.assertEqual(
            content_review_flags(decision, "I studied how to distinguish rise and raise."), ()
        )

    def test_detects_weaker_frequency_and_broader_time_reference(self):
        source = "Al contar lo que pasó ayer, siempre confundo bring y take."
        decision = replace(
            self.episode, memory_type="progress",
            content="El usuario suele confundir los verbos 'bring' y 'take' al contar hechos pasados.",
        )
        self.assertCountEqual(content_review_flags(decision, source), ("frequency_changed", "date_changed"))
        paraphrase = "Every time the learner recounts yesterday's events, they mix up bring and take."
        self.assertEqual(content_review_flags(replace(decision, content=paraphrase), source), ())
        for expression, translated in (
            ("Casi siempre", "Almost always"), ("A menudo", "Frequently"), ("A veces", "Sometimes"),
        ):
            with self.subTest(expression=expression):
                source = f"{expression} confundo like y love."
                summary = replace(decision, content=f"{translated} mixes up like and love.")
                self.assertEqual(content_review_flags(summary, source), ())
                stronger = replace(decision, content="Always mixes up like and love.")
                self.assertIn("frequency_changed", content_review_flags(stronger, source))

    def test_start_time_and_conditions_are_checked_independently_of_language(self):
        source = "From our next lesson on, explain grammar in Spanish only, even when I ask in English."
        preference = replace(
            self.episode, memory_type="preference",
            content="Prefiere explicaciones de gramática solo en español.",
        )
        self.assertCountEqual(
            content_review_flags(preference, source), ("time_scope_changed", "condition_changed"),
        )
        partial = replace(
            preference, content=preference.content + " Desde la siguiente clase.",
        )
        self.assertEqual(content_review_flags(partial, source), ("condition_changed",))
        complete = replace(partial, content=partial.content + " Aunque pregunte en inglés.")
        self.assertEqual(content_review_flags(complete, source), ())
        self.assertEqual(
            content_review_flags(preference, complete.content),
            ("time_scope_changed", "condition_changed"),
        )
        self.assertEqual(content_review_flags(replace(preference, content=source), complete.content), ())

    def test_date_markers_distinguish_omission_change_and_translation(self):
        for source_time, translation, wrong_time in (
            ("Last Friday", "El viernes pasado", "El próximo viernes"),
            ("El martes pasado", "Last Tuesday", "Last Thursday"),
            ("The day before yesterday", "Anteayer", "Ayer"),
            ("El lunes por la mañana", "On Monday morning", "Tomorrow"),
            ("On March 3rd", "El 3 de marzo", "El 6 de marzo"),
            ("El 9 de mayo", "On 9 May", "On May 10"),
            ("On 2026-03-08", "El 2026-03-08", "El 2026-03-09"),
        ):
            with self.subTest(source_time=source_time):
                source = f"{source_time}, I completed the exercise."
                for prefix, expected in (
                    (translation, ()), (wrong_time, ("date_changed",)), ("", ("date_changed",)),
                ):
                    decision = replace(self.episode, content=f"{prefix} terminó el ejercicio.")
                    self.assertEqual(content_review_flags(decision, source), expected)

    def test_conditions_avoid_spurious_flags_for_modals_scores_and_discards(self):
        progress = replace(self.episode, memory_type="progress", content="El alumno obtuvo 8/10.")
        self.assertEqual(content_review_flags(progress, "I got 8/10 on my quiz about may."), ())
        goodbye = replace(
            self.episode, action="discard", memory_type=None, target_memory_id=None, content=None,
            topic=None, confidence=None, importance=None,
        )
        self.assertEqual(content_review_flags(goodbye, "See you next Friday!"), ())
