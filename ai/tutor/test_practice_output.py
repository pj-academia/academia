import unittest

from ai.tutor.practice_output import hide_solved_formats
from ai.tutor.openai_responder import prepare_learner_text, TutorResponseError


class PracticeOutputTests(unittest.TestCase):
    def test_answer_key_removed_only_during_practice(self):
        exercise = "1. We need ___ umbrella.\n2. It took ___ hour."
        for request, header in (
            ("Give me two gaps without answers.", "Answer key:"),
            ("Dame un ejercicio sin soluciones.", "**Soluciones:**"),
            ("Give me two exercises.", "### Correct answers"),
            ("Necesito practicar.", "Respuestas correctas:"),
        ):
            text = exercise + "\n\n" + header + "\n1. an, 2. an"
            self.assertEqual(prepare_learner_text(request, text), (exercise, ("answer_key",)))
            for correction in ("Check my answers.", "Corrige mi ejercicio.", "Give me the solutions."):
                self.assertEqual(prepare_learner_text(correction, text), (text, ()))
        with self.assertRaises(TutorResponseError):
            prepare_learner_text("Dame un ejercicio sin soluciones.", "Soluciones: 1. an, 2. an")

    def test_second_format_cannot_leak_articles_before_the_scene(self):
        solved = "1. a  \n2. an  \n3. the"
        empty = "1. ___  \n2. ___  \n3. ___"
        reply = (
            f"Yes — send your answers like this:\n\n{empty}\n\n"
            f"For example, you can reply with:\n{solved}\n\n"
            "At ___ café near the station, I met my friend. He ordered ___ apple pie."
        )
        self.assertEqual(hide_solved_formats(reply), reply.replace(solved, empty))

    def test_format_does_not_change_choices_or_phrases(self):
        quiz = (
            "### Quiz: Irregular verbs\n\n"
            "1. Yesterday, I ___ to the store.\nA. goed\nB. went\nC. go\n\n"
            "2. She ___ a letter last night.\nA. wrote\nB. writed\nC. writes"
        )
        header = "Of course. Reply with just the letters, like this:\n\n**Format:**  \n"
        reply = header + "1. A  \n2. B  \n3. C\n\n" + quiz
        expected = header + "1. ___  \n2. ___  \n3. ___\n\n" + quiz
        self.assertEqual(hide_solved_formats(reply), expected)
        self.assertEqual(hide_solved_formats(expected), expected)

    def test_inline_and_multiline_examples_preserve_markdown(self):
        exercise = "Choose.\nA) since   B) for\n\n"
        for original, masked in (
            ("Responde así: **1. since, 2. for**", "Responde así: **1. ___, 2. ___**"),
            ("Reply with: 1 an, 2 a, 3 the...", "Reply with: 1 ___, 2 ___, 3 ___..."),
            ("Formato: `1-A` | `2-B`", "Formato: `1-___` | `2-___`"),
            ("Plantilla\r\n1) **for**\r\n2) since", "Plantilla\r\n1) **___**\r\n2) ___"),
            ("Contesta así: 1. __, 2. B", "Contesta así: 1. __, 2. ___"),
        ):
            with self.subTest(original=original):
                self.assertEqual(hide_solved_formats(exercise + original), exercise + masked)

    def test_compact_letter_format_preserves_every_choice_and_question(self):
        quiz = (
            "1. go\n   a) goed\n   b) went\n   c) gone\n\n"
            "2. eat\n   a) ate\n   b) eated\n   c) eaten\n\n"
            "3. have\n   a) haved\n   b) had\n   c) has\n\n"
        )
        for original, masked in (
            ("Reply like this: **1a, 2b, 3c**", "Reply like this: **1. ___, 2. ___, 3. ___**"),
            ("Responde así: 1A 2B 3C", "Responde así: 1. ___ 2. ___ 3. ___"),
            ("Formato:\n1B\n2A\n3c", "Formato:\n1. ___\n2. ___\n3. ___"),
            ("Reply template:\n1. B\n2. A\n3. C", "Reply template:\n1. ___\n2. ___\n3. ___"),
        ):
            with self.subTest(original=original):
                result = hide_solved_formats(quiz + original)
                self.assertEqual(result, quiz + masked)
                self.assertEqual(hide_solved_formats(result), result)

    def test_compact_numbers_require_a_real_option_not_a_suffix(self):
        for text in (
            "Reply like this: **1a, 2b, 3c**",
            "The movie was in ___.\nFormat: 3D",
            "A) yes B) no\nFormat: 2D, 3D",
            "A) yes B) no\nReply with: 1am, 2am",
            "A) yes B) no\nReply with: 1st, 2nd, 3rd",
            "A) yes B) no\nAnswer key: 1a, 2b",
        ):
            with self.subTest(text=text):
                self.assertEqual(hide_solved_formats(text), text)

    def test_template_before_single_word_question_keeps_the_verb(self):
        question = "\n\n1. go\n  a) gone\n  b) went\n"
        self.assertEqual(
            hide_solved_formats("Reply template:\n1. B" + question),
            "Reply template:\n1. ___" + question,
        )

    def test_preserves_unrelated_content_and_already_empty_templates(self):
        for text in (
            "Reply with:\n1. yes\n2. no",
            "The shop ___ at six.\nCorrect answers:\n1. closes\n2. opens",
            "Explicación con __huecos__.\nSoluciones en formato numerado: 1. a, 2. an",
            "Practice: I ___ at home.\n1. was\n2. am\n3. were",
            "She ___ busy.\nReply with:\n1. A complete sentence.\n2. The reason.",
            "Reply like this:\n1. ___\n2. ___\n\n### Quiz\n1. We ___ ready.",
            "We ___ home.\nPlantilla para responder\n1. ___  \n2. ___\n\nCorrección\n1. went",
            "Reply with:\n1. A\n2. B\n\nI have a question.",
        ):
            with self.subTest(text=text):
                self.assertEqual(hide_solved_formats(text), text)
