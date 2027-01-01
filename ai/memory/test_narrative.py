"""Pruebas locales del idioma y de las preferencias de comprensión. Sin red."""

import unittest
from unittest.mock import Mock

from ai.memory.extraction import ExistingMemory, MemoryExtractionError, MemoryExtractionService
from ai.memory.extraction_evaluation import language_review_flags
from ai.memory.narrative import (
    clarify_study_topic, explanation_preference, localized_reason, narrative_language, neutral_subject,
)
from ai.memory.test_extraction import proposal


class NarrativeTests(unittest.TestCase):
    def setUp(self):
        self.model = Mock()
        self.service = MemoryExtractionService(self.model)
        self.message = (
            "Starting on 14 July 2028, please explain my reading comprehension errors "
            "exclusively in English, even if I respond in Spanish."
        )
        self.old = ExistingMemory("old", "preference", "Prefiere explicaciones de errores de comprensión lectora en español.")
        self.other = ExistingMemory("other", "preference", "Wants listening comprehension errors explained in English.")
        self.model.generate.return_value = proposal(
            memory_type="preference", content="Prefiere explicaciones en inglés.",
            topic="Idioma de lectura", reason="El alumno cambió de idioma.",
        )

    def test_an_explicit_setting_changes_only_the_matching_preference_across_languages(self):
        result = self.service.propose(self.message, existing_memories=(self.other, self.old))
        self.assertEqual((result.action, result.target_memory_id), ("update", "old"))
        self.assertEqual(
            result.content,
            "From 14 July 2028, the learner wants reading comprehension mistakes explained "
            "only in English, even if they answer in Spanish.",
        )
        self.assertIn("reading comprehension", result.topic)
        self.assertEqual(language_review_flags(result, self.message), ())
        self.model.generate.assert_called_once()
        repeated = self.service.propose(self.message, existing_memories=(
            self.other, ExistingMemory("old", "preference", result.content),
        ))
        self.assertEqual(result, repeated)
        changed = self.service.propose(self.message.replace("14 July", "16 August"), existing_memories=(
            self.other, ExistingMemory("old", "preference", result.content),
        ))
        self.assertEqual(changed.target_memory_id, "old")
        self.assertIn("16 August", changed.content)

    def test_matching_record_and_prose_language_do_not_license_an_inverted_preference(self):
        self.model.generate.return_value = proposal(
            memory_type="preference", action="update", target_memory_id="old",
            content="The learner wants reading comprehension mistakes explained in Spanish.",
            topic="Language of reading comprehension corrections",
        )
        result = self.service.propose(self.message, existing_memories=(self.old, self.other))
        self.assertEqual(result.target_memory_id, "old")
        self.assertIn("only in English, even if they answer in Spanish", result.content)
        self.assertIn("14 July 2028", result.content)

    def test_spanish_request_for_english_keeps_spanish_prose(self):
        source = ("A partir del 29 de febrero de 2028, explícame mis errores de comprensión "
                  "auditiva únicamente en inglés, aunque responda en español.")
        self.model.generate.return_value = proposal(
            memory_type="preference", content="The learner wants corrections in English.",
            topic="Listening comprehension", reason="The learner wants an update.",
        )
        result = self.service.propose(source, existing_memories=(self.other, self.old))
        self.assertEqual((result.action, result.target_memory_id), ("update", "other"))
        self.assertIn("29 de febrero de 2028", result.content)
        self.assertIn("solo en inglés, aunque responda en español", result.content)
        self.assertEqual(narrative_language(result.reason), "es")

    def test_no_matching_scope_does_not_overwrite_unrelated_or_compound_preferences(self):
        complex_memory = ExistingMemory(
            "style", "preference", "Wants reading comprehension mistakes explained in English with examples."
        )
        result = self.service.propose(self.message, existing_memories=(complex_memory, self.other))
        self.assertEqual(result.action, "create")
        self.assertIsNone(result.target_memory_id)

    def test_ambiguous_mismatched_and_unknown_targets_cannot_be_chosen(self):
        second = ExistingMemory("dup", "preference", self.old.content)
        with self.assertRaises(MemoryExtractionError):
            self.service.propose(self.message, existing_memories=(self.old, second))
        for target in ("other", "unknown", "event"):
            self.model.generate.return_value.update(action="update", target_memory_id=target)
            with self.subTest(target=target), self.assertRaises(MemoryExtractionError):
                self.service.propose(self.message, existing_memories=(
                    self.old, self.other, ExistingMemory("event", "episodic", "Finished a quiz.")
                ))

    def test_unsupported_qualifiers_invalid_dates_and_quotes_do_not_trigger_auto_update(self):
        for text in (
            self.message.replace("14 July", "31 February"),
            self.message.replace("exclusively in", "not in"),
            self.message + " Add another preference.",
            "Translate the sentence: " + self.message,
            self.message.replace("exclusively", "sometimes"),
        ):
            with self.subTest(text=text):
                self.assertIsNone(explanation_preference(text))
                self.assertEqual(self.service.propose(text, existing_memories=(self.old,)).action, "create")

    def test_check_fields_independently_and_leave_quoted_vocabulary_untouched(self):
        self.assertEqual(narrative_language('Siempre confunde “I want” y “I need”.'), "es")
        self.assertIsNone(narrative_language("“I” / “yo”"))
        self.assertIsNone(narrative_language("I practice y prefiero ejemplos."))
        self.assertEqual(narrative_language("I practice 'quiero' and 'prefiero'."), "en")
        self.assertIsNone(narrative_language("some / any"))
        source = "I often confuse single and simple."
        self.model.generate.return_value = proposal(
            content="The learner often confuses single and simple.",
            topic="Confusión básica", reason="Es una dificultad frecuente.",
        )
        result = self.service.propose(source)
        self.assertIn("learner", result.reason)
        self.assertEqual(result.content, self.model.generate.return_value["content"])

    def test_neutral_narrator_preserves_frequency_and_third_party_examples(self):
        source = "Now I only confuse accept and except sometimes."
        value = "She now only confuses 'accept' and 'except' sometimes."
        self.assertEqual(neutral_subject(source, value),
                         "The learner now only confuses 'accept' and 'except' sometimes.")
        self.assertEqual(neutral_subject("My friend studies English.", value), value)
        self.assertEqual(neutral_subject("I think she struggles with vocabulary.", value), value)
        self.assertEqual(neutral_subject("Translate 'I often read'.", value), value)

    def test_topic_distinguishes_quoted_word_from_preposition(self):
        phrase = "I studied 'at' and 'in' in expressions of time."
        topic = "at and in in time expressions"
        self.assertEqual(clarify_study_topic(phrase, topic), "“at” and “in” in time expressions")
        self.assertEqual(clarify_study_topic("I studied prepositions.", topic), topic)

    def test_discard_localizes_reason_without_generating_a_record(self):
        self.model.generate.return_value = proposal(
            action="discard", memory_type=None, content=None, topic=None, confidence=None,
            importance=None, reason="Es solo una despedida breve."
        )
        result = self.service.propose("I'm leaving now. Goodbye!")
        self.assertEqual((result.action, result.content, result.topic), ("discard", None, None))
        self.assertEqual(narrative_language(result.reason), "en")
        self.assertIn("reason_language_changed", language_review_flags(result, "Me despido hoy."))

    def test_spanish_reason_neutralizes_only_the_initial_subject(self):
        source = "Si te respondo en inglés, mantén el español de todos modos."
        for subject in ("El aprendiz", "La alumna", "El estudiante", "La usuaria", "Él", "Ella"):
            with self.subTest(subject=subject):
                detail = " cambia el idioma y pide conservar «El alumno lee»."
                result = localized_reason(source, subject + detail, "update", "preference")
                self.assertEqual(result, "La persona" + detail)
                self.assertEqual(localized_reason(source, result, "update", "preference"), result)

    def test_spanish_reason_preserves_quotes_third_parties_and_uncertain_language(self):
        for source, reason in (
            ("Quiero ejemplos.", "«El aprendiz cambia de idioma» es una cita."),
            ("Quiero ejemplos.", "El aprendiz de brujo es el título del libro."),
            ("Quiero ejemplos.", "La persona estudia si el alumno cambia de idioma."),
            ("La alumna quiere ejemplos.", "La alumna quiere ejemplos."),
            ("I practice y prefiero ejemplos.", "El aprendiz cambia el idioma."),
            ("«Quiero ejemplos».", "El aprendiz cambia el idioma."),
        ):
            with self.subTest(source=source, reason=reason):
                self.assertEqual(localized_reason(source, reason, "update", "preference"), reason)

    def test_clear_spanish_farewells_get_a_spanish_discard_reason(self):
        self.model.generate.return_value = proposal(
            action="discard", memory_type=None, content=None, topic=None, confidence=None,
            importance=None, reason="The interaction is just a farewell and contains no durable learning fact.",
        )
        for source in ("Cierro el chat, que me esperan. ¡Hasta otra!", "¡Hasta la próxima!",
                       "Me voy. Hasta mañana.", "¡Adiós!"):
            with self.subTest(source=source):
                result = self.service.propose(source)
                self.assertEqual((result.action, result.content, result.topic), ("discard", None, None))
                self.assertEqual(narrative_language(result.reason), "es")
                self.assertIn("despedida", result.reason)
        self.assertIn("despedida", localized_reason("¡Hasta otra!", "A farewell.", "discard", None))
        generic = localized_reason("Hasta otra.", "The message contains no learning fact.", "discard", None)
        self.assertEqual(narrative_language(generic), "es")
        self.assertNotIn("despedida", generic)

    def test_spanish_closings_with_good_wishes_keep_the_reason_in_spanish(self):
        reason = "No durable learning fact is present; this is just a farewell."
        self.model.generate.return_value = proposal(
            action="discard", memory_type=None, content=None, topic=None, confidence=None,
            importance=None, reason=reason,
        )
        for source in ("Hasta aquí la charla de hoy. ¡Que tengas buen día!",
                       "Eso es todo por hoy. ¡Que tengas un buen fin de semana!",
                       "Hasta aquí la conversación. ¡Que tengáis buena tarde!"):
            self.assertEqual(narrative_language(source), "es")
            result = self.service.propose(source)
            self.assertEqual(result.reason, "Es una despedida sin información educativa duradera.")
            self.assertEqual(result.action, "discard")
            self.assertIn("reason_language_changed", language_review_flags(
                self.service.propose("I'm leaving. Goodbye!"), source))
            self.assertEqual(language_review_flags(result, source), ())
        for source in ("Translate «Que tengas buen día».", "Thanks. ¡Que tengas buen día!",
                       "¿Que tengas buen día?", "«Hasta aquí la charla de hoy. ¡Que tengas buen día!»"):
            self.assertEqual(localized_reason(source, reason, "discard", None), reason)

    def test_uncertain_or_quoted_farewells_do_not_trigger_reason_replacement(self):
        reason = "The interaction is just a farewell."
        for source in ("«¡Hasta otra!»", "Translate “Hasta mañana”.", "Thanks. ¡Hasta otra!",
                       "No llega hasta mañana.", "Hasta otra semana.", "¿Hasta otra?", "Cierro."):
            with self.subTest(source=source):
                self.assertEqual(localized_reason(source, reason, "discard", None), reason)
        self.assertEqual(localized_reason("¡Hasta otra!", reason, "create", "progress"), reason)
        quoted = "The interaction says “a farewell”."
        self.assertEqual(localized_reason("¡Hasta otra!", quoted, "discard", None), quoted)


if __name__ == "__main__":
    unittest.main()
