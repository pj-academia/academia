"""Recupera matices explícitos en formulaciones breves y reconocibles, sin copiar el mensaje."""

from __future__ import annotations

import re
from datetime import date

from ai.memory.narrative import _MONTHS


_DAYS_EN = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_DAYS_ES = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_DATES = {"yesterday": ("Yesterday", "Ayer"), "ayer": ("Yesterday", "Ayer")}
for _en, _es in zip(_DAYS_EN, _DAYS_ES, strict=True):
    _names = (f"Last {_en}", f"El {_es} pasado")
    _DATES[_names[0].casefold()] = _DATES[_names[1].casefold()] = _names

_DAY = "|".join(_DATES)
_COMPLETED = re.compile(
    rf"(?P<day>{_DAY}),? (?:i (?:finished|completed)|terminé|completé) "
    r"(?P<activity>[\w' -]{1,250})[.!]?", re.I
)
_DATED_OR_CONFLICTING = re.compile(
    rf"\b(?:{'|'.join(_DAYS_EN + _DAYS_ES)}|yesterday|ayer|today|hoy|last|pasad[oa]|"
    r"ago|hace|this|esta|este|antes|after|before|mañana|tomorrow|no|not|never|nunca|"
    r"but|pero|instead|except|salvo|excepto|rather|until|hasta)\b|\d",
    re.I,
)


def _day_before_time(source: str, content: str) -> str:
    """Reinserta el día si la actividad y la franja ya coinciden palabra por palabra."""
    activity = r" (?:el |la |un |una )?((?:ejercicio|actividad|lección|prueba) [\w«»“”' -]{1,250})"
    original = re.fullmatch(
        rf"(ayer|el (?:{'|'.join(_DAYS_ES)}) pasado) (por la (?:mañana|tarde|noche)),? "
        rf"(?:terminé|completé|finalicé){activity}[.!]?", source,
    )
    if not original or _DATED_OR_CONFLICTING.search(original[3]) or re.search(
        r"\b(?:anteayer|anoche|tarde|noche|entonces|ahora|luego|después|sin|si|ni)\b", original[3]
    ):
        return content
    summary = re.fullmatch(
        rf"(?:terminó|completó|finalizó) (por la (?:mañana|tarde|noche)){activity}\.?", content, re.I,
    )
    if not summary or summary[1].casefold() != original[2] or summary[2].casefold() != original[3]:
        return content
    pos = summary.start(1)
    return content[:pos] + original[1] + " " + content[pos:]


def _dated_activity(source: str, content: str) -> str:
    completed = _COMPLETED.fullmatch(source)
    if not completed:
        return _day_before_time(source, content)
    if _DATED_OR_CONFLICTING.search(content) or _DATED_OR_CONFLICTING.search(
        completed["activity"]
    ):
        return content
    result = re.fullmatch(
        r"(?:(?:the (?:learner|student|user) )?(completed|finished)|"
        r"(?:el (?:alumno|estudiante|usuario) )?(?:completó|terminó)) [^.!?;\n]+\.?", content, re.I
    )
    if not result or len(content) > 570:
        return content
    # Una fecha solo se recupera con un indicio común de la actividad. Excluir
    # nombres genéricos que podrían referirse a cualquier ejercicio.
    generic = {"exercise", "ejercicio", "actividad", "activity", "lesson", "lección",
               "clase", "class", "quiz", "prueba", "sobre", "about", "with", "para"}
    words = set(re.findall(r"\b\w{4,}\b", completed["activity"])) - generic
    if words.isdisjoint(re.findall(r"\b\w{4,}\b", content.casefold())):
        return content
    day = _DATES[completed["day"].casefold()][0 if result[1] else 1]
    return f"{day}, {content[0].lower()}{content[1:]}"


def _choice_operation(message: str, content: str) -> str:
    """Recupera una operación por elemento sin atribuir al alumno una respuesta o un acierto."""
    task = r"the (?:listening|reading|spelling|vocabulary|pronunciation) (?:task|activity|exercise|quiz)"
    word = r"[a-z]{1,40}(?:-[a-z]{1,40})?"
    quoted = rf"""(?:'{word}'|"{word}"|‘{word}’|“{word}”)"""
    pair = rf"(?P<pair>(?P<a>{quoted}) or (?P<b>{quoted}))"
    unit = r"(?P<unit>clip|recording|sentence|question|item|picture|word)"
    day = rf"(?:today|yesterday|the day before yesterday|last (?:{'|'.join(_DAYS_EN)}))"
    when = rf"(?P<when>(?: {day}(?:,? (?:(?:early|late) )?in the (?:morning|afternoon|evening))?)?)"
    done = r"(?:completed|finished)"
    # Una pregunta introductoria necesita su propia confirmación de finalización.
    request = re.fullmatch(
        rf"(?:(?P<recall>(?:do you )?remember)|i {done}) (?P<task>{task}) (?:where|in which) "
        rf"i had to (?P<action>tick|mark|circle|choose|select|pick) {pair} for each {unit}"
        rf"(?(recall)\? i {done} it){when}[.!]?", " ".join(message.split()), re.I,
    )
    if not request or request["a"][1:-1].casefold() == request["b"][1:-1].casefold():
        return content
    summary = re.fullmatch(
        rf"the (?:learner|student|user) {done} (?P<task>{task}) with {pair} {unit}s{when}\.?",
        content, re.I,
    )
    if not summary or any(
        request[key].casefold() != summary[key].casefold() for key in ("task", "unit", "when")
    ) or any(request[key][1:-1] != summary[key][1:-1] for key in ("a", "b")):
        return content
    completion = content[:summary.end("task")] + summary["when"]
    action = f"{request['action'].lower()} {summary['pair']} for each {summary['unit']}"
    return f"{completion}. They had to {action}."


# Solo se infieren cambios de alcance en peticiones completas y afirmativas. Los
# campos proceden de vocabularios cerrados, nunca de cláusulas libres del alumno.
_PREFERENCE_EN = re.compile(
    r"(?:from (?:our |the )?next (?:lesson|class) on|starting (?:with )?(?:our |the )?next (?:lesson|class)),? "
    r"(?:please )?explain (?P<topic>grammar|vocabulary|pronunciation) "
    r"(?:only in (?P<first>english|spanish)|in (?P<last>english|spanish) only)"
    r"(?:,? even (?:when|if) i (?P<verb>ask|write) in (?P<other>english|spanish))?[.!]?"
)
_PREFERENCE_ES = re.compile(
    r"(?:desde|a partir de) la próxima clase,? (?:quiero|prefiero) (?:las )?explicaciones de "
    r"(?P<topic>gramática|vocabulario|pronunciación) (?:solo|sólo|únicamente|exclusivamente) "
    r"en (?P<first>inglés|español)(?:,? aunque (?:te )?(?P<verb>pregunte|escriba) "
    r"en (?P<other>inglés|español))?[.!]?"
)


def _scheduled_preference(source: str, content: str) -> str:
    english = _PREFERENCE_EN.fullmatch(source)
    request = english or _PREFERENCE_ES.fullmatch(source)
    if not request:
        return content
    topic = request["topic"]
    language = request["first"] or request["last"]
    other = request["other"]
    if english:
        summary = (
            rf"(?:(?:the )?(?:student|learner|user) )?(?:wants|prefers) {topic} "
            rf"(?:explained|explanations) (?:only )?in {language}(?: only)?"
        )
        condition = ""
        if other:
            verb = "asking" if request["verb"] == "ask" else "writing"
            summary += rf"(?:,? even (?:when|if) {verb} in {other})?"
            condition = f", even when {verb} in {other.title()}"
        fixed = f"From the next lesson on, the learner wants {topic} explained only in {language.title()}{condition}."
    else:
        summary = (
            rf"(?:(?:el )?(?:estudiante|alumno|usuario) )?(?:prefiere|quiere) "
            rf"(?:que )?(?:las )?explicaciones de {topic} (?:sean )?(?:solo |únicamente )?en {language}"
        )
        condition = ""
        if other:
            verb = request["verb"]
            summary += rf"(?:,? aunque {verb} en {other})?"
            condition = f", aunque {verb} en {other}"
        fixed = f"Desde la próxima clase, prefiere explicaciones de {topic} solo en {language}{condition}."
    return fixed if re.fullmatch(summary + r"\.?", content, re.I) else content


# El complemento de idioma debe pertenecer al mismo servicio educativo en
# ambos textos. Una condición posterior puede citar un segundo idioma.
_FEEDBACK_EN = r"(?:pronunciation|spelling|grammar|writing|reading|speaking|vocabulary) (?:feedback|corrections)"
_FEEDBACK_ES = r"(?:correcciones|comentarios) de (?:pronunciación|ortografía|gramática|redacción|lectura|expresión oral|vocabulario)"
_REQUESTS = (
    (
        re.compile(
            rf"(?:(?:starting (?:on )?|from )(?P<start>[\w -]{{1,32}}), )?"
            rf"(?:please give me|i want|i prefer) (?P<topic>{_FEEDBACK_EN}) "
            r"(?:only|exclusively) (?P<language>in (?:english|spanish))"
        ),
        rf"(?:(?:the learner )?(?:wants|prefers) )?{_FEEDBACK_EN}(?: is| are)? ",
        "only ",
    ),
    (
        re.compile(
            rf"(?:(?:desde |a partir del? )(?P<start>[\w -]{{1,32}}?),? )?"
            rf"(?:quiero|prefiero) (?:que )?(?:(?:las|los) )?(?P<topic>{_FEEDBACK_ES}) "
            r"(?:sean )?(?:solo|sólo|únicamente|exclusivamente) (?P<language>en (?:inglés|español))"
        ),
        rf"(?:(?:el alumno )?(?:quiere|prefiere) )?(?:(?:las|los) )?{_FEEDBACK_ES} ",
        "solo ",
    ),
)
_CONCESSION = re.compile(r",? (?:even if|even when|aunque|incluso si|incluso cuando) ", re.I)
_UNCERTAIN = re.compile(
    r"\b(?:not|never|no|nunca|instead|except|unless|excepto|salvo|pero|but|or|o)\b|n['’]t\b", re.I
)


_START_ES = r"(?:a partir del|desde el) \d{1,2} de [a-z]+ de \d{4}"
_ONLY_ES = r"(?:solo|sólo|únicamente|exclusivamente) en (?P<language>inglés|español)"
_AREA_ES = r"([a-záéíóúñ]+(?: (?:en|de) (?:(?:las?|los|el) )?[a-záéíóúñ]+)?)"


def _valid_start_es(start: str | None) -> bool:
    if start:
        day, _, month, _, year = start.split()[-5:]
        try:
            date(int(year), _MONTHS[1].index(month) + 1, int(day))
        except ValueError:
            return False
    return True


_REPLIES_ES = {"contesto": "contesta", "respondo": "responde", "escribo": "escribe", "pregunto": "pregunta"}


def _scoped_condition(source: str, content: str) -> str:
    """«Si ... igualmente» conserva la preferencia incluso al cambiar el idioma de respuesta."""
    if not source.startswith("en ") or len(content) > 550 or _UNCERTAIN.search(source):
        return content
    scope = rf"(?P<scope>(?:las|los) {_AREA_ES})"
    service = (r"(?P<service>las (?P<noun>preguntas|pistas|instrucciones|correcciones|explicaciones)"
               r"(?: de [a-záéíóúñ]+)?)")
    setting = rf"{_ONLY_ES}(?: (?P<start>{_START_ES}))?"
    # La exclusividad puede indicarse directamente o al retomar el mismo sustantivo.
    request = re.fullmatch(
        rf"en {scope}, si (?:te )?(?P<verb>{'|'.join(_REPLIES_ES)}) en (?P<other>inglés|español), "
        rf"(?:hazme|dame|envíame) (?:igualmente|de todos modos|aun así) {service} "
        rf"(?:en (?P<first>inglés|español)\. (?:quiero|prefiero) que esas (?P=noun) sean )?"
        rf"{setting}[.!]?", source,
    )
    if not request or (request["first"] and request["first"] != request["language"]):
        return content
    summary = re.fullmatch(
        rf"(?:prefiere|quiere) que {service} (?:de|en) {scope} sean {setting}\.?", content.casefold()
    )
    if not summary or not _valid_start_es(request["start"]) or any(
        request[key] != summary[key] for key in ("scope", "service", "language", "start")
    ):
        return content
    return f"{content.removesuffix('.')}, también si {_REPLIES_ES[request['verb']]} en {request['other']}."


def _leading_concession(source: str, content: str) -> str:
    """Solo repone una salvedad inicial cerrada si el resto coincide en ambos textos."""
    if not source.startswith("aunque ") or len(content) > 550:
        return content
    request = re.fullmatch(
        r"aunque (conteste|responda|escriba|pregunte) en (inglés|español), "
        rf"(?:quiero|prefiero) que (?:({_START_ES}) )?me expliques {_ONLY_ES} "
        rf"(?:por qué me equivoco con|mis errores (?:con|de)) (?:las? |los |el )?{_AREA_ES}[.!]?",
        source,
    )
    summary = re.fullmatch(
        rf"(?:quiere|prefiere) (?:recibir )?{_ONLY_ES} (?:las )?explicaciones "
        rf"(?:sobre|de) (?:los|sus) errores (?:de|con|al transcribir) {_AREA_ES}(?: ({_START_ES}))?\.?",
        content.casefold(),
    )
    if not request or not summary or _UNCERTAIN.search(source) or _UNCERTAIN.search(content):
        return content
    # El artículo puede omitirse. Fecha, idioma, tema y contexto deben coincidir.
    area = re.sub(r"\b(?:las?|los|el) ", "", request[5])
    recorded_area = re.sub(r"\b(?:las?|los|el) ", "", summary[2])
    if (request[3], request[4], area) != (summary[3], summary[1], recorded_area):
        return content
    if "al transcribir" in content.casefold() and not area.endswith((" en dictados", " en dictado")):
        return content
    if not _valid_start_es(request[3]):
        return content
    return f"{content.removesuffix('.')}, aunque {request[1]} en {request[2]}."


_MATERIAL_REQUESTS = (
    re.compile(
        r"(?:(?:starting on|from|as of) (?P<start>\d{1,2} [a-z]+ \d{4}), )?"
        r"(?:please )?use (?:only|exclusively) (?P<language>english|spanish) for (?:the )?"
        r"(?P<item>[a-z-]+(?: [a-z-]+){0,5}?)"
        r"(?: (?:in|for|of) (?:our|the|my) (?P<context>[a-z-]+(?: [a-z-]+){0,5}))?"
        r"(?P<condition>, even (?:if|when) i [a-z -]{1,60} in (?:english|spanish))?"
        r"(?:\. keep the (?P<other>[a-z -]{1,50}) as (?:it is|they are))?[.!]?"
    ),
    re.compile(
        rf"(?:(?P<start>{_START_ES}), )?"
        r"(?:por favor,? )?(?:usa|utiliza) (?:solo|sólo|únicamente|exclusivamente) "
        r"(?P<language>inglés|español) para (?P<item>(?:el|la|las|los) [a-záéíóúñ-]+"
        r"(?: [a-záéíóúñ-]+){0,5}?)"
        r"(?: (?P<context>(?:de|en|del) [a-záéíóúñ-]+(?: [a-záéíóúñ-]+){0,5}))?"
        r"(?P<condition>, (?:aunque|incluso si) [a-záéíóúñ -]{1,60} en (?:inglés|español))?"
        r"(?:\. deja (?P<other>[a-záéíóúñ -]{1,50}) como (?:está|están))?[.!]?"
    ),
)


def _material_language(source: str, content: str) -> str:
    """Repone «solo» en el complemento de idioma del material solicitado."""
    if len(content) > 595 or _UNCERTAIN.search(source) or _UNCERTAIN.search(content):
        return content
    for locale, pattern in enumerate(_MATERIAL_REQUESTS):
        request = pattern.fullmatch(source)
        if not request:
            continue
        item = request["item"]
        if request["other"] == item or re.search(
            r"\b(?:and|y|only|solo|today|hoy|when|cuando|until|hasta|if|si|instead|excepto)\b",
            item + " " + (request["context"] or ""),
        ):
            return content
        start = request["start"]
        context = request["context"] or ""
        condition = request["condition"] or ""
        if locale == 0:
            if start:
                day, month, year = start.split()
                try:
                    date(int(year), _MONTHS[0].index(month) + 1, int(day))
                except ValueError:
                    return content
            prefix = r"(?:the learner )?(?:prefers|wants) (?:the )?"
            scope = r" (?:in|for|of) the " + re.escape(context) if context else ""
            when = r" (?:starting on|from|as of) " + re.escape(start) if start else ""
            # «I write my drafts» admite «they write (their) drafts». El resto
            # de la condición y el objeto que debe permanecer intacto se cotejan.
            condition = re.sub(r"\bi\b", "they", condition)
            before, possessive, after = condition.partition(" my ")
            suffix = re.escape(before)
            if possessive:
                suffix += r" (?:their )?" + re.escape(after)
            if request["other"]:
                other = re.escape(request["other"])
                suffix += rf"(?:\. (?:the )?{other} should remain as (?:it is|they are))?"
            preposition, modifier = "in", "only "
        else:
            if not _valid_start_es(start):
                return content
            prefix = r"(?:prefiere|quiere) "
            scope = " " + re.escape(context) if context else ""
            when = " " + re.escape(start) if start else ""
            suffix = re.escape(condition)
            preposition, modifier = "en", "solo "
        # La fecha, el ámbito y la salvedad ya deben estar en el resumen.
        # El único cambio permitido es insertar el adverbio junto al idioma.
        language = rf" (?P<value>{preposition} {request['language']})"
        for tail in (language + scope, scope + language):
            summary = re.fullmatch(
                prefix + re.escape(item) + tail + when + suffix + r"\.?", content, re.I
            )
            if summary:
                pos = summary.start("value")
                return content[:pos] + modifier + content[pos:]
    return content


def _feedback_language(source: str, content: str) -> str:
    """Reinserta solo el adverbio. El momento y la condición ya deben estar presentes."""
    if _UNCERTAIN.search(source) or _UNCERTAIN.search(content) or len(content) > 595:
        return content
    request_parts = _CONCESSION.split(source.rstrip(".!"))
    summary_parts = _CONCESSION.split(content.rstrip("."))
    if len(request_parts) != len(summary_parts) or len(request_parts) > 2:
        return content
    if len(request_parts) == 2:
        # Asegurar que la salvedad termina en el mismo idioma, sin copiarla.
        suffix = re.search(r"\b(?:in (?:english|spanish)|en (?:inglés|español))$", request_parts[1])
        if not suffix or not summary_parts[1].casefold().endswith(" " + suffix[0]):
            return content
    for pattern, head, modifier in _REQUESTS:
        request = pattern.fullmatch(request_parts[0])
        if not request:
            continue
        lead = re.match(head, summary_parts[0], re.I)
        if not lead or request["topic"] not in lead[0].casefold():
            continue
        tail = summary_parts[0][lead.end():].casefold()
        language = request["language"]
        if request["start"]:
            start = request["start"]
            if tail not in {f"{language} {link} {start}" for link in (
                "from", "starting", "starting on", "a partir del", "a partir de", "desde",
            )}:
                continue
        elif tail != language:
            continue
        return content[:lead.end()] + modifier + content[lead.end():]
    return content


# Cuando el sujeto y el contexto cambian de idioma solo reconstruimos una
# declaración afirmativa que coincide con la fuente. Las palabras se conservan
# como vocabulario de estudio, no son indicios del idioma de la narración.
_WORD = r"[a-zA-Z][a-zA-Z'-]{0,39}"
_TERMS = rf"""["'‘“]?(?P<a>{_WORD})["'’”]? (?:and|with|con|y) ["'‘“]?(?P<b>{_WORD})["'’”]?"""
_CLAUSE = r"(?:when|cuando) [\w'-]+(?: [\w'-]+){0,14}"
_CONTEXT_SOURCE = re.compile(
    rf"(?:(?P<before>{_CLAUSE}), )?"
    rf"(?P<verb>i always (?:mix up|confuse)|siempre confundo) {_TERMS}"
    rf"(?: (?P<after>{_CLAUSE}))?[.!]?", re.I
)
_CONTEXT_PROPOSAL = re.compile(
    rf"(?:(?:el (?:alumno|usuario|estudiante)|the (?:learner|student|user)) )?"
    rf"(?P<head>(?:siempre )?confunde|(?:always )?(?:confuses|mixes up)) {_TERMS} "
    rf"(?P<context>{_CLAUSE})(?:,? and says this (?:happens always|always happens))?\.?",
    re.I,
)
_OPPOSITE_CLAUSES = (
    (r"confunde|prefiere|terminó|completó",
     r"when(?= (?:[a-z]+ing|the|they|he|she|i)\b)|even if|even when|and says|from the next"),
    (r"confuses|mixes up|prefers|completed|finished", r"cuando|aunque|incluso si|y dice|desde la"),
)


def mixed_narration(content: str) -> bool:
    """Indicio para revisión. No confundir vocabulario o una cita con una cláusula."""
    prose = re.sub(r"""«[^»]+»|“[^”]+”|‘[^’]+’|"[^"]+"|\x60[^\x60]+\x60|(?<!\w)'[^']+'(?!\w)""", " ", content)
    if re.search(r"\b(?:el|la) (?:learner|student)\b", prose, re.I):
        return True
    return any(
        re.search(rf"\b(?:{head})\b.+?\b(?:{tail})\s+\w+", prose, re.I)
        for head, tail in _OPPOSITE_CLAUSES
    )


def _align_contextual_pair(message: str, content: str) -> str:
    """Conservar el contexto validado de la propuesta sin copiar texto libre del usuario."""
    if not mixed_narration(content):
        return content
    source = _CONTEXT_SOURCE.fullmatch(" ".join(message.split()))
    proposal = _CONTEXT_PROPOSAL.fullmatch(content)
    if not source or not proposal or bool(source["before"]) == bool(source["after"]):
        return content
    if any(source[t].casefold() != proposal[t].casefold() for t in ("a", "b")):
        return content
    context = source["before"] or source["after"]
    tail = proposal["context"]
    if _UNCERTAIN.search(context) or _UNCERTAIN.search(tail):
        return content
    a, b = source["a"], source["b"]
    if source["verb"].casefold().startswith("i "):
        # «When I read ...» y «when reading ...» deben indicar la misma acción y objeto.
        action = re.fullmatch(r"when i ([a-z]+)( .+)?", context.casefold())
        if not action or not tail.casefold().startswith("when "):
            return content
        verb = action[1]
        gerund = (verb if verb.endswith("ee") else verb.removesuffix("e")) + "ing"
        if tail.casefold() != f"when {gerund}{action[2] or ''}":
            return content
        return f"The learner always confuses {a} and {b} when {tail[5:]}."
    if not context.casefold().startswith("cuando "):
        return content
    # Solo se ajusta la persona de verbos regulares reconocidos.
    action = re.fullmatch(r"cuando (hablo|escribo|leo|pregunto|practico)( .+)?", context.casefold())
    if not action:
        return content
    ending = "e" if action[1] in {"escribo", "leo"} else "a"
    if tail.casefold() != f"cuando {action[1][:-1]}{ending}{action[2] or ''}":
        return content
    return f"Siempre confunde {a} y {b} cuando {tail[7:]}."


_PAIR = re.compile(
    r"(?:(?:al (?:contar|narrar|explicar) lo que pasó (?P<day>ayer|hoy)),? )?"
    r"(?:i always (?:mix up|confuse)|siempre confundo) "
    r"(?P<a>[a-z'-]{1,40}) (?:and|with|con|y) (?P<b>[a-z'-]{1,40})"
    r"(?: when (?:i'm |i am )?(?P<task>writing|reading|sending) "
    r"(?P<object>emails|e-mails|letters|messages|reports|texts))?[.!]?"
)
_SUMMARY_PAIR = re.compile(
    r"(?:(?:the (?:learner|user|student)|el (?:alumno|estudiante|usuario)) )?"
    r"(?:(?:often |frequently |always )?(?:confuses|mixes up) (?:the (?:verbs|words) )?|"
    r"(?:suele confundir|confunde(?: con frecuencia)?|siempre confunde) (?:los verbos |las palabras )?)"
    r"""["'‘“]?(?P<a>[a-z'-]{1,40}?)["'’”]? (?:and|with|con|y) ["'‘“]?(?P<b>[a-z'-]{1,40}?)["'’”]?"""
    r"(?P<context> when [a-z -]{1,60}| al [a-záéíóúñ -]{1,60})?\.?"
)


def _recurring_pair(source: str, content: str, kind: str, creating: bool) -> tuple[str, str]:
    statement = _PAIR.fullmatch(source)
    summary = _SUMMARY_PAIR.fullmatch(content.casefold())
    if not statement or not summary or (statement["day"] and statement["task"]):
        return kind, content
    a, b = statement["a"], statement["b"]
    if (a, b) != (summary["a"], summary["b"]):
        return kind, content
    if kind == "semantic":
        if not creating:
            return kind, content
        kind = "progress"
    context = summary["context"] or ""
    if statement["day"]:
        if context not in ("", " al contar hechos pasados", " al narrar hechos pasados"):
            return kind, content
        context = f" al contar lo que pasó {statement['day']}"
    elif statement["task"]:
        task = f" when {statement['task']} {statement['object']}"
        if context and (context != task or "always" in content.casefold().split()):
            return kind, content
        return kind, f"The learner always confuses {a} and {b}{task}."
    elif context:
        return kind, content
    if re.search(r"\b(?:always|siempre)\b", content, re.I) and not context:
        return kind, content
    if source.startswith("i "):
        return kind, f"The learner always confuses {a} and {b}."
    return kind, f"Dice que siempre confunde {a} y {b}{context}."


def preserve_qualifiers(
    message: str, content: str, memory_type: str, *, creating: bool
) -> tuple[str, str]:
    """Ajusta una propuesta validada. Mantiene el tipo de cualquier actualización."""
    source = " ".join(message.casefold().replace("’", "'").split())
    if memory_type == "episodic":
        content = _choice_operation(message, content)
        content = _dated_activity(source, content)
    elif memory_type == "preference":
        content = _scheduled_preference(source, content)
        content = _feedback_language(source, content)
        content = _material_language(source, content)
        content = _leading_concession(source, content)
        content = _scoped_condition(source, content)
    elif memory_type in {"semantic", "progress"}:
        aligned = _align_contextual_pair(message, content)
        if aligned != content and (memory_type == "progress" or creating):
            return "progress", aligned
        return _recurring_pair(source, content, memory_type, creating)
    return memory_type, content
