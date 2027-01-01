"""Normalización acotada de resúmenes en español. Las citas de estudio se conservan."""

from __future__ import annotations

import re
from datetime import date

from ai.memory.frequency import frequencies
from ai.memory.narrative import _MONTHS, _QUOTES, narrative_language


# Una forma nominal de sujeto no representa necesariamente a quien escribe.
# Solo se omite si hay primera persona y un verbo personal compatible.
_PERSONAL = re.compile(
    r"\b(?:quiero|prefiero|confundo|suelo|digo|escribo|uso|completé|terminé|acabé|hice|practiqué|me cuesta)\b", re.I
)
_SUBJECT = re.compile(
    r"\b(?:el|la) (?:learner|student|aprendiz|estudiante|alumn[oa]) "
    r"(?=(?:(?:casi |a veces |a menudo |siempre |solo |suele )*)"
    r"(?:quiere|prefiere|confunde|confundir|dice|usa|escribe|terminó|completó|acabó|hizo|practicó)\b)", re.I
)
_TIME_PREFIX = re.compile(
    rf"(?:(?:el|desde el|a partir del) \d{{1,2}} de (?:{'|'.join(_MONTHS[1])}) de \d{{4}}"
    r"|ayer|hoy|esta (?:mañana|tarde|noche)|el (?:lunes|martes|miércoles|jueves|viernes|sábado|domingo)"
    r"(?: pasado)?)(?: por la (?:mañana|tarde|noche))?,? ", re.I
)


def implicit_subject(message: str, content: str) -> str:
    """Evita editar citas o convertir las acciones de otra persona en propias."""
    source = _QUOTES.sub(" ", message)
    if not _PERSONAL.search(source) or re.search(
        r"\b(?:él|ella|alumn[oa]|estudiante|aprendiz|learner|student|mi compañer[oa])\b", source, re.I
    ):
        return content
    match = _SUBJECT.search(content)
    if not match or any(q.start() <= match.start() < q.end() for q in _QUOTES.finditer(content)):
        return content
    # Admitir el inicio o un complemento de tiempo. No borrar el sujeto de una subordinada.
    if match.start() and not _TIME_PREFIX.fullmatch(content[:match.start()]):
        return content
    fixed = content[:match.start()] + content[match.end():]
    return fixed[:1].upper() + fixed[1:]


# Para corregir una traducción íntegra, la frase original y la propuesta deben
# aportar la misma evidencia. Solo se interpolan términos y complementos acotados.
_FREQUENCIES = {
    "a veces": "sometimes", "a menudo": "often", "con frecuencia": "frequently",
    "siempre": "always", "casi siempre": "almost always", "ocasionalmente": "occasionally",
}
_DOCUMENTS = {
    "cartas": "letters", "correos": "emails", "mensajes": "messages", "informes": "reports",
    "recomendaciones": "recommendations", "pedidos": "orders", "instrucciones": "instructions",
}
_READERS = {
    "turistas": "tourists", "clientes": "customers", "visitantes": "visitors",
    "estudiantes": "students", "compañeros": "classmates", "amigos": "friends",
}
_TERM = r"""[«‘“"']?([a-z](?:[a-z'-]{0,37}[a-z])?)[»’”"']?"""
_PAIR = re.compile(
    rf"(?:al (escribir|redactar|leer) ([a-z]+)(?: para ([a-zñ]+))?, )?"
    rf"({'|'.join(_FREQUENCIES)}) confundo {_TERM} (?:con|y) {_TERM}[.!]?", re.I
)
_SUBSTITUTION = re.compile(
    rf"(?P<freq>{'|'.join(_FREQUENCIES)}) (?P<verb>digo|uso|escribo) {_TERM} "
    rf"cuando (?:en realidad )?quiero (?P<intent>decir|usar|escribir) {_TERM}"
    r"(?:(?:\. me pasa|,)? (?P<context>(?:sobre todo |especialmente )?al [\w ]{2,110}))?[.!]?"
)
_REPORTED = re.compile(
    rf"(?:(?:el aprendizaje|el aprendiz|la persona|quien aprende) )?"
    rf"(?:(?P<freq>{'|'.join(_FREQUENCIES)}) )?(?P<verb>dice|usa|escribe) {_TERM} "
    rf"cuando (?:en realidad )?quiere (?P<intent>decir|usar|escribir) {_TERM}"
    r"(?:,? (?P<context>(?:sobre todo |especialmente )?al [\w ]{2,110}))?\.?", re.I
)


def reported_substitution(message: str, content: str) -> str | None:
    """Conservar la frecuencia y dirección del error, sin copiar un contexto libre."""
    normalized = " ".join(message.casefold().split())
    source = _SUBSTITUTION.fullmatch(normalized)
    summary = _REPORTED.fullmatch(content)
    if not source or not summary:
        return None
    verb = {"digo": "dice", "uso": "usa", "escribo": "escribe"}[source["verb"]]
    if summary["verb"].casefold() not in {"usa", verb}:
        return None
    if summary["freq"] and summary["freq"].casefold() != source["freq"]:
        return None
    if any((summary[k] or "").casefold() != (source[k] or "") for k in (3, 5, "intent", "context")):
        return None
    if source[3] == source[5] or re.search(r"\b(?:no|nunca|excepto|salvo|pero)\b", source["context"] or ""):
        return None
    context = f", {summary['context']}" if summary["context"] else ""
    return (f"{source['freq'].capitalize()} {verb} «{summary[3]}» cuando en realidad "
            f"quiere {source['intent']} «{summary[5]}»{context}.")


_EXPRESSION = r"""[«‘“"']([a-z]+(?:[ '-][a-z]+){0,4})[»’”"']"""
_IN_DOCUMENT = re.compile(
    rf"en (?P<medium>los mensajes|los correos|las cartas|las notas|los formularios)"
    rf"(?: para [a-záéíóúñ ]{{2,55}})?,? (digo|escribo|uso) {_EXPRESSION} "
    rf"cuando (quería|quiero) (decir|escribir|usar) {_EXPRESSION}\. "
    r"me (?:sucede|pasa|ocurre) (.+?) que intento ([a-záéíóúñ ]{2,85})[.!]?"
)
_IN_SUMMARY = re.compile(
    rf"(dice|escribe|usa) {_EXPRESSION} cuando (quería|quiere) (decir|escribir|usar) {_EXPRESSION}"
    r"(?: al [a-záéíóúñ ]{2,55})?\. le (?:sucede|pasa|ocurre) (.+?) que intenta ([a-záéíóúñ ]{2,85})[.!]?",
    re.I,
)


def _document_context(source: str, content: str) -> str:
    """Solo añade el medio explícito cuando coinciden la sustitución y el recuento."""
    statement = _IN_DOCUMENT.fullmatch(source)
    summary = _IN_SUMMARY.fullmatch(content.casefold())
    if not statement or not summary or statement[3] == statement[6]:
        return content
    medium, verb, actual, tense, intent, goal, ratio, attempt = statement.groups()
    if re.search(r"\b(?:no|nunca|salvo|excepto|pero|sin|menos que)\b", source):
        return content
    if re.search(r"\b(?:mensajes|correos|cartas|notas|formularios|llamadas|conversaciones)\b", content, re.I):
        return content
    verbs = {"digo": "dice", "escribo": "escribe", "uso": "usa"}
    expected = (verbs[verb], actual, "quiere" if tense == "quiero" else tense, intent, goal)
    if summary.groups()[:5] != expected or summary[7] != re.sub(r"\bme\b", "le", attempt):
        return content
    counts = frequencies(source)
    if len(counts) != 1 or counts != frequencies(content) or ratio != summary[6]:
        return content
    if not 0 < counts[0].numerator <= counts[0].denominator:
        return content
    return f"En {medium}, {content[0].lower()}{content[1:]}"


def _pair(source: str, content: str) -> tuple[str, str] | None:
    match = _PAIR.fullmatch(source)
    if not match:
        return None
    verb, document, audience, frequency, a, b = match.groups()
    if document and (document not in _DOCUMENTS or (audience and audience not in _READERS)):
        return None
    context = translated = ""
    if verb:
        context = f" al {verb} {document}"
        translated = f" when {'reading' if verb == 'leer' else 'writing'} {_DOCUMENTS[document]}"
        if audience:
            context += f" para {audience}"
            translated += f" for {_READERS[audience]}"
    summary = re.fullmatch(
        rf"(?:the (?:learner|student) )?{_FREQUENCIES[frequency]} (?:confuses|mixes up) "
        rf"{_TERM} (?:with|and) {_TERM}{translated}\.?", content, re.I,
    )
    if not summary or tuple(t.casefold() for t in summary.groups()) != (a, b):
        return None
    # Mantener mayúsculas de los términos ya presentes en la propuesta.
    terms = f"«{summary[1]}» con «{summary[2]}»"
    return f"{frequency.capitalize()} confunde {terms}{context}.", f"Confusión de {terms}"


_SKILLS = {
    "orden de palabras": "word order", "concordancia verbal": "subject-verb agreement",
    "gramática": "grammar", "pronunciación": "pronunciation", "ortografía": "spelling",
    "puntuación": "punctuation", "entonación": "intonation", "vocabulario": "vocabulary",
}
_LANGUAGES = {"inglés": "english", "español": "spanish"}
_CHANGE = re.compile(
    rf"cambia al (inglés|español) el idioma de las explicaciones (?:sobre|de) "
    rf"(?:mis|los) errores de ({'|'.join(_SKILLS)}) (?:desde el|a partir del) "
    r"(\d{1,2}) de ([a-z]+) de (\d{4})\. usa (?:únicamente|solo|exclusivamente) "
    r"(inglés|español)(?:,? aunque (?:te )?pida la aclaración en (inglés|español))?[.!]?"
)


def _preference(source: str, content: str) -> tuple[str, str] | None:
    change = _CHANGE.fullmatch(source)
    if not change:
        return None
    language, skill, day, month, year, exclusive, exception = change.groups()
    if language != exclusive:
        return None
    try:
        index = _MONTHS[1].index(month)
        date(int(year), index + 1, int(day))
    except ValueError:
        return None
    en, when = _LANGUAGES[language], _MONTHS[0][index]
    condition = ""
    if exception:
        condition = rf" even if clarification is requested in {_LANGUAGES[exception]}"
    if not re.fullmatch(
        rf"(?:the (?:learner|student) )?(?:wants|prefers) explanations (?:about|of) "
        rf"{_SKILLS[skill]} (?:errors|mistakes) in {en} (?:from|starting on) "
        rf"(?:{when} {int(day)},|{day} {when}) {year},? and only {en} should be used{condition}\.?",
        content, re.I
    ):
        return None
    text = (f"Desde el {day} de {month} de {year}, quiere que los errores de {skill} "
            f"se expliquen solo en {language}")
    if exception:
        text += f", aunque pida la aclaración en {exception}"
    return text + ".", f"Idioma de las explicaciones sobre errores de {skill}"


def spanish_fields(message: str, content: str, topic: str, kind: str) -> tuple[str, str]:
    """La llamada requiere que la intervención se haya identificado como española."""
    source = " ".join(message.casefold().split())
    if narrative_language(content) == "en":
        restore = {"progress": _pair, "preference": _preference}.get(kind)
        if restore and (result := restore(source, content)):
            return result
    content = implicit_subject(message, content)
    if kind == "progress":
        content = _document_context(source, content)
    return content, topic
