"""Frecuencias numéricas de errores repetidos, independientes de las notas de un examen."""

from __future__ import annotations

import re
from dataclasses import dataclass

_NUMBERS = {
    word: index
    for series in (
        "one two three four five six seven eight nine ten eleven twelve".split(),
        "una dos tres cuatro cinco seis siete ocho nueve diez once doce".split(),
    )
    for index, word in enumerate(series, 1)
}
_NUMBERS.update(un=1, uno=1)
_NUMBER = rf"(?:[0-9]{{1,4}}|{'|'.join(_NUMBERS)})"
_APPROX = r"roughly|about|approximately|around|aproximadamente|alrededor de|más o menos"
_RATIO = re.compile(
    rf"\b(?:(?P<approx>{_APPROX}) )?(?P<n>{_NUMBER}) "
    rf"(?:out of (?:every )?|in (?:every )?|of the |de (?:cada )?)(?P<d>{_NUMBER})"
    r" (?:times|attempts|tries|places|spots|instances|veces|intentos)\b", re.I
)


@dataclass(frozen=True)
class Frequency:
    numerator: int
    denominator: int
    approximate: bool


def _value(match: re.Match[str]) -> Frequency:
    def number(text: str) -> int:
        return int(text) if text.isdecimal() else _NUMBERS[text.casefold()]
    return Frequency(number(match["n"]), number(match["d"]), bool(match["approx"]))


def frequencies(text: str) -> tuple[Frequency, ...]:
    """Compara la precisión declarada sin redondear ni reducir las fracciones."""
    return tuple(_value(m) for m in _RATIO.finditer(text))


def _split(text: str) -> tuple[str, str, str] | None:
    matches = list(_RATIO.finditer(text))
    if len(matches) != 1:
        return None
    m = matches[0]
    return text[:m.start()], m[0], text[m.end():]


# Los términos se verifican en ambos textos, en el mismo orden del error.
# Solo se incorpora al resumen un verbo de intención del vocabulario cerrado.
_TERM = r"""['"«“‘]([a-z]+(?:[ -][a-z]+){0,3})['"»”’]"""
_ATTEMPT = re.compile(
    rf" i (?:mean|intend|try|want) to (bid|say|write|type|pronounce|spell|read) {_TERM}, "
    rf"i (say|write|type|pronounce|spell|read) {_TERM} instead[.!]?", re.I
)
_ERROR = re.compile(
    rf"the learner (says|writes|types|pronounces|spells|reads) {_TERM} instead of {_TERM} ", re.I
)
_CONTEXT = re.compile(
    r"(?:i've been keeping count |i kept count )?(during|in) (?:our |my )?([a-z -]{2,60})[.,] ", re.I
)

# Solo se recuperan materiales de estudio identificables. No se copia una
# oración libre del mensaje, aunque la proporción y los términos coincidan.
_WRITING = re.compile(
    r"i (?:checked|reviewed|reread) my (?P<context>(?:captions|labels|descriptions|notes|titles)"
    r"(?: for the (?:(?:storm|weather|nature|travel|wildlife|class|holiday|sports|"
    r"city|landscape|animal|school) )?(?:photos|pictures|images|videos|drawings|maps))?)"
    rf"\. i wrote {_TERM} in "
)
_WRITTEN_ERROR = re.compile(rf"the learner wrote {_TERM} in ", re.I)
_INTENTION = re.compile(rf" where (i|they|the learner) meant to write {_TERM}[.!]?", re.I)


def _writing_context(before: str, ratio: str, after: str, head: str, tail: str) -> str | None:
    source, result = _WRITING.fullmatch(before), _WRITTEN_ERROR.fullmatch(head)
    aim, reported = _INTENTION.fullmatch(after), _INTENTION.fullmatch(tail)
    if not (source and result and aim and reported):
        return None
    if aim[1] != "i" or reported[1].casefold() == "i" or source[2] == aim[2]:
        return None
    if (source[2], aim[2]) != (result[1].casefold(), reported[2].casefold()):
        return None
    return f"In the {source['context']}, {head[0].lower()}{head[1:]}{ratio}{tail}"


_MATERIAL = r"signs|posters|labels|cards|notices|captions|menus|leaflets"
_PROJECT = re.compile(
    rf"(on|in) the ({_MATERIAL}) i (made|created|wrote|designed) for "
    r"(our|the|my) ((?:pretend|mock|simulated|imaginary|class|school) "
    r"(?:zoo|museum|shop|cafe|restaurant|market|airport|hotel|exhibition|fair|library)), "
    rf"i (put|wrote|used) {_TERM} in "
)
_PLACEMENT = re.compile(rf"the (?:learner|student) (put|wrote|used) {_TERM} in ", re.I)
_NEEDED = re.compile(
    rf" that needed {_TERM}(?:\. i counted only the places where i wanted to (say|write|use) "
    rf"{_TERM}, not all the words (?:on|in) the ({_MATERIAL}))?[.!]?"
)
_REPORTED_NEED = re.compile(
    rf" that needed {_TERM}(?: and counted only the places where they wanted to (say|write|use) "
    rf"{_TERM}, not all the words (?:on|in) the ({_MATERIAL}))?[.!]?", re.I
)


def _project_context(before: str, ratio: str, after: str, head: str, tail: str) -> str | None:
    source, result = _PROJECT.fullmatch(before), _PLACEMENT.fullmatch(head.casefold())
    need, reported = _NEEDED.fullmatch(after), _REPORTED_NEED.fullmatch(tail.casefold())
    if not (source and result and need and reported):
        return None
    if source.groups()[-2:] != result.groups() or need.groups() != reported.groups():
        return None
    if source[7] == need[1] or (need[3] and (need[3] != need[1] or need[4] != source[2])):
        return None
    owner = {"our": "the", "the": "the", "my": "their"}[source[4]]
    context = f"{source[1].title()} the {source[2]} they {source[3]} for {owner} {source[5]}"
    return f"{context}, {head[0].lower()}{head[1:]}{ratio}{tail}"


def _english(before: str, ratio: str, after: str, head: str, tail: str) -> str | None:
    if before.startswith(("on the ", "in the ")):
        return _project_context(before, ratio, after, head, tail)
    if before.startswith(("i checked ", "i reviewed ", "i reread ")):
        return _writing_context(before, ratio, after, head, tail)
    statement, summary = _ATTEMPT.fullmatch(after), _ERROR.fullmatch(head)
    if not statement or not summary:
        return None
    if (statement[3] + "s", statement[4], statement[2]) != tuple(w.casefold() for w in summary.groups()):
        return None
    if before:
        context = _CONTEXT.fullmatch(before)
        if not context or tail.casefold().rstrip(".") != f" {context[1]} {context[2]}":
            return None
        if re.search(r"\b(?:not|never|unless|except|but|without)\b", before):
            return None
    elif tail not in ("", "."):
        return None
    return f"{head}{ratio} they intend to {statement[1]} '{summary[3]}'{tail}"


# Una sustitución direccional necesita más que encontrar dos términos.
# El objetivo, la dirección pronunciada, la actividad y las cifras deben coincidir.
_ACTIVITIES = {
    "juegos de pistas": "clue games", "ejercicios de orientación": "orientation exercises",
    "simulacros de conducción": "driving simulations", "ejercicios de navegación": "navigation exercises",
}
_DIRECTIONS = {"izquierda": "left", "derecha": "right"}
_SCENE = re.compile(r"en los ([a-záéíóúñ ]{2,55}) me (?:pasa|ocurre) ")
_TURN = re.compile(
    rf" que (?:tengo que|debo) indicar un giro a la (izquierda|derecha)\. "
    rf"(?:me sale|digo) {_TERM} (?:en vez|en lugar) de {_TERM}[.!]?"
)
_TURN_SUMMARY = re.compile(
    rf"(?:the learner says that )?in ([a-z ]{{2,55}}), (?:they confuse|the learner confuses) "
    rf"{_TERM} with {_TERM} ", re.I
)


def _spanish(before: str, ratio: str, after: str, head: str, tail: str) -> str | None:
    scene, turn = _SCENE.fullmatch(before), _TURN.fullmatch(after)
    summary = _TURN_SUMMARY.fullmatch(head)
    if not scene or not turn or not summary:
        return None
    goal = _DIRECTIONS[turn[1]]
    if (_ACTIVITIES.get(scene[1]), turn[2], turn[3]) != tuple(w.casefold() for w in summary.groups()):
        return None
    if turn[3] != "turn " + goal or turn[2] != "turn " + ("right" if goal == "left" else "left"):
        return None
    if tail.casefold().rstrip(".") != f" when indicating a {goal} turn":
        return None
    return (f"En los {scene[1]}, {ratio} que tiene que indicar un giro a la {turn[1]}, "
            f"dice «{summary[2]}» en vez de «{summary[3]}».")


def restore_counted_error(message: str, content: str, language: str | None) -> str | None:
    """Recupera el conjunto de intentos y la precisión si la evidencia coincide."""
    source = " ".join(message.replace("’", "'").casefold().split())
    original, generated = _split(source), _split(content)
    if not original or not generated:
        return None
    a, b = frequencies(source)[0], frequencies(content)[0]
    if not 0 < a.numerator <= a.denominator or (a.numerator, a.denominator) != (b.numerator, b.denominator):
        return None
    restore = {"en": _english, "es": _spanish}.get(language)
    if restore:
        return restore(*original, generated[0], generated[2])
    return None
