import unittest

from ai.tutor.openai_responder import prepare_learner_text


class ArticlePracticeTests(unittest.TestCase):
    question = "Give me three gaps to practise articles (a, an, the)."
    isolated = "Fill the gaps.\n1. I saw ___ owl.\n2. She read ___ book.\n3. We visited ___ museum."

    def test_reference_needs_more_than_a_repeated_word(self):
        text = "1. He wanted ___ bag.\n2. He bought ___ bag.\n3. I saw ___ bag."
        for request in (self.question + " Make the reference back clear.",
                        "Dame tres huecos para practicar artículos a, an y the con el mismo objeto."):
            result, checks = prepare_learner_text(request, text)
            self.assertEqual(checks, ("article_practice",))
            self.assertIn("I had just picked", result)
            self.assertEqual(result.count("___"), 3)
            self.assertEqual(prepare_learner_text(request, result), (result, ()))

    def test_no_prior_reference_and_unstructured_short_list(self):
        for text in ("1. ___ pencil is on the desk.\n2. I found ___ book.\n3. ___ pencil is red.",
                     "I picked ___ apple. I ate ___ apple."):
            reply, checks = prepare_learner_text(self.question, text)
            self.assertEqual(checks, ("article_practice",))
            self.assertEqual(reply.count("___"), 3)

    def test_explicit_gap_count_repairs_missing_and_extra_rows(self):
        for request, text, count in (
            (self.question.replace("three", "two"), self.isolated, 2),
            (self.question, self.isolated.rsplit("\n", 1)[0], 3),
            ("Dame cuatro huecos para practicar artículos a, an y the.", self.isolated, 4),
        ):
            result, checks = prepare_learner_text(request, text)
            self.assertIn("article_practice", checks)
            self.assertEqual(result.count("___"), count)
            self.assertEqual(prepare_learner_text(request, result), (result, ()))
        packed = "1. I saw ___ dog and ___ bird.\n2. ___ dog ran off."
        self.assertEqual(prepare_learner_text(self.question, packed), (packed, ()))

    def test_gap_count_is_independent_of_line_count(self):
        reply = "1. I found ___ book and ___ map.\n2. ___ book was blue.\n3. I bought ___ pen."
        for request in (self.question + " No answers.", "Practicar artículos (a, an y the), 3 huecos sin soluciones."):
            fixed, checks = prepare_learner_text(request, reply)
            self.assertEqual(checks, ("article_practice",))
            self.assertEqual(fixed.count("___"), 3)
            self.assertEqual(prepare_learner_text(request, fixed), (fixed, ()))
        self.assertEqual(prepare_learner_text(self.question + " Include solutions.", reply), (reply, ()))

    def test_recurring_noun_does_not_resolve_another_location(self):
        reply = "1. I saw ___ dog.\n2. ___ dog ran away.\n3. I visited ___ shop opposite our school."
        self.assertEqual(prepare_learner_text(self.question, reply)[1], ("article_practice",))
        contextual = reply.replace("dog", "shop")
        self.assertEqual(prepare_learner_text(self.question, contextual), (contextual, ()))

    def test_isolated_items_become_connected_without_solutions(self):
        for request, start in ((self.question, "Fill in"),
                               ("Quiero practicar artículos (a, an y the) con tres huecos.", "Completa")):
            answer, checks = prepare_learner_text(request, self.isolated)
            self.assertEqual(checks, ("article_practice",))
            self.assertTrue(answer.startswith(start))
            self.assertIn("___ apple I had just picked", answer)
            self.assertEqual(answer.count("___"), 3)
            self.assertEqual(prepare_learner_text(request, answer), (answer, ()))

    def test_preserves_other_tasks_and_context(self):
        for query in ("Explain articles (a, an, the).", self.question + " Include answers.",
                      self.question + " Use a travel theme.", self.question.replace("three", "two or three"),
                      "Correct my exercise on articles (a, an, the)."):
            self.assertEqual(prepare_learner_text(query, self.isolated), (self.isolated, ()))
        for answer in (self.isolated.replace("book", "owl"), self.isolated.replace("owl.", "owl. It flew away."),
                       self.isolated.replace("Fill the gaps.", "Use a, an, the or no article.")):
            self.assertEqual(prepare_learner_text(self.question, answer), (answer, ()))
