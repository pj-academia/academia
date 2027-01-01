"""Comprobaciones del material de contraste sin llamadas al modelo."""

import re
import unittest

from ai.tutor.tense_practice import add_tense_instruction, ensure_clear_tense_practice


class TensePracticeTests(unittest.TestCase):
    request = "Can we practise the simple past and present perfect with gap-fill sentences?"
    unclear = "1. I ___ (sing) a lot this month.\n2. I ___ (sing) in May 2023."

    def test_missing_instructions_are_added_once_in_the_requested_language(self):
        text = "1. We ___ (meet) yesterday.\n2. I ___ (own) this house since 2017."
        for query, prefix in ((self.request, "Use the simple past"),
                              ("¿Qué debería repasar? Dos ejercicios.", "Completa con el pasado")):
            answer = add_tense_instruction(query, text)
            self.assertTrue(answer.startswith(prefix))
            self.assertTrue(answer.endswith(text))
            self.assertEqual(add_tense_instruction(query, answer), answer)
        for query in ("Corrige mis ejercicios de past simple y present perfect.",
                      self.request + " Only the sentences.", "Give me two translation exercises."):
            self.assertEqual(add_tense_instruction(query, text), text)

    def test_repair_keeps_intro_and_response_template_and_respects_topic(self):
        intro = "Completa con past simple o present perfect.\r\n\r\n"
        exercise = "1. We ___ in the shop.\r\n2. I ___ him for a year.\r\n3. I ___ the files."
        footer = "\r\n\r\nContesta así:\r\n1. ___\r\n2. ___\r\n3. ___"
        request = "Dame tres frases de trabajo para completar con pasado simple o presente perfecto."
        result = ensure_clear_tense_practice(request, intro + exercise + footer)
        self.assertTrue(result.startswith(intro))
        self.assertTrue(result.endswith(footer))
        body = result[len(intro):-len(footer)]
        self.assertIn("manager", body)
        self.assertEqual(len(body.split("\r\n")), 3)
        self.assertEqual(len(re.findall(r"___ \([a-z]+\)", body)), 3)
        self.assertEqual(ensure_clear_tense_practice(request, result), result)

    def test_missing_time_signals_or_all_closed_periods_are_replaced(self):
        closed = "1. We ___ (dance) yesterday.\n2. We ___ (read) last Friday."
        for text in (self.unclear, closed, "1. I ___ (go) last week.\n2. I ___ (work) for a year."):
            result = ensure_clear_tense_practice(self.request + " About leisure, no answers.", text)
            self.assertIn("guitar", result)
            self.assertIn("since 2018", result)
            self.assertIn("last Saturday", result)
            self.assertEqual(result.count("___"), 2)

    def test_preserves_clear_items_and_no_extra_hints(self):
        text = "1. I ___ (meet) Lea yesterday.\n2. We ___ (know) her since 2017."
        self.assertEqual(ensure_clear_tense_practice(self.request, text), text)

    def test_since_as_a_reason_and_never_do_not_select_a_tense(self):
        for item in ("She ___ (never/try) sushi.", "Since it was dark, I ___ (go) inside.",
                     "I ___ (live) here since 2020.", "We ___ (work) here for six months."):
            result = ensure_clear_tense_practice(self.request, "1. He ___ (go) yesterday.\n2. " + item)
            self.assertNotIn(item, result)
            self.assertIn("still", result)

    def test_all_supported_lengths_cover_both_tenses(self):
        for count in range(2, 7):
            with self.subTest(count=count):
                generated = "\n".join(f"{n}. We ___ on holiday." for n in range(1, count+1))
                result = ensure_clear_tense_practice(self.request, generated)
                self.assertEqual(len(result.splitlines()), count)
                self.assertEqual(len(re.findall(r"___ \([a-z]+\)", result)), count)
                self.assertIn("in 2020", result)
                self.assertIn("since", result)
                self.assertEqual(ensure_clear_tense_practice(self.request, result), result)

    def test_leaves_other_tasks_and_corrections_intact(self):
        for query in (
            "Give me a past simple exercise.",
            "Can we practise past simple and present perfect continuous?",
            "Corrige mi ejercicio de past simple y present perfect.",
            "Explain the present perfect and past simple.",
            self.request + " Please show the answers.",
            self.request + " Multiple choice, please.",
        ):
            with self.subTest(query=query):
                self.assertEqual(ensure_clear_tense_practice(query, self.unclear), self.unclear)
        for text in (
            self.unclear.replace("\n", "\nA. sang  B. have sung\n"),
            self.unclear.replace("\n", "\nNotice the verb form.\n"),
            self.unclear.replace("sing", "___"),
            "1. ___\n2. ___",
        ):
            self.assertEqual(ensure_clear_tense_practice(self.request, text), text)
