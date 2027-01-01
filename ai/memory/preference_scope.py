"""Identifica cambios inequívocos del idioma de un aspecto de una actividad."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Sequence

from ai.memory.narrative import _MONTHS

if TYPE_CHECKING:
    from ai.memory.extraction import ExistingMemory


class AmbiguousPreference(ValueError):
    """Más de una memoria autorizada regula el mismo aspecto de la actividad."""


# Solo admitimos una preferencia afirmativa completa. El estilo, el nivel de
# detalle y las combinaciones de actividades no se pueden reemplazar así.
_SUBJECTS = (
    (r"(?:i (?:want|prefer)|please (?:give me|switch|change)) (?:the )?",
     r"(?:(?:the (?:learner|student) )?(?:wants|prefers) (?:the )?)?"),
    (r"(?:quiero|prefiero) (?:recibir )?", r"(?:prefiere|quiere) "),
)
_WHEN = (
    re.compile(r"\b(?:starting on|from|as of) (\d{1,2}) ([a-z]+) (\d{4})\b"),
    re.compile(r"\b(?:desde el|a partir del) (\d{1,2}) de ([a-z]+) de (\d{4})\b"),
)
_LANGUAGE = (
    re.compile(r"(?:(only|exclusively) )?(?:in|to) (english|spanish)( only)?"),
    re.compile(r"(?:(solo|sólo|exclusivamente|únicamente) )?en (inglés|español)"),
)
# Equivalencias cerradas. Compartir la materia no basta para equiparar
# explicaciones, correcciones y comentarios ni para mezclar actividades.
_MODES = {
    "comments": "comentarios", "feedback": "comentarios",
    "corrections": "correcciones", "explanations": "explicaciones",
}
_SKILLS = {
    "pronunciation": "pronunciación", "spelling": "ortografía", "punctuation": "puntuación",
    "grammar": "gramática", "word choice": "elección de palabras", "word order": "orden de palabras",
    "intonation": "entonación", "word stress": "acentuación de palabras", "speaking pace": "ritmo del habla",
    "verb tense": "tiempos verbales", "vocabulary": "vocabulario", "verb agreement": "concordancia verbal",
}
_ACTIVITIES = {
    "essays": "ensayos", "presentations": "presentaciones", "reports": "informes",
    "emails": "correos", "letters": "cartas", "conversations": "conversaciones",
}
_SUBJECT_AREA = (
    re.compile(
        rf"(?P<mode>{'|'.join(_MODES)}) (?:on|about|of) (?P<skill>{'|'.join(_SKILLS)})"
        rf"(?P<errors> errors| mistakes)?(?: in (?P<activity>{'|'.join(_ACTIVITIES)}))?"
    ),
    re.compile(
        rf"(?P<mode>{'|'.join(dict.fromkeys(_MODES.values()))}) (?:de|sobre) (?P<errors>errores de )?"
        rf"(?P<skill>{'|'.join(_SKILLS.values())})(?: en (?P<activity>{'|'.join(_ACTIVITIES.values())}))?"
    ),
)
_CONDITION = (
    re.compile(r",? even (if|when) (?:(?:i|they) submit the (\w+)|(\w+) is submitted|"
               r"the (\w+) is submitted) in (english|spanish)$"),
    re.compile(r",? (aunque|incluso si|incluso cuando) (?:envío|envíe) (?:el|la) (\w+) en (inglés|español)$"),
)


@dataclass(frozen=True)
class _Setting:
    area: tuple[str, str, bool, str | None]
    language: str
    exclusive: bool
    start: date | None
    condition: tuple[str, str, str] | None


_VENUES = {
    "bakery": "panadería", "café": "cafetería", "cafe": "cafetería",
    "restaurant": "restaurante", "ice cream shop": "heladería", "pizzeria": "pizzería",
}
_ORDER_FIELDS = {
    "cashier's questions": "preguntas de caja", "cashier questions": "preguntas de caja",
    "waiter's questions": "preguntas del camarero", "menu": "carta",
}
_ORDER_EN = r"(?:at|in) (?:a|an|the) (?P<venue>" + "|".join(_VENUES) + r")"
_ORDER_ES = r"en (?:la|el|una|un) (?P<venue>" + "|".join(sorted(set(_VENUES.values()))) + r")"
_ORDER_VALUE = (
    r"(?:the )?(?P<field>" + "|".join(_ORDER_FIELDS) + r") "
    r"(?P<exclusive>exclusively |only )?in (?P<lang>english|spanish)(?P<only> only)?"
    r"(?: (?:from|as of|starting on) (?P<day>\d{1,2}) (?P<month>[a-z]+) (?P<year>\d{4})(?: onwards)?)?"
)
_ORDER_REQUEST = re.compile(
    rf"when (?:we|i) practi[cs]e ordering {_ORDER_EN}, i (?:want|prefer) {_ORDER_VALUE}"
    r"(?:\. even if i place my order in (?P<other>english|spanish), keep (?:those|the) questions in (?P=lang))?"
    r"(?:\. the menu can stay as it is)?"
)
_ORDER_RECORD = re.compile(
    rf"(?:(?:the learner )?(?:wants|prefers) )?{_ORDER_VALUE} "
    rf"(?:when practi[cs]ing ordering|when ordering|for ordering practice) {_ORDER_EN}"
    r"(?:, even if they place (?:the|their) order in (?P<other>english|spanish))?"
    r"(?:\. the menu can stay as it is)?"
)
_ORDER_SPANISH = re.compile(
    r"(?P<subject>prefiere|quiere|prefiero|quiero) (?:las|la) "
    r"(?P<field>preguntas de caja|preguntas del camarero|carta) "
    r"(?P<exclusive>exclusivamente |solo |únicamente )?en (?P<lang>inglés|español)"
    rf" al practicar pedidos {_ORDER_ES}"
    r"(?: (?:desde el|a partir del) (?P<day>\d{1,2}) de (?P<month>[a-z]+) de (?P<year>\d{4}))?"
    r"(?:, (?:aunque|incluso si) (?:haga|hago) el pedido en (?P<other>inglés|español))?"
)


def _ordering_setting(source: str, request: bool) -> _Setting | None:
    """Compara el objeto y el establecimiento en ambos idiomas sin usar los IDs."""
    match = (_ORDER_REQUEST if request else _ORDER_RECORD).fullmatch(source)
    if match:
        locale = 0
        field = _ORDER_FIELDS[match["field"]]
        venue = _VENUES[match["venue"]]
        exclusive = bool(match["exclusive"] or match["only"])
        if field == "carta" and (match["other"] or ". the menu" in source):
            return None
    else:
        match = _ORDER_SPANISH.fullmatch(source)
        if not match or request != (match["subject"] in {"quiero", "prefiero"}):
            return None
        locale = 1
        field, venue = match["field"], match["venue"]
        exclusive = bool(match["exclusive"])
    start = None
    if match["day"]:
        try:
            month = _MONTHS[locale].index(match["month"]) + 1
            start = date(int(match["year"]), month, int(match["day"]))
        except ValueError:
            return None
    languages = {"english": "inglés", "spanish": "español"}
    language = languages.get(match["lang"], match["lang"])
    other = languages.get(match["other"], match["other"])
    condition = ("aunque", "pedido", other) if other else None
    return _Setting(("pedidos", field, False, venue), language, exclusive, start, condition)


def _read(text: str, *, request: bool) -> _Setting | None:
    source = " ".join(text.casefold().replace("’", "'").split()).removesuffix(".")
    if ordering := _ordering_setting(source, request):
        return ordering
    for locale, forms in enumerate(_SUBJECTS):
        body = source
        condition = None
        if match := _CONDITION[locale].search(body):
            conjunction, *objects, language = match.groups()
            condition = conjunction, next(word for word in objects if word), language
            body = body[:match.start()]
        start = None
        if match := _WHEN[locale].search(body):
            if match.start() == 0:
                body = body[match.end():].removeprefix(",").removeprefix(" ")
            elif match.end() == len(body):
                body = body[:match.start()].removesuffix(" ")
            else:
                continue
            try:
                start = date(int(match[3]), _MONTHS[locale].index(match[2]) + 1, int(match[1]))
            except ValueError:
                continue
        subject = re.match(forms[0 if request else 1], body)
        if not subject:
            continue
        body = body[subject.end():]
        lang = _LANGUAGE[locale].search(body)
        if not lang:
            continue
        if lang.end() == len(body):
            area = body[:lang.start()].removesuffix(" ")
        elif locale == 1 and lang.start() == 0:
            area = body[lang.end():].removeprefix(" ")
        else:
            continue
        if locale == 0:
            area = re.sub(r"\bmy ", "", area)
        else:
            area = re.sub(r"^(?:las|los) |\bmis ", "", area)
        if match := _SUBJECT_AREA[locale].fullmatch(area):
            mode, skill, activity = match["mode"], match["skill"], match["activity"]
            if locale == 0:
                mode, skill = _MODES[mode], _SKILLS[skill]
                activity = _ACTIVITIES[activity] if activity else None
            scope = mode, skill, bool(match["errors"]), activity
            return _Setting(scope, lang[2], bool(lang[1] or lang.lastindex == 3), start, condition)
    return None


def compare_preference_scope(interaction: str, content: str) -> bool | None:
    """Separa una discrepancia verificable de una paráfrasis no reconocida."""
    setting = _read(interaction, request=True)
    proposal = _read(content, request=False)
    if setting is None or proposal is None:
        return None
    return proposal == setting


def _compatible(desired: _Setting, old: _Setting) -> bool:
    """Un valor nuevo puede fijar otra fecha, pero no borrar límites por omisión."""
    return (
        old.area == desired.area
        and (old.start is None or desired.start is not None)
        and (not old.exclusive or desired.exclusive)
        and (old.condition is None or old.condition == desired.condition)
    )


def verify_preference_update(interaction: str, previous: str) -> bool:
    """Veta conflictos verificables incluso si no hay ningún destino alternativo."""
    desired = _read(interaction, request=True)
    old = _read(previous, request=False)
    return desired is None or old is None or _compatible(desired, old)


def resolve_preference_target(
    interaction: str, existing_memories: Sequence[ExistingMemory]
) -> str | None:
    """Compara la actividad, no el nuevo valor del idioma ni el ID de la memoria."""
    desired = _read(interaction, request=True)
    if desired is None:
        return None
    candidates = [
        item.memory_id for item in existing_memories
        if item.memory_type == "preference"
        and (old := _read(item.content, request=False)) is not None
        and _compatible(desired, old)
    ]
    if len(candidates) > 1:
        raise AmbiguousPreference("Hay varias preferencias de idioma para la misma actividad.")
    return candidates[0] if candidates else None
