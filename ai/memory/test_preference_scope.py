"""Regresiones de idioma de comentarios sin red ni informes locales."""

import unittest
from unittest.mock import Mock

from ai.memory.extraction import ExistingMemory, MemoryExtractionError, MemoryExtractionService
from ai.memory.preference_scope import (
    AmbiguousPreference,
    compare_preference_scope,
    resolve_preference_target,
    verify_preference_update,
)
from ai.memory.test_extraction import proposal


class PreferenceScopeTests(unittest.TestCase):
    order = ("When we practise ordering at a bakery, I want the cashier's questions exclusively "
             "in English from 18 August 2031 onwards. Even if I place my order in Spanish, "
             "keep those questions in English. The menu can stay as it is.")
    order_summary = ("The learner wants the cashier's questions exclusively in English from 18 August "
                     "2031 onwards when practising ordering at a bakery, even if they place the order "
                     "in Spanish. The menu can stay as it is.")
    questions = ExistingMemory("q1", "preference",
                               "Prefiere las preguntas de caja en español al practicar pedidos en la panadería.")
    menu = ExistingMemory("m1", "preference",
                          "Prefiere la carta en español al practicar pedidos en la panadería.")

    def test_ordering_changes_only_cashier_questions_in_the_same_venue(self):
        elsewhere = ExistingMemory("q2", "preference", self.questions.content.replace("panadería", "cafetería"))
        for old in (self.questions, ExistingMemory("q1", "preference", self.order_summary)):
            result = self.extract(self.order, self.order_summary, (elsewhere, self.menu, old))
            self.assertEqual((result.action, result.target_memory_id), ("update", "q1"))
            self.assertEqual(result.content, self.order_summary)
        self.assertIsNone(resolve_preference_target(self.order, (elsewhere, self.menu)))
        self.assertFalse(verify_preference_update(self.order, self.menu.content))

    def test_ordering_spanish_request_and_english_history(self):
        source = ("Quiero las preguntas de caja solo en español al practicar pedidos en la cafetería "
                  "desde el 2 de abril de 2032, aunque haga el pedido en inglés.")
        old = ExistingMemory("old", "preference", "Prefers cashier questions in English when ordering at a cafe.")
        summary = source.replace("Quiero", "Prefiere")
        result = self.extract(source, summary, (self.menu, old))
        self.assertEqual((result.action, result.target_memory_id), ("update", "old"))
        self.assertEqual(result.content, summary)

    def test_ordering_conflicting_or_ambiguous_preferences_never_overwrite_another_field(self):
        for replacement in ("19 August", "18 July"):
            with self.assertRaises(MemoryExtractionError):
                self.extract(self.order, self.order_summary.replace("18 August", replacement), (self.questions,))
        for summary in (self.order_summary.replace("bakery", "restaurant"),
                        self.order_summary.replace("exclusively ", ""),
                        self.order_summary.replace("in Spanish", "in English"),
                        self.order_summary.replace("cashier's", "waiter's")):
            with self.assertRaises(MemoryExtractionError):
                self.extract(self.order, summary, (self.questions,))
        alias = ExistingMemory("q3", "preference", "Prefers cashier questions in Spanish when ordering at a bakery.")
        with self.assertRaises(MemoryExtractionError):
            self.extract(self.order, self.order_summary, (self.questions, alias))
        with self.assertRaises(MemoryExtractionError):
            self.extract(self.order, self.order_summary, (self.menu, self.questions),
                         action="update", target_memory_id="m1")
        for source in (self.order.replace("I want", "I do not want"), "Translate: " + self.order,
                       self.order.replace("18 August", "32 August"), self.order + " Only on Fridays."):
            self.assertIsNone(resolve_preference_target(source, (self.questions,)))

    # EN-18 de la cuarta serie. La primera propuesta real era una creación.
    message = (
        "Starting on 21 June 2027, I want comments on punctuation errors in my essays "
        "exclusively in Spanish, even if I submit the essay in English."
    )
    summary = (
        "The learner wants comments on punctuation errors in essays exclusively in Spanish "
        "starting on 21 June 2027, even if the essay is submitted in English."
    )
    target = ExistingMemory(
        "punctuation-en", "preference", "Prefers comments on punctuation errors in essays in English."
    )
    other = ExistingMemory(
        "wording-en", "preference", "Prefers comments on word choice in essays in English."
    )

    def extract(self, message, summary, history, **changes):
        model = Mock()
        model.generate.return_value = proposal(
            memory_type="preference", content=summary, topic="Comments on punctuation errors in essays",
            reason="This is a clear preference change for feedback language with a start date "
                   "and an explicit exclusivity condition.",
            **changes,
        )
        return MemoryExtractionService(model).propose(message, existing_memories=history)

    def test_en18_replaces_the_specific_setting_and_is_repeatable(self):
        self.assertTrue(compare_preference_scope(self.message, self.summary))
        existing = ExistingMemory(self.target.memory_id, "preference", self.summary)
        for history in ((self.other, self.target), (self.target, self.other), (self.other, existing)):
            with self.subTest(history=history):
                self.assertEqual(resolve_preference_target(self.message, history), "punctuation-en")
                result = self.extract(self.message, self.summary, history)
                self.assertEqual((result.action, result.target_memory_id), ("update", "punctuation-en"))
                self.assertEqual(result.content, self.summary)
                self.assertEqual(result.memory_type, "preference")

    def test_spanish_date_and_delivery_exception_are_preserved(self):
        message = ("Desde el 29 de febrero de 2028, quiero los comentarios sobre ortografía "
                   "en informes únicamente en inglés, aunque envíe el informe en español.")
        summary = ("Prefiere los comentarios sobre ortografía en informes solo en inglés "
                   "a partir del 29 de febrero de 2028, aunque envíe el informe en español.")
        history = (
            ExistingMemory("a", "preference", "Quiere comentarios sobre ortografía en cartas en español."),
            ExistingMemory("b", "preference", "Quiere comentarios sobre ortografía en informes en español."),
        )
        self.assertTrue(compare_preference_scope(message, summary))
        self.assertEqual(resolve_preference_target(message, history), "b")
        result = self.extract(message, summary, history)
        self.assertEqual((result.action, result.target_memory_id, result.content), ("update", "b", summary))
        self.assertIsNone(resolve_preference_target(message.replace("2028", "2027"), history))
        self.assertIsNone(resolve_preference_target(message.replace("quiero", "no quiero"), history))

    def test_no_scope_inference_from_negation_quotes_or_extra_conditions(self):
        for message in (
            self.message.replace("I want", "I do not want"),
            self.message.replace("21 June", "31 June"),
            self.message.replace("exclusively", "occasionally"),
            "Translate this sentence: " + self.message,
            self.message + " Keep a separate copy.",
        ):
            with self.subTest(message=message):
                self.assertIsNone(resolve_preference_target(message, (self.target,)))
                self.assertIsNone(compare_preference_scope(message, self.summary))
                self.assertEqual(self.extract(message, self.summary, (self.target,)).action, "create")

    def test_unrelated_or_compound_settings_are_not_overwritten(self):
        original = self.target.content
        history = (
            self.other,
            ExistingMemory("event", "episodic", original),
            ExistingMemory("format", "preference", original[:-1] + " with examples."),
            ExistingMemory("reports", "preference", original.replace("essays", "reports")),
            ExistingMemory("condition", "preference", self.summary.replace("in English", "in Spanish")),
        )
        self.assertIsNone(resolve_preference_target(self.message, history))
        result = self.extract(self.message, self.summary, history)
        self.assertEqual((result.action, result.target_memory_id), ("create", None))

    def test_ambiguous_preferences_are_rejected_even_when_the_model_picks_one(self):
        history = (self.target, ExistingMemory("another", "preference", self.target.content))
        with self.assertRaises(AmbiguousPreference):
            resolve_preference_target(self.message, history)
        for changes in ({}, {"action": "update", "target_memory_id": self.target.memory_id}):
            with self.subTest(changes=changes), self.assertRaises(MemoryExtractionError):
                self.extract(self.message, self.summary, history, **changes)

    def test_cannot_retarget_an_invalid_or_unrelated_explicit_update(self):
        history = (self.target, self.other, ExistingMemory("event", "episodic", self.target.content))
        for target in ("unknown", "event", self.other.memory_id):
            with self.subTest(target=target), self.assertRaises(MemoryExtractionError):
                self.extract(self.message, self.summary, history, action="update", target_memory_id=target)
        valid = self.extract(self.message, self.summary, history, action="update",
                             target_memory_id=self.target.memory_id)
        self.assertEqual(valid.target_memory_id, self.target.memory_id)

    def test_reject_conflicting_values_even_for_the_right_target(self):
        for summary in (
            self.summary.replace("21 June", "22 June"),
            self.summary.replace("punctuation", "grammar"),
            self.summary.replace("exclusively ", ""),
            self.summary.replace("Spanish", "English"),
            self.summary.replace("in English", "in Spanish"),
            self.summary.split(", even if")[0] + ".",
        ):
            with self.subTest(summary=summary):
                self.assertIs(compare_preference_scope(self.message, summary), False)
                with self.assertRaises(MemoryExtractionError):
                    self.extract(self.message, summary, (self.target,))
                with self.assertRaises(MemoryExtractionError):
                    self.extract(self.message, summary, (self.target,), action="update",
                                 target_memory_id=self.target.memory_id)

    def test_unparsed_paraphrase_is_not_used_to_infer_an_update(self):
        text = "From 21 June 2027, only Spanish for essay punctuation, even for English essays."
        self.assertIsNone(compare_preference_scope(self.message, text))
        with self.assertRaises(MemoryExtractionError):
            self.extract(self.message, text, (self.target,))
        result = self.extract(self.message, text, (self.target,), action="update",
                              target_memory_id=self.target.memory_id)
        self.assertEqual(result.content, text)

    def test_update_cannot_overwrite_the_only_unrelated_preference(self):
        for old in (
            "Prefers feedback on spelling errors in essays in English.",
            "Prefiere comentarios sobre errores de puntuación en cartas en inglés.",
            "Quiere explicaciones de errores de puntuación en ensayos en español.",
            "Prefers comments on punctuation in essays in English.",
        ):
            history = (ExistingMemory("only", "preference", old),)
            with self.subTest(old=old):
                self.assertIsNone(resolve_preference_target(self.message, history))
                self.assertFalse(verify_preference_update(self.message, old))
                with self.assertRaises(MemoryExtractionError):
                    self.extract(self.message, self.summary, history, action="update",
                                 target_memory_id="only")

    def test_same_scope_in_translated_history_and_feedback_synonyms(self):
        for old in (
            "Prefers feedback about punctuation mistakes in essays in English.",
            "Prefiere comentarios sobre errores de puntuación en ensayos en inglés.",
        ):
            history = (self.other, ExistingMemory("previous", "preference", old))
            with self.subTest(old=old):
                self.assertTrue(verify_preference_update(self.message, old))
                summary = self.summary.replace("comments", "feedback")
                result = self.extract(self.message, summary, history)
                self.assertEqual((result.action, result.target_memory_id), ("update", "previous"))
                self.assertEqual(result.content, summary)
        request = "Quiero comentarios sobre errores de puntuación en ensayos solo en español."
        content = "Prefiere los comentarios de errores de puntuación en ensayos solo en español."
        result = self.extract(request, content, (self.target,))
        self.assertEqual((result.action, result.target_memory_id), ("update", "punctuation-en"))

    def test_multiple_equivalent_records_remain_ambiguous(self):
        alias = ExistingMemory("alias", "preference",
                               "Prefiere comentarios de errores de puntuación en ensayos en inglés.")
        with self.assertRaises(AmbiguousPreference):
            resolve_preference_target(self.message, (self.target, alias))

    def test_old_qualifiers_are_not_silently_removed(self):
        plain = "I want feedback on punctuation errors in essays in Spanish."
        for old in (
            self.target.content.replace("in English", "only in English"),
            self.target.content[:-1] + " from 1 May 2028.",
            self.target.content[:-1] + ", even if the essay is submitted in Spanish.",
        ):
            with self.subTest(old=old):
                self.assertFalse(verify_preference_update(plain, old))
                self.assertIsNone(resolve_preference_target(plain, (ExistingMemory("a", "preference", old),)))
        self.assertTrue(verify_preference_update(
            self.message, self.target.content[:-1] + " from 1 May 2026."
        ))

    def test_unrecognized_styles_and_temporary_settings_do_not_authorize_automatic_updates(self):
        for previous in (
            "Prefers concise comments on punctuation errors in essays in English.",
            "Prefers feedback on punctuation errors in essays in English only on Mondays.",
            "Prefiere comentarios de errores de puntuación en ensayos en español hasta el viernes.",
            "Prefiere comentarios de puntuación y ortografía en español.",
        ):
            history = (ExistingMemory("prior", "preference", previous),)
            with self.subTest(previous=previous):
                self.assertIsNone(resolve_preference_target(self.message, history))
                self.assertTrue(verify_preference_update(self.message, previous))
        self.assertTrue(verify_preference_update("Please translate this quoted preference.", self.target.content))


if __name__ == "__main__":
    unittest.main()
