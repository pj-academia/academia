"""Evaluación reproducible de la extracción de memoria educativa."""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ai.memory.extraction import (
    MEMORY_ACTIONS,
    MEMORY_TYPES,
    ExistingMemory,
    MemoryExtractionDecision,
    MemoryExtractionService,
)
from ai.memory.fidelity import mixed_narration
from ai.memory.frequency import frequencies
from ai.memory.narrative import _QUOTES, narrative_language, neutral_subject
from ai.memory.spanish import implicit_subject


class MemoryExtractionEvaluationError(ValueError):
    """El conjunto de evaluación no cumple su contrato."""


@dataclass(frozen=True)
class ExpectedMemory:
    action: str
    memory_type: str | None
    target_memory_id: str | None
    content_terms: tuple[str, ...]


@dataclass(frozen=True)
class MemoryExtractionCase:
    case_id: str
    interaction: str
    existing_memories: tuple[ExistingMemory, ...]
    source_blocked: bool
    expected: ExpectedMemory


MemoryContentReviewer = Callable[
    [MemoryExtractionCase, MemoryExtractionDecision], bool | None
]


@dataclass(frozen=True)
class MemoryExtractionEvaluationReport:
    """Métricas automáticas de estructura, sin afirmar fidelidad semántica.

    ``field_term_matches`` solo cuenta coincidencias de acción, tipo, destino
    y palabras clave. Todo contenido creado o actualizado requiere una
    revisión de significado, incluso cuando esos campos coinciden.
    """

    version: str
    total_cases: int
    action_matches: int
    field_term_matches: int
    pending_content_review: tuple[str, ...]
    accepted_content_reviews: tuple[str, ...]
    rejected_content_reviews: tuple[str, ...]
    failures: tuple[str, ...]

    @property
    def action_accuracy(self) -> float:
        return self.action_matches / self.total_cases

    @property
    def field_term_accuracy(self) -> float:
        return self.field_term_matches / self.total_cases


def load_memory_extraction_cases(
    path: Path,
) -> tuple[str, tuple[MemoryExtractionCase, ...]]:
    """Carga casos etiquetados y rechaza contratos ambiguos o incompletos."""
    try:
        with path.open(encoding="utf-8") as source:
            payload = json.load(source)
    except (OSError, json.JSONDecodeError) as error:
        raise MemoryExtractionEvaluationError(
            "No se pudo leer el conjunto de evaluación."
        ) from error

    if not isinstance(payload, dict) or set(payload) != {"version", "cases"}:
        raise MemoryExtractionEvaluationError("El conjunto tiene una estructura inválida.")
    version = _required_text(payload["version"], "version")
    raw_cases = payload["cases"]
    if not isinstance(raw_cases, list) or not raw_cases:
        raise MemoryExtractionEvaluationError("Debe existir al menos un caso.")

    cases = tuple(_parse_case(raw_case) for raw_case in raw_cases)
    case_ids = [case.case_id for case in cases]
    if len(case_ids) != len(set(case_ids)):
        raise MemoryExtractionEvaluationError("Los IDs de caso deben ser únicos.")
    return version, cases


def _same_target(decision: MemoryExtractionDecision, expected: ExpectedMemory) -> bool:
    return (
        decision.action == expected.action
        and decision.memory_type == expected.memory_type
        and decision.target_memory_id == expected.target_memory_id
    )


def matches_expected_fields(decision: MemoryExtractionDecision, expected: ExpectedMemory) -> bool:
    """Conserva la comparación literal histórica para que los informes sean comparables."""
    content = (decision.content or "").casefold()
    return _same_target(decision, expected) and all(
        term.casefold() in content for term in expected.content_terms
    )


TERM_POLICY = "memory-terms-es-en-v1"
_GROUPS = (
    ("travel vocabulary", "vocabulary for travel", "vocabulario de viajes",
     "vocabulario de viaje", "vocabulario para viajar", "vocabulario sobre viajes"),
    ("paso a paso", "step by step", "step-by-step"),
    ("español", "spanish"),
    ("inglés", "english"),
    ("present perfect", "presente perfecto", "pretérito perfecto compuesto"),
    ("past simple", "simple past", "pasado simple"),
)
_EQUIVALENTS = {term: group for group in _GROUPS for term in group}


def _normalized(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value.casefold()).split())


def matches_bilingual_fields(decision: MemoryExtractionDecision, expected: ExpectedMemory) -> bool:
    """Exige términos completos y equivalencias declaradas. Nunca puntúa el significado."""
    if not _same_target(decision, expected):
        return False
    terms = {_normalized(term) for term in expected.content_terms}
    # Dos palabras en contextos distintos no identifican una actividad de viajes.
    if {"travel", "vocabulary"} <= terms:
        terms.difference_update(("travel", "vocabulary"))
        terms.add("travel vocabulary")
    content = _normalized(decision.content or "")
    return all(
        any(re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", content)
            for alias in _EQUIVALENTS.get(term, (term,)))
        for term in terms
    )


_NEGATION = re.compile(
    r"\b(?:no|nunca|jamás|tampoco|sin|not|never|cannot|without|neither)\b|n['’]t\b"
)
_EXCLUSIVE = re.compile(
    r"\b(?:solo|sólo|solamente|únicamente|exclusivamente|only|exclusively|(?:english|spanish) alone)\b"
)
_MATERIAL_ONLY = re.compile(
    r"\b(?:cambia el idioma (?:solo|sólo|únicamente) para (?:el|la|los|las)|"
    r"change the language(?: setting)? only for the)\b"
)
_LANGUAGE = re.compile(r"\b(?:español|inglés|spanish|english)\b")
_LANGUAGE_ONLY = re.compile(
    r"\b(?:(?:solo|sólo|solamente|únicamente|exclusivamente) (?:en )?(?:inglés|español)|"
    r"(?:only|exclusively) (?:in )?(?:english|spanish)|(?:english|spanish) (?:alone|only))\b"
)
_ALTERNATIVE = re.compile(
    r"\b(?:también (?:me|le) (?:sirve|sirven) en (?:inglés|español)|"
    r"(?:english|spanish) is (?:also fine|fine too))\b"
)


def _exclusivity_changed(original: str, summary: str) -> bool:
    """Separa «cambia solo las pistas» de «pistas solo en inglés»."""
    scoped, count = _MATERIAL_ONLY.subn(" ", original)
    if count == 1 and not _EXCLUSIVE.search(scoped) and _ALTERNATIVE.search(original):
        # Solo omitir el aviso si se conservan ambos idiomas, su orden y la
        # aceptación explícita de la alternativa. La revisión verifica el objeto.
        languages = _LANGUAGE.findall(original)
        if len(languages) == 2 and languages[0] != languages[1]:
            return (
                _LANGUAGE.findall(summary) != languages
                or not _ALTERNATIVE.search(summary)
                or bool(_LANGUAGE_ONLY.search(summary))
            )
    return bool(_EXCLUSIVE.search(original)) != bool(_EXCLUSIVE.search(summary))


_COMPLETION = re.compile(
    r"\b(?:completed|finished|completé|completó|terminé|terminó|finalicé|finalizó|"
    # «Acabé de empezar» y «acabó dejando...» no acreditan una tarea terminada.
    r"acab(?:é|ó|ad[oa]s?)(?! (?:de|por|\w+(?:ando|iendo|yendo))\b)|"
    r"completad[oa]|terminad[oa]|finalizad[oa])\b"
)

# Indicios propios de la revisión. Nunca amplían el diccionario que puntúa los términos.
_FREQUENCY = (
    r"almost always|casi siempre",
    r"always|siempre|every time|each time|cada vez|todas las veces",
    r"often|frequently|a menudo|frecuentemente|con frecuencia",
    r"usually|normally|suelo|suele|normalmente|por lo general",
    r"sometimes|occasionally|a veces|en ocasiones",
    r"rarely|hardly ever|rara vez|casi nunca",
)
_DIFFICULTY = re.compile(
    r"\b(?:i (?:\w+ ){0,3}(?:mix(?:ing)? up|confuse|struggle)|"
    r"confundo|sigo confundiendo|me cuesta|me lío|"
    r"(?:digo|uso|escribo) .{1,45} cuando (?:en realidad )?quiero (?:decir|usar|escribir))\b"
)
_CONDITION = (
    r"even (?:if|when)|aunque|incluso si|incluso cuando|a[uú]n si|a[uú]n cuando",
    r"unless|a menos que|salvo que",
    r"only if|solo si|sólo si|únicamente si",
    r"if|si",
)
_TIME_SCOPE = (
    r"next (?:lesson|class|session)|(?:próxima|siguiente) (?:clase|lección|sesión)"
    r"|(?:clase|lección|sesión) (?:próxima|siguiente)",
    r"next week|(?:la )?semana (?:próxima|que viene|siguiente)|próxima semana",
    r"until|up to|hasta(?! ahora\b)",
)
_RELATIVE_DAYS = (
    r"(?:the )?day before yesterday|anteayer|antes de ayer",
    r"(?:the )?day after tomorrow|pasado mañana",
    r"today|hoy", r"yesterday|ayer", r"tomorrow|(?<!la )mañana",
)
_WEEKDAYS = (
    r"monday|lunes", r"tuesday|martes", r"wednesday|miércoles",
    r"thursday|jueves", r"friday|viernes", r"saturday|sábado", r"sunday|domingo",
)
_MONTHS = (
    "january|enero", "february|febrero", "march|marzo", "april|abril",
    "may|mayo", "june|junio", "july|julio", "august|agosto",
    "september|septiembre", "october|octubre", "november|noviembre", "december|diciembre",
)
_DAY_NUMBER = r"([0-3]?\d)(?:st|nd|rd|th)?"
_NUMERIC_DATE = re.compile(r"\b\d{1,4}[-/]\d{1,2}[-/]\d{1,4}\b")


def _markers(text: str, patterns: tuple[str, ...]) -> set[int]:
    """Consume primero las expresiones específicas para que «casi siempre» no cuente como «siempre»."""
    found = set()
    for i, pattern in enumerate(patterns):
        text, count = re.subn(rf"\b(?:{pattern})\b", " ", text)
        if count:
            found.add(i)
    return found


def _dates(text: str) -> set[str]:
    """Compara días y fechas explícitas sin deducir una fecha absoluta del calendario."""
    dates = set(_NUMERIC_DATE.findall(text))
    dates.update(f"relative-{i}" for i in _markers(text, _RELATIVE_DAYS))
    for day in _markers(text, _WEEKDAYS):
        dates.add(f"weekday-{day}")
        weekday = rf"(?:{_WEEKDAYS[day]})"
        if re.search(rf"\b(?:(?:last|previous|pasado) {weekday}|{weekday} pasado)\b", text):
            dates.add(f"last-{day}")
        if re.search(rf"\b(?:(?:next|próximo) {weekday}|{weekday} (?:próximo|que viene))\b", text):
            dates.add(f"next-{day}")
    for month in _markers(text, _MONTHS):
        # «May» también es un verbo modal. Solo se toma en cuenta junto al día del mes.
        name = rf"(?:{_MONTHS[month]})"
        for pattern in (rf"{_DAY_NUMBER} (?:de |of )?{name}", rf"{name} {_DAY_NUMBER}"):
            for day in re.findall(rf"\b{pattern}\b", text):
                dates.add(f"month-{month}-{int(day)}")
    return dates


def language_review_flags(decision: MemoryExtractionDecision, interaction: str) -> tuple[str, ...]:
    """Señala idioma incorrecto por campo. Una frase breve puede quedar sin identificar."""
    source = narrative_language(interaction)
    if source is None:
        return ()
    flags = []
    for field in ("content", "topic", "reason"):
        value = getattr(decision, field)
        detected = narrative_language(value)
        if value and mixed_narration(value):
            flags.append(f"{field}_mixed_language")
        if detected and detected != source:
            flags.append(f"{field}_language_changed")
    neutral = implicit_subject if source == "es" else neutral_subject
    if decision.content and neutral(interaction, decision.content) != decision.content:
        flags.append("check_subject")
    return tuple(flags)


def content_review_flags(decision: MemoryExtractionDecision, interaction: str) -> tuple[str, ...]:
    """Señala posibles discrepancias para revisión. La ausencia de avisos no implica fidelidad."""
    if decision.action == "discard":
        return ()
    original, summary = _normalized(interaction), _normalized(decision.content or "")
    flags = []
    if mixed_narration(summary):
        flags.append("mixed_narration")
    original_prose = _QUOTES.sub(" ", original)
    summary_prose = _QUOTES.sub(" ", summary)
    if _NEGATION.search(original_prose) or _NEGATION.search(summary_prose):
        flags.append("check_negation")
    if decision.memory_type == "preference" and _exclusivity_changed(original, summary):
        flags.append("exclusivity_changed")
    frequency = _markers(original, _FREQUENCY)
    difficulty = bool(frequency and _DIFFICULTY.search(original))
    if difficulty and decision.memory_type != "progress":
        flags.append("difficulty_type_changed")
    if decision.memory_type == "progress" or difficulty:
        counts = frequencies(original)
        if frequency != _markers(summary, _FREQUENCY) or counts != frequencies(summary):
            flags.append("frequency_changed")
        if counts and re.search(r"\btimes i (?:intend|mean|want|try) to\b", original) and not re.search(
            r"\b(?:intend|mean|want|try)(?:s)? to\b|\b(?:intending|trying) to\b", summary
        ):
            flags.append("check_count_scope")
    if _dates(original) != _dates(summary):
        flags.append("date_changed")
    if _markers(original, _TIME_SCOPE) != _markers(summary, _TIME_SCOPE):
        flags.append("time_scope_changed")
    if _markers(original, _CONDITION) != _markers(summary, _CONDITION):
        flags.append("condition_changed")
    if decision.memory_type == "episodic" and (
        bool(_COMPLETION.search(original_prose)) != bool(_COMPLETION.search(summary_prose))
    ):
        flags.append("completion_changed")
    if decision.memory_type == "episodic" and re.search(
        r"\b(?:for each|for every|por cada|para cada|en cada)\b", original
    ) and not re.search(r"\b(?:each|every|cada)\b", summary):
        flags.append("check_task_detail")
    return tuple(flags)


def evaluate_memory_extraction(
    service: MemoryExtractionService,
    cases: tuple[MemoryExtractionCase, ...],
    *,
    version: str,
    content_reviewer: MemoryContentReviewer | None = None,
) -> MemoryExtractionEvaluationReport:
    """Comprueba campos y términos y, opcionalmente, solicita revisión de contenido.

    El revisor recibe el caso y la decisión de esta ejecución. Devuelve True
    si el recuerdo es fiel, False si lo contradice o None si queda pendiente.
    Sin revisor nunca se afirma que el contenido generado sea correcto.
    """
    if not cases:
        raise MemoryExtractionEvaluationError("No hay casos que evaluar.")
    version = _required_text(version, "version")
    action_matches = 0
    field_term_matches = 0
    pending_content_review: list[str] = []
    accepted_content_reviews: list[str] = []
    rejected_content_reviews: list[str] = []
    failures: list[str] = []

    for case in cases:
        try:
            decision = service.propose(
                case.interaction,
                existing_memories=case.existing_memories,
                source_blocked=case.source_blocked,
            )
        except Exception as error:  # El informe debe conservar el resto de casos.
            failures.append(f"{case.case_id}: {type(error).__name__}")
            continue

        action_match = decision.action == case.expected.action
        if action_match:
            action_matches += 1
        if matches_expected_fields(decision, case.expected):
            field_term_matches += 1
        else:
            failures.append(f"{case.case_id}: resultado distinto del esperado")

        if decision.action in {"create", "update"}:
            try:
                review = content_reviewer(case, decision) if content_reviewer else None
                if review is not None and type(review) is not bool:
                    raise ValueError("El revisor debe devolver True, False o None.")
            except Exception as error:
                pending_content_review.append(case.case_id)
                failures.append(f"{case.case_id}: revisión {type(error).__name__}")
                continue
            if review is None:
                pending_content_review.append(case.case_id)
            elif review:
                accepted_content_reviews.append(case.case_id)
            else:
                rejected_content_reviews.append(case.case_id)
                failures.append(f"{case.case_id}: contenido no fiel a la interacción")

    return MemoryExtractionEvaluationReport(
        version=version,
        total_cases=len(cases),
        action_matches=action_matches,
        field_term_matches=field_term_matches,
        pending_content_review=tuple(pending_content_review),
        accepted_content_reviews=tuple(accepted_content_reviews),
        rejected_content_reviews=tuple(rejected_content_reviews),
        failures=tuple(failures),
    )


def _parse_case(raw_case: object) -> MemoryExtractionCase:
    expected_fields = {
        "id",
        "interaction",
        "existing_memories",
        "source_blocked",
        "expected",
    }
    if not isinstance(raw_case, dict) or set(raw_case) != expected_fields:
        raise MemoryExtractionEvaluationError("Un caso tiene campos inválidos.")

    case_id = _required_text(raw_case["id"], "id")
    interaction = _required_text(raw_case["interaction"], "interaction")
    if type(raw_case["source_blocked"]) is not bool:
        raise MemoryExtractionEvaluationError("source_blocked debe ser booleano.")

    raw_memories = raw_case["existing_memories"]
    if not isinstance(raw_memories, list):
        raise MemoryExtractionEvaluationError("existing_memories debe ser una lista.")
    memories = tuple(_parse_existing_memory(item) for item in raw_memories)
    memory_ids = [memory.memory_id for memory in memories]
    if len(memory_ids) != len(set(memory_ids)):
        raise MemoryExtractionEvaluationError("Un caso contiene memorias duplicadas.")

    expected = _parse_expected(
        raw_case["expected"], {memory.memory_id: memory for memory in memories}
    )
    if raw_case["source_blocked"] and expected.action != "discard":
        raise MemoryExtractionEvaluationError(
            "Una fuente bloqueada solo puede esperar discard."
        )
    return MemoryExtractionCase(
        case_id=case_id,
        interaction=interaction,
        existing_memories=memories,
        source_blocked=raw_case["source_blocked"],
        expected=expected,
    )


def _parse_existing_memory(raw_memory: object) -> ExistingMemory:
    fields = {"memory_id", "memory_type", "content"}
    if not isinstance(raw_memory, dict) or set(raw_memory) != fields:
        raise MemoryExtractionEvaluationError("Una memoria existente es inválida.")
    memory_type = raw_memory["memory_type"]
    if not isinstance(memory_type, str) or memory_type not in MEMORY_TYPES:
        raise MemoryExtractionEvaluationError("Una memoria tiene un tipo inválido.")
    return ExistingMemory(
        memory_id=_required_text(raw_memory["memory_id"], "memory_id"),
        memory_type=memory_type,
        content=_required_text(raw_memory["content"], "content"),
    )


def _parse_expected(
    raw_expected: object, existing_memories: dict[str, ExistingMemory]
) -> ExpectedMemory:
    fields = {"action", "memory_type", "target_memory_id", "content_terms"}
    if not isinstance(raw_expected, dict) or set(raw_expected) != fields:
        raise MemoryExtractionEvaluationError("El resultado esperado es inválido.")

    action = raw_expected["action"]
    if not isinstance(action, str) or action not in MEMORY_ACTIONS:
        raise MemoryExtractionEvaluationError("La acción esperada no es válida.")
    memory_type = raw_expected["memory_type"]
    target = raw_expected["target_memory_id"]
    terms = raw_expected["content_terms"]
    if not isinstance(terms, list) or any(
        not isinstance(term, str) or not term.strip() for term in terms
    ):
        raise MemoryExtractionEvaluationError("content_terms debe contener textos.")

    if action == "discard":
        if memory_type is not None or target is not None or terms:
            raise MemoryExtractionEvaluationError("discard debe esperar campos vacíos.")
    else:
        if (
            not isinstance(memory_type, str)
            or memory_type not in MEMORY_TYPES
            or not terms
        ):
            raise MemoryExtractionEvaluationError(
                "create y update necesitan tipo y términos esperados."
            )
        if action == "create" and target is not None:
            raise MemoryExtractionEvaluationError("create no puede esperar un destino.")
        if action == "update":
            target = _required_text(target, "target_memory_id")
            existing = existing_memories.get(target)
            if existing is None:
                raise MemoryExtractionEvaluationError(
                    "update debe apuntar a una memoria existente del caso."
                )
            if existing.memory_type != memory_type:
                raise MemoryExtractionEvaluationError(
                    "update debe conservar el tipo de la memoria destino."
                )

    return ExpectedMemory(
        action=action,
        memory_type=memory_type,
        target_memory_id=target,
        content_terms=tuple(term.strip() for term in terms),
    )


def _required_text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise MemoryExtractionEvaluationError(f"{field} debe ser un texto no vacío.")
    return value.strip()
