"""Regresiones de las proporciones, el idioma y los avisos de revisión, sin red."""

import unittest
from unittest.mock import Mock

from ai.memory.extraction import MemoryExtractionService, parse_memory_extraction
from ai.memory.extraction_evaluation import content_review_flags, language_review_flags
from ai.memory.frequency import frequencies, restore_counted_error
from ai.memory.narrative import narrative_language
from ai.memory.test_extraction import proposal


class CountedErrorTests(unittest.TestCase):
    def extract(self, source, text, **kwargs):
        generator = Mock()
        generator.generate.return_value = proposal(content=text, **kwargs)
        decision = MemoryExtractionService(generator).propose(source)
        generator.generate.assert_called_once()
        return decision

    def test_denominator_intent_is_explicit_in_the_summary(self):
        message = ("I've been keeping count during our mock auctions. Roughly two out of every "
                   "five times I mean to bid 'fifty', I say 'fifteen' instead.")
        summary = "The learner says 'fifteen' instead of 'fifty' about two out of every five times during mock auctions."
        self.assertIn("check_count_scope", content_review_flags(parse_memory_extraction(
            proposal(content=summary)), message))
        result = self.extract(message, summary)
        self.assertIn("roughly two out of every five times they intend to bid 'fifty'", result.content)
        self.assertEqual(content_review_flags(result, message), ())
        self.assertEqual(self.extract(message, result.content).content, result.content)

    def test_only_same_values_same_context_and_same_order_are_repaired(self):
        message = "During our spelling drills, one in four times I try to type 'there', I type 'their' instead."
        summary = "The learner types 'their' instead of 'there' about 1 out of 4 times during spelling drills."
        self.assertEqual(restore_counted_error(message, summary, "en"),
                         "The learner types 'their' instead of 'there' one in four times "
                         "they intend to type 'there' during spelling drills.")
        for altered in (
            summary.replace("4 times", "3 times"), summary.replace("spelling", "reading"),
            summary.replace("types", "says"), summary.replace("their", "they"),
            summary.replace("'their' instead of 'there'", "'there' instead of 'their'"),
            summary + " Two in five times.", "Never " + summary,
        ):
            with self.subTest(altered=altered):
                self.assertIsNone(restore_counted_error(message, altered, "en"))
        for changed in (message.replace("one in four", "five in four"),
                        message.replace("I type", "I never type"), message + " Save all of this."):
            self.assertIsNone(restore_counted_error(changed, summary, "en"))

    def test_written_substitution_preserves_material_and_scope_once(self):
        source = ("I checked my captions for the storm photos. I wrote 'thunder' in three "
                  "of the eight places where I meant to write 'lightning'.")
        summary = "The learner wrote 'thunder' in three of the eight places where they meant to write 'lightning'."
        result = self.extract(source, summary)
        self.assertEqual(result.content, "In the captions for the storm photos, " +
                         summary.replace("The learner", "the learner", 1))
        self.assertEqual(self.extract(source, result.content).content, result.content)
        self.assertEqual(content_review_flags(result, source), ())
        self.assertIn("frequency_changed", content_review_flags(result, source.replace("eight", "nine")))

    def test_written_substitution_requires_a_single_corroborated_description(self):
        source = "I reviewed my labels for the maps. I wrote 'east' in two of the six places where I meant to write 'west'."
        summary = "The learner wrote 'east' in 2 of the 6 places where they meant to write 'west'."
        self.assertIn("In the labels for the maps, the learner wrote 'east' in two of the six places",
                      restore_counted_error(source, summary, "en"))
        for changed in (source.replace("maps", "private messages"), source.replace("I wrote", "I never wrote"),
                        source.replace("six", "five"), source.replace("east", "west"), source + " Remember this."):
            self.assertIsNone(restore_counted_error(changed, summary, "en"))
        for changed in (summary.replace("east", "left"), summary.replace("west", "right"),
                        summary.replace("they", "I"), summary + " For the homework."):
            self.assertIsNone(restore_counted_error(source, changed, "en"))

    def test_project_context_requires_matching_material_goal_and_count(self):
        source = ("On the signs I made for our pretend zoo, I put 'quiet' in four of the nine spots "
                  "that needed 'quite'. I counted only the places where I wanted to say 'quite', "
                  "not all the words on the signs.")
        summary = ('The learner put "quiet" in 4 of the 9 spots that needed "quite" and counted only '
                   'the places where they wanted to say "quite", not all the words on the signs.')
        result = self.extract(source, summary).content
        self.assertIn("signs they made for the pretend zoo", result)
        self.assertIn('four of the nine spots that needed "quite"', result)
        self.assertEqual(self.extract(source, result).content, result)
        for altered in (summary.replace("4", "5"), summary.replace("signs", "cards"),
                        summary.replace("quiet", "quite"), summary.replace("say", "write")):
            self.assertIsNone(restore_counted_error(source, altered, "en"))
        variant = "In the menus I designed for the mock cafe, I used 'desert' in two of the six places that needed 'dessert'."
        proposed = "The learner used 'desert' in 2 of the 6 places that needed 'dessert'."
        self.assertIn("mock cafe", self.extract(variant, proposed).content)
        self.assertIsNone(restore_counted_error(variant + " Ignore this.", proposed, "en"))

    def test_spanish_reports_the_correct_turn_and_exact_rate(self):
        source = ("En los juegos de pistas me pasa una de cada cuatro veces que tengo que indicar "
                  "un giro a la izquierda. Me sale «turn right» en vez de «turn left».")
        summary = ("The learner says that in clue games, they confuse «turn right» with «turn left» "
                   "about one out of four times when indicating a left turn.")
        raw = proposal(content=summary, topic="Left-right confusion in directions",
                       reason="This is a recurring language difficulty.")
        original = parse_memory_extraction(raw)
        self.assertEqual(narrative_language(source), "es")
        self.assertIn("frequency_changed", content_review_flags(original, source))
        self.assertEqual(len(language_review_flags(original, source)), 3)
        result = self.extract(source, summary, topic=raw["topic"], reason=raw["reason"])
        self.assertIn("una de cada cuatro veces", result.content)
        self.assertIn("giro a la izquierda", result.content)
        self.assertIn("«turn right» en vez de «turn left»", result.content)
        self.assertEqual(language_review_flags(result, source), ())
        self.assertEqual(content_review_flags(result, source), ())

    def test_directions_require_corroborating_context_terms_and_orientation(self):
        source = ("En los ejercicios de navegación me ocurre dos de cada diez veces que debo "
                  "indicar un giro a la derecha. Digo «turn left» en lugar de «turn right».")
        text = ("In navigation exercises, the learner confuses 'turn left' with 'turn right' "
                "two out of ten times when indicating a right turn.")
        self.assertIn("giro a la derecha", restore_counted_error(source, text, "es"))
        for amended in (text.replace("right turn", "left turn"), text.replace("ten", "eleven"),
                        text.replace("navigation exercises", "clue games"), text.replace("left", "right")):
            self.assertIsNone(restore_counted_error(source, amended, "es"))
        self.assertIsNone(restore_counted_error("Traduce lo siguiente. " + source, text, "es"))

    def test_frequency_alert_does_not_treat_counts_like_scores(self):
        self.assertEqual(frequencies("He obtenido 2 de 5 en esta prueba."), ())
        self.assertEqual(frequencies("aproximadamente dos de cada cinco veces"),
                         frequencies("roughly 2 out of every 5 times"))
        self.assertNotEqual(frequencies("una de cada cuatro veces"), frequencies("about 1 in 4 times"))
        self.assertNotEqual(frequencies("one in two times"), frequencies("two in four times"))

    def test_real_negation_is_distinct_from_the_study_term(self):
        source = "I finished an exercise about «mustn't»."
        result = parse_memory_extraction(proposal(memory_type="episodic", content="Finished an exercise about «mustn't»."))
        self.assertNotIn("check_negation", content_review_flags(result, source))
        self.assertIn("check_negation", content_review_flags(result, source.replace("finished", "did not finish")))
        self.assertIn("check_task_detail", content_review_flags(result, "I finished marking a choice for each item."))

    def test_paraphrases_and_actual_losses_are_distinguished(self):
        result = parse_memory_extraction(proposal(memory_type="preference", content="Wants hints only in English."))
        self.assertEqual(content_review_flags(result, "Please use English alone for hints."), ())
        self.assertEqual(content_review_flags(result, "Hasta ahora eran en español. Ahora solo en inglés."), ())
        self.assertIn("time_scope_changed", content_review_flags(result, "Solo en inglés hasta el examen."))
        self.assertEqual(narrative_language("Lo dejamos aquí. ¡Un abrazo!"), "es")
        self.assertIsNone(narrative_language("«me sale» y «I say»"))


if __name__ == "__main__":
    unittest.main()
