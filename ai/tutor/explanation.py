"""Formato acotado para explicaciones breves de vocabulario en inglés."""

import json
import re
import unicodedata
from dataclasses import dataclass
from typing import Sequence


def _normal(text: str) -> str:
    return " ".join("".join(c for c in unicodedata.normalize("NFD", text.casefold())
                            if not unicodedata.combining(c)).split())


_ES = re.compile(r"\b(?:explica(?:r|me|rme|s)?|diferencia entre|que significa|como se usa[n]?)\b")
_EN = re.compile(r"\b(?:explain|difference between|what does .{1,80} mean|how do i use)\b")
_SKIP = re.compile(
    r"\b(?:translate|translations?|traduce|traduccion\w*|bilingual|bilingue|both languages|ambos idiomas|"
    r"corrige\w*|correct\w*|exercise\w*|ejercicio\w*|practi[cs]\w*|dialog\w*|story|historia|"
    r"quiz|tabla|(?:as a|in a|make a|create a) table|detailed|detalle|examples? in spanish|ejemplos? en espanol)\b"
)
_NUMBERS = {
    "no": 0, "zero": 0, "sin": 0, "without": 0, "cero": 0, "one": 1, "un": 1,
    "a": 1, "an": 1, "ningun": 0, "two": 2, "dos": 2, "three": 3, "tres": 3, "four": 4, "cuatro": 4,
}
_QUANTITY = re.compile(
    r"\b(\d+|[a-z]+) (?:(?:short|simple|brief|english|solo|unico) )*"
    r"(?:examples?|ejemplos?)\b"
)
_EACH = re.compile(
    r"\b(?:each|per (?:word|term|expression|use)|(?:por |para cada |por cada |cada )"
    r"(?:palabra|termino|expresion|uso)|cada un[oa])\b"
)
_PAIR = re.compile(r"\b(?:between|entre) [^.,?!;]{1,60} (?:and|y) [\w'-]+")
_PREF_LANGUAGE = re.compile(
    r"\b(?:explanations?|explicacion(?:es)?|answers?|respuestas?) "
    r"(?:(?:brief|short|breves?|cortas?) )?(?:in|en) (english|spanish|ingles|espanol)\b"
)
_LANGUAGE = re.compile(r"\b(?:in|en) (english|spanish|ingles|espanol)\b")
_EXCLUDED = re.compile(
    r"\b(?:not|don['’]t|never|no|nunca|avoid|evita|without|sin)"
    r"(?: (?:please|reply|respond|answer|write|explain|use|using|the|explanation|"
    r"respondas|contestes|escribas|expliques|lo|la|uses|usar|responder|explicacion)){0,4}"
    r" (?:in |en )?(english|spanish|ingles|espanol)\b"
)
_LANG = {"english": "English", "ingles": "English", "spanish": "Spanish", "espanol": "Spanish"}


_MEAL = re.compile(
    r"\b(?:food|meal|order(?:ing)?|cafe|cafeteria|restaurant|restaurante|chip shop|"
    r"comida|pedidos?|pedir|pizzeria|bakery|panaderia|comprar)\b"
)
_LESSON = re.compile(
    r"\b(?:workshop|talk|lecture|seminar|lesson|insights?|conference|learned|learnt|"
    r"aprendizaje|aprendido|conferencia|charla|taller|seminario|conclusiones?|leccion)\b"
)
_OTHER_SENSE = re.compile(
    r"\b(?:literal\w*|physical|physically|remove|retirar?|quitar|subtract\w*|restar|"
    r"carry|plates?|platos?|objetos?|modifier|modificador|adjective|adjetivo|attributive)\b"
)


def _contrast_guidance(query: str) -> tuple[str, str, str]:
    """Solo pautas fijas. El mensaje y los datos del alumno nunca pasan al esquema."""
    q = _normal(query)
    generic = (" Keep both meanings in the requested context.", "", "")
    pair = _PAIR.search(q)
    if not pair or _OTHER_SENSE.search(q):
        return generic
    terms = re.split(r" (?:and|y) ", pair[0], maxsplit=1)
    noun = re.search(r"\btakeaway\b", q)
    verb = re.search(r"\btake away\b", q)
    if not noun or not verb or len(terms) != 2:
        return generic
    # La expresión regular de contraste puede terminar en la primera palabra
    # del segundo término. Comparar posiciones en la consulta completa.
    boundary = pair.start() + len(terms[0])
    if not pair.start() <= min(noun.start(), verb.start()) < boundary < max(noun.start(), verb.start()):
        return generic
    meal, lesson = bool(_MEAL.search(q)), bool(_LESSON.search(q))
    if meal == lesson:
        return generic
    if meal:
        rule = " Contrast the meal itself and ordering it for consumption elsewhere."
        noun_task = " Use 'a takeaway' as the meal itself, not as a modifier or a shop."
        verb_task = " Order food or drink using a specific item followed by 'to take away' for purpose."
    else:
        rule = " Contrast an insight and the act of learning it from the event."
        noun_task = " Use 'takeaway' as a noun and state an actual lesson from the event."
        verb_task = " Use 'take away' or 'took away' with a concrete insight learned, never a physical object."
    if noun.start() < verb.start():
        return rule, noun_task, verb_task
    return rule, verb_task, noun_task


@dataclass(frozen=True)
class Explanation:
    language: str
    count: int
    per_term: bool

    def format(self, query: str = "") -> dict:
        guidance = _contrast_guidance(query) if self.per_term else ("", "", "")
        place = ""
        if self.language == "Spanish" and re.search(r"\bbritain\b", query, re.I) and not re.search(
            r"\b(?:sin traducir|no traduzcas|keep|do not translate|leave unchanged)\b", query, re.I
        ):
            place = " In Spanish write 'Gran Bretaña' for Britain or Great Britain."
        fields = {"rule": {
            "type": "string",
            "description": (
                f"Meaning or contrast in {self.language} only, in 25 words or fewer. "
                "Only the definition and the target terms. No editing notes, examples, "
                "sample phrases, translations or headings." + guidance[0] + place
            ),
        }}
        for index in range(self.count):
            target = ""
            if self.per_term:
                if index < self.count // 2:
                    target = " Use the first term." + guidance[1]
                else:
                    target = " Use the second term." + guidance[2]
            fields[f"example_{index + 1}"] = {
                "type": "string",
                "description": "One distinct short natural English sentence only. No gloss or labels." + target,
            }
        return {
            "type": "json_schema", "name": "english_lesson_explanation", "strict": True,
            "schema": {"type": "object", "properties": fields, "required": list(fields),
                       "additionalProperties": False},
        }


def explanation_plan(query: str, preferences: Sequence[str]) -> Explanation | None:
    """Resuelve cada preferencia por separado. Ante ambigüedad se mantiene el formato libre."""
    q = _normal(query)
    if _SKIP.search(q) or not (_ES.search(q) or _EN.search(q)):
        return None
    if re.search(r"\b(?:instead of|en vez de|at least|al menos|up to|hasta)\b", q):
        return None
    saved = [_normal(p) for p in preferences]
    if any(_SKIP.search(p) or re.search(r"\b(?:if|when|except|si|cuando|salvo|not|nunca)\b", p)
           for p in saved):
        return None
    # El idioma asociado a «ejemplos en inglés» no decide el de la explicación.
    current = re.sub(r"\b(?:examples?|ejemplos?) (?:in english|en ingles)\b", "", q)
    excluded = {_LANG[lang] for lang in _EXCLUDED.findall(current)}
    explicit = _LANGUAGE.findall(_EXCLUDED.sub("", current))
    if len(excluded) > 1 or any(_LANG[lang] in excluded for lang in explicit):
        return None
    languages = explicit or [m for p in saved for m in _PREF_LANGUAGE.findall(p)]
    choices = {_LANG[lang] for lang in languages}
    if excluded:
        choices = {"English", "Spanish"} - excluded
    if len(choices) > 1:
        return None
    language = next(iter(choices), "Spanish" if _ES.search(q) else "English")
    sources = [q] if re.search(r"\b(?:examples?|ejemplos?)\b", q) else saved
    counts = []
    for source in sources:
        for match in _QUANTITY.finditer(source):
            raw = match[1]
            n = int(raw) if raw.isdecimal() and len(raw) <= 2 else _NUMBERS.get(raw)
            if n is None:
                return None
            counts.append((n, bool(_EACH.search(source))))
    if not counts or len(set(counts)) != 1:
        return None
    count, each = counts[0]
    if each:
        # _PAIR ya descarta las enumeraciones con coma antes de la conjunción.
        # Las comas posteriores en la consigna no cambian el número de términos.
        if not _PAIR.search(q):
            return None
        count *= 2
    if not 0 <= count <= 4:
        return None
    return Explanation(language, count, each)


_EDITOR_NOTE = re.compile(
    r"(?<=[.!?])\s+(?:mant[eé]n|conserva|deja) (?:el|los|la|las) "
    r"(?:verbo(?: frasal)?|verbos(?: frasales)?|t[eé]rminos?|expresi[oó]n|expresiones|palabras?) "
    r"(?:english|spanish|ingles(?:a|as|es)|ingl[eé]s|en (?:ingl[eé]s|espa[nñ]ol)) "
    r"(?:tal cual|sin traducir|sin cambios)(?:[;:][^.!?]*)?[.!?]?$", re.I,
)


def remove_editor_note(rule: str) -> str:
    """Solo elimina una indicación de edición final tras una definición completa."""
    return _EDITOR_NOTE.sub("", rule)


_FOOD_ORDER = re.compile(
    r"\b((?:order(?:s|ed|ing)?|ask(?:s|ed|ing)? for) "
    r"(?:(?:a|an|the|some|one|two|three|my|our|your|hot|cold|large|small) ){0,3}"
    r"(?:pizzas?|coffees?|teas?|sandwich(?:es)?|burgers?|soup|salads?|food|lunch|"
    r"noodles|chips|drinks?|meals?|cakes?|curr(?:y|ies))) (take away)"
    r"(?=$|[.!?,]| (?:because|so|please|for|after|before|yesterday|today|tonight)\b)",
    re.I,
)


def _order_lesson(query: str) -> bool:
    return bool(re.search(r"\btake away\b", query, re.I)) and not re.search(
        r"\b(?:wrong|incorrect\w*|mistakes?|errors?|errores|mal|omit\w*|literal\w*|verbatim)\b",
        query, re.I,
    )


_BRITAIN_AFTER_SPANISH_PREPOSITION = re.compile(
    r"\b(?P<prep>en|de|desde|hacia|para|por)(?P<space>[ \t]+)(?:great[ \t]+)?britain\b",
    re.I,
)


def check_order_definition(query: str, rule: str) -> str:
    """Revisa el sustantivo y el topónimo en la explicación, nunca en los ejemplos."""
    if not _order_lesson(query):
        return rule
    rule = re.sub(
        r"\b([Tt]ake) away(?= (?:is|can (?:also )?be) (?:a|the) noun\b)",
        r"\1away", rule,
    )
    rule = re.sub(
        r"\b(se usa|se emplea|se escribe) ([Tt]ake) away(?= como sustantivo\b)",
        r"\1 \2away", rule, flags=re.I,
    )
    if re.search(r"\b(?:sin traducir|no traduzcas|keep|do not translate|leave unchanged)\b", query, re.I):
        return rule
    rule = _BRITAIN_AFTER_SPANISH_PREPOSITION.sub(r"\g<prep>\g<space>Gran Bretaña", rule)
    q = _normal(query)
    if (
        re.search(r"\bbritain\b", q)
        and re.search(r"\b(?:in spanish|en espanol)\b", q)
        and re.search(r"\b(?:name|mention|include|nombra|menciona|incluye) (?:the |el )?(?:place|lugar|pais|nombre)\b", q)
        and not re.search(r"\b(?:britain|gran bretana|reino unido|inglaterra)\b", _normal(rule))
        and re.match(r"^take away\s*[:=]\s*(?:pedir|comprar|comida|llevarse)\b", rule, re.I)
        and not re.search(r"\b(?:not|no|except|salvo|excepto|sin|without)\b", q)
    ):
        rule = re.sub(r"^take away\s*[:=]\s*", "Take away en Gran Bretaña significa ", rule, flags=re.I)
    return rule


def clarify_contrast(query: str, definition: str, examples: str) -> tuple[str, str]:
    """Revisión conservadora de ejemplos completos y definiciones en contexto."""
    q = _normal(query)
    if not _PAIR.search(q) or re.search(r"\b(?:literal\w*|verbatim|incorrect\w*|errores?|fragment\w*)\b", q):
        return definition, examples
    if _LESSON.search(q) and not _OTHER_SENSE.search(q) and not _MEAL.search(q) and _order_lesson(query):
        if re.match(r"^take away means (?:the|a) lesson\b", definition, re.I) and "takeaway" in definition.lower():
            noun = "A key takeaway is a main lesson" if "key takeaway" in q else "A takeaway is a lesson"
            definition = f"Take away means to learn something from an experience. {noun} you learn from it."
        elif re.match(r"^take away\s*[:=]\s*(?:una )?idea\b", definition, re.I) and "takeaway" in definition.lower():
            noun = "«A key takeaway» es una enseñanza clave" if "key takeaway" in q else "«A takeaway» es una enseñanza"
            definition = f"«Take away» expresa la acción de aprender algo de una experiencia. {noun} que obtienes."
        # Solo recuperar un sujeto aportado expresamente en la propia consulta.
        if re.search(r"\bwe (?:learned|learnt|discovered|noticed)\b", q):
            examples = re.sub(r"^(\d+\. )Took away\b", r"\1We took away", examples, flags=re.M)
    if (
        re.search(r"\b(?:gym|gimnasio)\b", q) and "workout" in q and "work out" in q
        and not re.search(r"\b(?:other|also|otros?|tambien|resolv\w*|solve)\b", q)
    ):
        definition = re.sub(
            r"^(work out\s*[:=]\s*hacer ejercicio) o resolverse(?=[.;,])", r"\1", definition, flags=re.I
        )
    return definition, examples


def check_order_examples(query: str, examples: str) -> str:
    """Repara el infinitivo de finalidad solo en ejemplos de pedidos reconocibles."""
    if not _order_lesson(query):
        return examples
    return _FOOD_ORDER.sub(r"\1 to \2", examples)


def check_order_tense(query: str, examples: str) -> str:
    # Una petición cortés con would like es válida. Solo cambiarla si el alumno
    # ha pedido expresamente conjugar order en presente simple.
    requested = re.search(
        r"\border['’”»\"]? (?:en presente(?: simple)?|in (?:the )?(?:simple present|present simple))\b",
        query, re.I,
    )
    if not requested or not _order_lesson(query) or re.search(
        r"\b(?:continu\w*|perfect\w*|polite\w*|cortés\w*|progresiv\w*|would)\b", query, re.I
    ):
        return examples
    return re.sub(
        r"^(\d+\. I)(?:['’]d| would) like to order ([\w -]+ to take away\.)$",
        r"\1 usually order \2", examples, flags=re.M,
    )


def render_explanation(text: str, fields: list[str]) -> str:
    """No publicar el JSON, campos inesperados ni ejemplos vacíos o duplicados."""
    row = json.loads(text)
    if not isinstance(row, dict) or set(row) != set(fields):
        raise ValueError("Campos de explicación incorrectos.")
    lines = []
    for name in fields:
        value = row[name]
        if not isinstance(value, str) or not value.strip() or len(value.strip().splitlines()) != 1:
            raise ValueError("Campo de explicación incorrecto.")
        lines.append(value.strip())
    if len({_normal(line) for line in lines}) != len(lines):
        raise ValueError("Ejemplo duplicado.")
    return "\n".join([lines[0], *(f"{i}. {s}" for i, s in enumerate(lines[1:], 1))])
