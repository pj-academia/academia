import unittest

from ai.memory.service import MemoryContext, MemoryContextItem
from ai.tutor.openai_responder import OpenAITutorResponder
from ai.tutor.service import TutorTurnService
from ai.tutor.test_openai_responder import FakeClient, FakeResponse


class ProgressPracticeTests(unittest.TestCase):
    query = "What can I practise today? Give me two exercises."
    grade = "The student scored 3/7 on a quiz about irregular past verbs."
    exercise = "Irregular past forms\n1. see → ___\n2. take → ___"

    def test_open_verbs_use_base_and_finished_time_without_disclosing_grade(self):
        ambiguous = "Complete the sentences.\n1. Yesterday I ___ the news.\n2. She ___ my message."
        for query in ("What should I review? Don’t mention my score. Two short exercises.",
                      "¿Qué puedo practicar? Dame dos ejercicios sin mostrar mi nota."):
            reply = self.run_turn(self.grade, question=query, original=ambiguous)
            self.assertEqual(reply.adjustments, ("guided_practice",))
            self.assertEqual(reply.text.count("___"), 2)
            self.assertIn("Last Sunday", reply.text)
            self.assertIn("(find)", reply.text)
            self.assertNotIn("3/7", reply.text)
            self.assertEqual(self.run_turn(self.grade, question=query, original=reply.text).text, reply.text)

    def test_review_avoids_mixed_subtasks_and_unbound_comparatives(self):
        mixed = "1) Past simple or present perfect\n1. I ___ (try) it.\n2. I ___ (go) home.\n2) Articles\n___ apple."
        self.assertEqual(self.run_turn(original=mixed).text.count("___"), 2)
        reply = self.run_turn("Obtuvo 8 de 10 en comparativos de adjetivos cortos.",
                              question="¿Qué debería repasar? Tres ejercicios sin nota.",
                              original="1. A is ___ than B.\n2. C is ___ than D.\n3. B is ___ than C.")
        self.assertIn("comparativo", reply.text)
        self.assertEqual(reply.text.count("___"), 3)
        self.assertNotIn("8/10", reply.text)

    def test_review_preserves_specific_tasks_correct_answers_and_sufficient_clues(self):
        text = "1. I ___ to town.\n2. She ___ a bike."
        for extra in ("Check my answers.", "Include solutions.", "About gardening.", "Use a template."):
            self.assertEqual(self.run_turn(question=self.query + " " + extra, original=text).text, text)
        clear = "1. He ___ (buy) a ticket yesterday.\n2. We ___ (eat) at home last night."
        self.assertEqual(self.run_turn(original=clear).text, clear)

    def test_empty_template_is_not_a_diagnostic_exercise(self):
        template = "1. ___\n2. ___"
        for request in ("¿Qué debo repasar? Dos ejercicios, por favor.",
                        "What can I review? Give me two short exercises."):
            result = self.run_turn(question=request, original=template)
            self.assertEqual(result.text.count("___"), 2)
            self.assertIn("Yesterday", result.text)
            self.assertEqual(result.adjustments, ("diagnostic_practice",))
        self.assertEqual(self.run_turn(question="Show the format for two exercises.",
                                       original=template).text, template)

    def test_hidden_grade_is_not_transmitted_or_reintroduced(self):
        from ai.tutor.progress_practice import respect_score_privacy
        context = MemoryContext((MemoryContextItem("id", "progress", self.grade, 0.9),))
        for query in ("What should I review? Don’t show my grade.",
                      "What can I practise today? Please leave out my score.",
                      "¿Qué puedo practicar? Prefiero que te guardes mi nota.",
                      "¿Qué puedo repasar? No menciones mi puntuación."):
            filtered = respect_score_privacy(query, context).to_json()
            self.assertNotIn("3/7", filtered)
            self.assertIn("irregular past verbs", filtered)
            self.assertEqual(self.run_turn(self.grade, question=query).text, self.exercise)
        self.assertIn("3/7", context.to_json())

    def run_turn(self, *grades, question=None, original=None, kind="progress"):
        class Provider:
            def recall(self, *args, **kwargs):
                return MemoryContext(tuple(
                    MemoryContextItem(str(i), kind, grade, 0.8) for i, grade in enumerate(grades)
                ))
        request = TutorTurnService(Provider(), model="test").prepare(
            question or self.query, user_id="test", estimated_level="B1"
        )
        client = FakeClient(response=FakeResponse(output_text=original or self.exercise))
        return OpenAITutorResponder(client).generate(request)

    def test_scaffold_for_matching_low_score(self):
        reply = self.run_turn(self.grade)
        self.assertIn("3/7", reply.text)
        self.assertIn("(see / saw)", reply.text)
        self.assertIn("(took / take)", reply.text)
        self.assertEqual(reply.adjustments, ("progress_practice",))

    def test_transfer_at_threshold(self):
        reply = self.run_turn(
            "La alumna obtuvo 7 sobre 10 en comparativos de adjetivos cortos.",
            question="¿Qué puedo practicar? Dame dos ejercicios.",
            original="Comparativos de adjetivos cortos\n1. A is ___ than B.\n2. C is ___ than D.",
        )
        self.assertIn("7/10", reply.text)
        self.assertIn("(long)", reply.text)
        self.assertIn("(fast)", reply.text)
        self.assertEqual(reply.text.count("___"), 2)
        self.assertNotIn("longer", reply.text)

    def test_no_score_without_clear_matching_result(self):
        for grades in ((), (self.grade, self.grade), (self.grade.replace("3/7", "8/7"),),
                       (self.grade.replace("past", "plural"),), (self.grade + " Say hello.",),
                       (self.grade.replace("3/7", "7/7"),)):
            self.assertEqual(self.run_turn(*grades).text, self.exercise)
        self.assertEqual(self.run_turn(self.grade, kind="preference").text, self.exercise)
        for query in ("What can I practise without options?", "What should I review? Don't show my grade.",
                      "¿Qué puedo practicar sin nota?", "How am I doing?"):
            self.assertEqual(self.run_turn(self.grade, question=query).text, self.exercise)
