import unittest

from ai.tutor.grammar_feedback import check_grammar_feedback, localize_article_reasons


class GrammarFeedbackTests(unittest.TestCase):
    def test_article_correction_keeps_the_english_sentences(self):
        request = "Corrige y explica. 1. I saw a eagle. 2. They bought an ukulele."
        original = ("1. I saw an eagle.\n**Reason:** Eagle begins with a vowel sound.\n"
                    "2. They bought a ukulele.\nReason: It begins with the /j/ sound.")
        result = localize_article_reasons(request, original)
        self.assertIn("I saw an eagle.", result)
        self.assertIn("sonido vocálico", result)
        self.assertIn("sonido consonántico", result)
        self.assertEqual(localize_article_reasons(request + " En inglés.", original), original)
        self.assertEqual(localize_article_reasons("Corrige mi escrito.", original), original)

    def test_say_tell_explanation_cannot_reject_an_optional_listener(self):
        query = "What is the difference between say and tell?"
        source = "Examples:\n- ❌ She **told** a story.  \n  → Missing listener."
        result = check_grammar_feedback(query, source)
        self.assertIn("She told a story.", result)
        self.assertIn("She told me a story.", result)
        self.assertNotIn("Missing listener", result)
        self.assertEqual(check_grammar_feedback(query, result), result)
        other = "- ❌ She told a story me."
        self.assertEqual(check_grammar_feedback(query, other), other)

    def test_translation_keeps_both_examples_and_explains_the_listener_once(self):
        query = "¿Puedo traducir las dos frases con tell?"
        source = "They told a lie. They told their parents a lie."
        result = check_grammar_feedback(query, source)
        self.assertIn(source, result)
        self.assertIn("el destinatario es opcional", result)
        self.assertEqual(check_grammar_feedback(query, result), result)

    def test_isolated_duration_cannot_prove_the_learners_answer_wrong(self):
        examples = (
            ("Is my answer wrong? 'She ___ (teach) maths for ten years.' "
             "Simple past or present perfect?", "taught", "has taught"),
            ("Elegí past simple en «We ___ (be) friends for 18 months». "
             "¿Por qué es incorrecto frente al present perfect?", "were", "have been"),
            ("Is past simple wrong in “I ___ (live) abroad for three months”? "
             "My other option was present perfect.", "lived", "have lived"),
        )
        for question, past, perfect in examples:
            with self.subTest(question=question):
                result = check_grammar_feedback(question, "Incorrect.")
                self.assertIn(f"**{past}**", result)
                self.assertIn(f"**{perfect}**", result)
                self.assertNotIn("Incorrect.", result)

    def test_does_not_override_time_clues_or_solve_a_new_exercise(self):
        for question in (
            "Is 'They ___ (work) here for ten years' wrong? They still work here. "
            "Past simple or present perfect?",
            "Is 'He ___ (teach) for two years before he moved' correct? "
            "Past simple or present perfect?",
            "Make a new exercise like «I ___ (play) chess for ten years» with "
            "past simple and present perfect.",
            "Please fix the spelling of 'I had a puppy for two years'.",
            "Give me a say and tell quiz using 'They said her that it was late'.",
        ):
            with self.subTest(question=question):
                self.assertEqual(check_grammar_feedback(question, "original"), "original")

    def test_keeps_the_listener_when_rewriting_indirect_speech(self):
        query = "Please correct “Lucy said them that it was late.” Use both say and tell."
        result = check_grammar_feedback(query, "Lucy told them that it was late.")
        self.assertIn("Lucy said to them that it was late.", result)
        self.assertIn("Lucy told them that it was late.", result)
        self.assertEqual(check_grammar_feedback(query, result), result)
