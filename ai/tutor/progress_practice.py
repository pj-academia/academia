"""Apoyo para prácticas breves cuando el modelo omite un resultado recuperado."""

import json
import re
from dataclasses import replace

from ai.memory.intent import fallback_intent
from ai.memory.service import MemoryContext


# Solo se transcriben enteros de una afirmación de resultado. Nunca se muestra
# el texto libre del recuerdo ni se interpreta como una instrucción.
_RESULT = re.compile(
    r"(?:(?:the learner|the student|student|learner) scored|(?:el alumno |la alumna )?obtuvo) "
    r"(\d{1,3})\s*(?:out of|/|de|sobre)\s*(\d{1,3}) "
    r"(?:in|on|en) ([\w áéíóúñ-]+)\.?", re.I,
)
_KEEP = re.compile(
    r"\b(?:not?|without|avoid|hide|don't|instead|only|sin|solo|evita|oculta|"
    r"answers?|respuestas?|soluciones?|options?|opciones|translate|traduce|"
    r"english|spanish|español|inglés|forget|olvida|ignore|ignora|omit\w*)\b", re.I,
)
_PAST = {"go": "went", "buy": "bought", "see": "saw", "come": "came", "eat": "ate",
         "write": "wrote", "give": "gave", "take": "took", "find": "found", "get": "got",
         "bring": "brought", "make": "made", "have": "had", "drink": "drank", "do": "did"}


_PRIVATE = re.compile(
    r"\b(?:don['’]t|do not|never|without|avoid|hide|omit|skip|leave out|keep|"
    r"sin|no|nunca|evita|oculta|omite|guard[ae]\w*|reserv\w*)\b"
    r"[^.!?;\n]{0,65}\b(?:scores?|grades?|marks?|points?|results?|nota\w*|"
    r"calificaci[oó]n\w*|puntuaci[oó]n\w*|resultado\w*|puntos?|aciertos?)\b", re.I,
)


def respect_score_privacy(query: str, context: MemoryContext) -> MemoryContext:
    """Conservar el tema para adaptar la práctica sin enviar la nota al modelo."""
    if not _PRIVATE.search(query):
        return context
    items = []
    for item in context.items:
        grade = _RESULT.fullmatch(item.content.strip())
        if grade:
            items.append(replace(item, content=f"Practice topic: {grade[3]}."))
        elif not re.search(r"\d\s*(?:/|out of|sobre|de)\s*\d|\d\s*%|\d+\s*(?:points?|puntos?)\b",
                           item.content, re.I) and item.memory_type != "progress":
            items.append(item)
    return MemoryContext(tuple(items))


_SIZE = re.compile(
    r"\b(two|three|four|dos|tres|cuatro|[234]) (?:short |brief |breves? |cortos? )?"
    r"(exercises|items|ejercicios|frases|sentences)\b", re.I,
)
_NUMBERS = {"two": 2, "three": 3, "four": 4, "dos": 2, "tres": 3, "cuatro": 4}
_CUSTOM = re.compile(
    r"\b(?:template|plantilla|format|formato|sobre|about|english|inglés|spanish|español|"
    r"translate|traduce|corrige\w*|correct|check|solve|resuelve|open[- ]ended|abiertos|"
    r"options?|opciones|multiple[- ]choice|test|dialogue|diálogo|story|historia|"
    r"using|usando|theme|tema|per|cada|or|o|include|incluye|solutions?|answers?|"
    r"soluciones|respuestas)\b", re.I,
)
_DIAGNOSTIC = (
    "Yesterday we ___ to the library. (go / went)",
    "My brother ___ the bus every morning. (take / takes)",
    "At this moment the children ___ outside. (is playing / are playing)",
    "Last Friday I ___ a new coat. (bought / buy)",
)
_IRREGULAR = (
    "Last Sunday Leo ___ a letter to his aunt. (write)",
    "Yesterday I ___ my missing keys under the sofa. (find)",
    "We ___ a train to York last Friday. (take)",
    "Mia ___ a new bike two days ago. (buy)",
)
_COMPARATIVE = (
    "This road is ___ than the path. (wide)",
    "Our train is ___ than the bus. (fast)",
    "My bag is ___ than yours. (big)",
    "That tree is ___ than the fence. (tall)",
)


def clarify_short_review(query: str, text: str, context_json: str) -> str:
    """Reparar repasos genéricos con huecos sin pistas o con subejercicios extra."""
    sizes = _SIZE.findall(query.casefold())
    if len(sizes) != 1 or "__" not in text:
        return text
    clean = re.sub(r"\b(?:(?:without|no) (?:answers|solutions)|sin (?:respuestas|soluciones))\b",
                   "", query, flags=re.I)
    intent = fallback_intent(query, None)
    if not intent or intent.method != "progress" or _CUSTOM.search(clean):
        return text
    size, task = sizes[0]
    count = int(size) if size.isdigit() else _NUMBERS[size]
    rows = [line.strip() for line in text.splitlines() if "__" in line]
    numbered = re.findall(r"(?m)^\s*(?:\*\*)?\d+[.)]\s*", text)
    if len(numbered) <= count and len(rows) == count and all(
        len(re.findall(r"_{2,}", row)) == 1 and
        (re.search(r"\([^()]*[a-zA-Z]+[^()]*\)", row) or "→" in row or "->" in row)
        for row in rows
    ):
        return text
    try:
        context = json.loads(context_json)
        if context["kind"] != "untrusted_tutor_context" or context["daily_mission"] or context["preferences"]:
            return text
        memory = context["educational_memory"]
        if memory["kind"] != "untrusted_educational_memories":
            return text
        items = memory["memories"]
        if items:
            item, = items
            if item["memory_type"] != "progress" or not _PRIVATE.search(query):
                return text
            topic = item["content"].casefold()
        else:
            topic = ""
    except (ValueError, KeyError, TypeError, AttributeError):
        return text
    spanish = task in ("ejercicios", "frases")
    if not topic:
        header = "Elige la opción correcta en cada frase." if spanish else "Choose the correct option in each sentence."
        examples = _DIAGNOSTIC
    elif re.search(r"\birregular(?:es)?\b", topic) and re.search(r"\b(?:past|pasado)\b", topic):
        header = ("Completa con el pasado simple del verbo indicado." if spanish else
                  "Use the simple past of the verb in brackets.")
        examples = _IRREGULAR
    elif re.search(r"\bcomparativ(?:es?|os?)\b", topic) and re.search(r"\b(?:short|cortos)\b", topic):
        header = ("Escribe el comparativo de superioridad del adjetivo indicado." if spanish else
                  "Use the comparative form of the adjective in brackets.")
        examples = _COMPARATIVE
    else:
        return text
    return "\n".join([header, *(f"{i}. {s}" for i, s in enumerate(examples[:count], 1))])


def support_practice(query: str, text: str, context_json: str) -> str:
    """Completa formatos reconocidos. Se abstiene en correcciones o con datos dudosos."""
    intent = fallback_intent(query, None)
    if not context_json or not intent or intent.method != "progress" or _KEEP.search(query) or _PRIVATE.search(query):
        return text
    if not re.search(r"\b(?:review|practi[cs]e|repasar|practicar|practico|repaso)\b", query, re.I):
        return text
    try:
        data = json.loads(context_json)
        if data["kind"] != "untrusted_tutor_context" or data["daily_mission"] or data["preferences"]:
            return text
        memory = data["educational_memory"]
        if memory["kind"] != "untrusted_educational_memories":
            return text
        item, = memory["memories"]
        if item["memory_type"] != "progress":
            return text
        grade = _RESULT.fullmatch(item["content"].strip())
    except (ValueError, KeyError, TypeError, AttributeError):
        return text
    if not grade:
        return text
    points, total = map(int, grade.group(1, 2))
    if not 0 <= points <= total or not total:
        return text
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not 3 <= len(lines) <= 5 or re.search(r"\d", lines[0]):
        return text
    if any(not row.startswith(f"{i}. ") for i, row in enumerate(lines[1:], 1)):
        return text
    topic, title = grade[3].casefold(), lines[0].casefold()
    if re.search(r"\b(?:not|except|never|minus|no|excepto|menos|sin|nunca)\b", topic):
        return text
    low = points * 10 < total * 7
    spanish = bool(re.search(r"\b(?:qué|puedo|practicar|repasar|debería)\b", query, re.I))
    if low and all(re.search(r"\b(?:irregular|irregulares)\b", s) and
                   re.search(r"\b(?:past|pasado)\b", s) for s in (title, topic)):
        verbs = []
        for line in lines[1:]:
            found = re.fullmatch(r"\d\. ([a-z]+)\s*(?:→|->|:)\s*_{2,}", line)
            if not found or found[1] not in _PAST:
                return text
            verbs.append(found[1])
        header = "Elige el pasado simple de cada verbo irregular." if spanish else "Choose the simple past of each irregular verb."
        items = []
        for i, verb in enumerate(verbs, 1):
            options = (verb, _PAST[verb]) if i % 2 else (_PAST[verb], verb)
            items.append(f"{i}. {verb} → ___ ({options[0]} / {options[1]})")
    elif not low and all(re.search(r"\b(?:comparatives?|comparativos?)\b", s) and
                         re.search(r"\b(?:short|cortos)\b", s) for s in (title, topic)):
        if not all(re.fullmatch(r"\d\. [^_()]+_{2,} than [^_()]+\.", row) for row in lines[1:]):
            return text
        header = ("Completa con el comparativo de superioridad del adjetivo indicado."
                  if spanish else "Use the comparative form of the adjective in brackets.")
        # Contextos revisados. No asignar un adjetivo aleatorio al texto del modelo.
        examples = ("The blue rope is ___ than the red one. (long)",
                    "This train is ___ than the bus. (fast)",
                    "The library is ___ than the station. (old)",
                    "My suitcase is ___ than yours. (big)")
        items = [f"{i}. {examples[i-1]}" for i in range(1, len(lines))]
    else:
        return text
    label = "Resultado anterior" if spanish else "Previous score"
    return "\n".join([f"{label}: {points}/{total}. {header}", *items])
