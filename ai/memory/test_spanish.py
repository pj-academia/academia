"""Regresiones de las traducciones y las mezclas de la cuarta serie, sin red."""

import unittest
from unittest.mock import Mock

from ai.memory.extraction import ExistingMemory, MemoryExtractionService
from ai.memory.extraction_evaluation import language_review_flags
from ai.memory.fidelity import mixed_narration
from ai.memory.narrative import narrative_language
from ai.memory.spanish import implicit_subject, reported_substitution, spanish_fields
from ai.memory.test_extraction import proposal


class SpanishFieldsTests(unittest.TestCase):
    def extract(self, message, kind, content, topic, reason, history=(), **extra):
        model = Mock()
        model.generate.return_value = proposal(
            content=content, topic=topic, reason=reason, memory_type=kind, **extra
        )
        result = MemoryExtractionService(model).propose(message, existing_memories=history)
        model.generate.assert_called_once()
        return result

    def test_confusion_in_writing_restores_context_and_frequency(self):
        message = "Al redactar recomendaciones para turistas, casi siempre confundo «advice» con «advise»."
        result = self.extract(
            message, "progress",
            'The learner almost always confuses "advice" with "advise" when writing recommendations for tourists.',
            "Confusion between advice and advise",
            "The interaction shows a repeated difficulty with distinguishing two similar English words.",
        )
        self.assertEqual(result.content,
                         "Casi siempre confunde «advice» con «advise» al redactar recomendaciones para turistas.")
        self.assertIn("Confusión", result.topic)
        self.assertIn("progreso", result.reason)
        self.assertEqual(language_review_flags(result, message), ())

    def test_study_pairs_require_agreement_including_context_and_order(self):
        base = "Al leer cartas para amigos, a veces confundo 'hear' y 'listen'."
        text = "The student sometimes mixes up 'hear' and 'listen' when reading letters for friends."
        corrected = spanish_fields(base, text, "Confusion", "progress")
        self.assertEqual(corrected[0], "A veces confunde «hear» con «listen» al leer cartas para amigos.")
        for altered in (
            base.replace("leer", "escribir"), base.replace("amigos", "clientes"),
            base.replace("a veces", "siempre"), base.replace("confundo", "no confundo"),
            base.replace("'hear' y 'listen'", "'listen' y 'hear'"), base + " Añade otra instrucción.",
        ):
            with self.subTest(altered=altered):
                self.assertEqual(spanish_fields(altered, text, "T", "progress"), (text, "T"))

    def test_preference_stays_in_spanish_even_for_future_english_explanations(self):
        source = ("Cambia al inglés el idioma de las explicaciones sobre mis errores de orden de palabras "
                  "desde el 2 de marzo de 2027. Usa únicamente inglés aunque te pida la aclaración en español.")
        text = ("The learner wants explanations about word order errors in English from March 2, 2027, "
                "and only English should be used even if clarification is requested in Spanish.")
        target = ExistingMemory("order", "preference", "Quiere explicaciones de orden de palabras en español.")
        other = ExistingMemory("tense", "preference", "Quiere correcciones de tiempos verbales en español.")
        result = self.extract(
            source, "preference", text, "word order error explanations language",
            "The interaction changes an existing preference.", (other, target),
            action="update", target_memory_id="order",
        )
        self.assertEqual(result.target_memory_id, "order")
        self.assertEqual(result.content, "Desde el 2 de marzo de 2027, quiere que los errores de orden de "
                         "palabras se expliquen solo en inglés, aunque pida la aclaración en español.")
        self.assertIn("orden de palabras", result.topic)
        self.assertEqual(language_review_flags(result, source), ())
        for altered in (source.replace("el 2 de", "el 3 de"), source.replace("el 2 de", "el 35 de"),
                        source.replace("únicamente inglés", "únicamente español"),
                        source.replace("orden de palabras", "gramática"), source.split(" aunque")[0] + "."):
            self.assertEqual(spanish_fields(altered, text, "T", "preference"), (text, "T"))

    def test_mixed_subject_is_corrected_but_the_quoted_vocabulary_is_intact(self):
        source = "El 19 de septiembre de 2026 por la tarde terminé la actividad sobre «few» y «little»."
        mixed = "El 19 de septiembre de 2026 por la tarde el learner terminó la actividad sobre «few» y «little»."
        result = self.extract(source, "episodic", mixed, "Actividad", "Registra una actividad.")
        self.assertTrue(mixed_narration(mixed))
        self.assertFalse(mixed_narration(result.content))
        self.assertEqual(result.content, mixed.replace("el learner ", ""))
        self.assertEqual(language_review_flags(result, source), ())
        self.assertTrue(mixed_narration("La student completó un ejercicio."))
        for quoted in ("«el learner»", "‘el learner’", "'el learner'", '"el learner"'):
            self.assertFalse(mixed_narration(f"Completó un ejercicio sobre {quoted}."))

    def test_no_inferred_subject_for_quotes_third_parties_or_subordinate_clauses(self):
        for message, summary in (
            ("Terminé una actividad.", "El profesor dijo que el estudiante terminó una actividad."),
            ("El estudiante terminó su tarea y yo hice la mía.", "El estudiante terminó su tarea."),
            ("Practiqué la frase «el aprendiz quiere ayuda».", "Practicó «el aprendiz quiere ayuda»."),
            ("El lunes ella terminó el ejercicio.", "La estudiante terminó el ejercicio."),
        ):
            self.assertEqual(implicit_subject(message, summary), summary)

    def test_unquoted_feedback_is_localized_without_translating_the_study_term(self):
        source = "Quiero recibir las correcciones solo en inglés."
        result = self.extract(source, "preference", "El aprendiz quiere correcciones solo en inglés.",
                              "Idioma de corrección", "La interacción especifica el idioma de feedback.")
        self.assertEqual(result.content, "Quiere correcciones solo en inglés.")
        self.assertNotIn("feedback", result.reason)
        text = "La persona confunde «feedback» con «comments»."
        result = self.extract("Confundo «feedback» con «comments».", "progress", text, "Vocabulario", text)
        self.assertEqual(result.reason, text)

    def test_language_hint_uses_prose_outside_quotes_only(self):
        self.assertEqual(narrative_language("Aprendí a distinguir he y she."), "es")
        self.assertEqual(narrative_language("Estudié word order ayer."), "es")
        self.assertEqual(narrative_language("‘I would’ y ‘I did’ me cuesta distinguirlas."), "es")
        self.assertEqual(narrative_language("I studied ‘quiero’."), "en")
        self.assertIsNone(narrative_language("‘I prefer’ · «quiero»"))
        self.assertIsNone(narrative_language("I write y prefiero hablar."))

    def test_directional_substitution_is_progress_with_the_reported_frequency(self):
        message = ("A veces digo «funny» cuando en realidad quiero decir «fun». "
                   "Me pasa sobre todo al recomendar actividades para el fin de semana.")
        text = ("El aprendizaje usa «funny» cuando en realidad quiere decir «fun», "
                "sobre todo al recomendar actividades para el fin de semana.")
        result = self.extract(message, "semantic", text, "Uso de dos palabras", "Describe una confusión.")
        self.assertEqual(result.memory_type, "progress")
        self.assertEqual(result.content, text.replace("El aprendizaje usa", "A veces dice"))
        self.assertEqual(reported_substitution(message, result.content), result.content)
        old = ExistingMemory("s", "semantic", "Vocabulario sobre actividades.")
        update = self.extract(message, "semantic", text, "Uso", "Describe una confusión.", (old,),
                              action="update", target_memory_id="s")
        self.assertEqual(update.memory_type, "semantic")

    def test_repair_does_not_change_other_terms_frequencies_or_conditions(self):
        source = "A menudo escribo «desert» cuando quiero escribir «dessert», al enviar cartas."
        text = "Escribe «desert» cuando quiere escribir «dessert», al enviar cartas."
        self.assertEqual(reported_substitution(source, text),
                         "A menudo escribe «desert» cuando en realidad quiere escribir «dessert», al enviar cartas.")
        for altered in (
            text.replace("cartas", "correos"), text.replace("desert", "train"),
            text.replace("Escribe", "A veces escribe"), text.replace("Escribe", "No escribe"),
            "Escribe «dessert» cuando quiere escribir «desert», al enviar cartas.",
        ):
            self.assertIsNone(reported_substitution(source, altered))
        self.assertIsNone(reported_substitution("No " + source, text))

    def test_spanish_farewell_uses_a_spanish_reason_and_no_memory(self):
        result = self.extract("Por mi parte, nada más. ¡Que vaya bien la semana!", None, None, None,
                              "The interaction is a farewell.", action="discard",
                              confidence=None, importance=None)
        self.assertIsNone(result.content)
        self.assertEqual(narrative_language(result.reason), "es")

    def test_borrowing_message_preserves_context_and_neutralizes_mixed_subject(self):
        source = ("En los mensajes para pedir libros prestados digo «lend me» cuando quería decir "
                  "«borrow from you». Me sucede aproximadamente dos de cada siete veces que intento "
                  "pedir que me dejen un libro.")
        proposed = ("El learner dice «lend me» cuando quería decir «borrow from you» al pedir "
                    "prestado un libro. Le sucede aproximadamente dos de cada siete veces que "
                    "intenta pedir que le dejen un libro.")
        result = self.extract(source, "progress", proposed, "Uso de «lend me» y «borrow from you»",
                              "Describe un error repetido y una frecuencia aproximada.")
        self.assertEqual(result.content, "En los mensajes, dice «lend me» cuando quería decir "
                         "«borrow from you» al pedir prestado un libro. Le sucede aproximadamente "
                         "dos de cada siete veces que intenta pedir que le dejen un libro.")
        self.assertNotIn("learner", result.content.casefold())
        self.assertEqual(narrative_language(result.content), "es")
        self.assertEqual(language_review_flags(result, source), ())
        self.assertIn("borrow from you", result.content)
        self.assertIn("lend me", result.content)
        self.assertIn("dos de cada siete", result.content)

    def test_context_is_not_replaced_by_a_different_model_context(self):
        source = ("En los mensajes para pedir libros prestados digo «lend me» cuando quería decir "
                  "«borrow from you». Me sucede aproximadamente dos de cada siete veces que intento "
                  "pedir que me dejen un libro.")
        result = reported_substitution(
            source, "A veces dice «lend me» cuando en realidad quiere decir «borrow from you», al enviar correos."
        )
        self.assertIsNone(result)

    def test_document_medium_requires_matching_intent_terms_and_frequency(self):
        source = ("En las notas para confirmar citas escribo «next day» cuando quería escribir "
                  "«next week». Me ocurre tres de cada diez veces que intento confirmar una cita.")
        text = ("Escribe «next day» cuando quería escribir «next week». "
                "Le ocurre tres de cada diez veces que intenta confirmar una cita.")
        def restore(value):
            return spanish_fields(source, value, "Fechas", "progress")[0]
        self.assertEqual(restore(text), "En las notas, escribe" + text.removeprefix("Escribe"))
        self.assertEqual(restore(restore(text)), restore(text))
        for altered in (text.replace("tres", "cuatro"), text.replace("next day", "next year"),
                        text.replace("confirmar", "cancelar"), text.replace(". Le", " al enviar correos. Le"),
                        text.replace("tres", "aproximadamente tres")):
            self.assertEqual(restore(altered), altered)


if __name__ == "__main__":
    unittest.main()
