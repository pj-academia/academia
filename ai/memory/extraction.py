"""Validación determinista de propuestas de memoria generadas por un modelo."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from typing import Mapping, Protocol, Sequence

from ai.credentials import contains_credential
from ai.memory.fidelity import preserve_qualifiers
from ai.memory.frequency import restore_counted_error
from ai.memory.narrative import (
    clarify_study_topic,
    explanation_preference,
    localized_reason,
    narrative_language,
    neutral_subject,
)
from ai.memory.preference_scope import (
    AmbiguousPreference,
    compare_preference_scope,
    resolve_preference_target,
    verify_preference_update,
)
from ai.memory.spanish import reported_substitution, spanish_fields


MEMORY_EXTRACTION_PROMPT_VERSION = "memory-extraction-v8"
MEMORY_ACTIONS = frozenset({"create", "update", "discard"})
MEMORY_TYPES = frozenset({"semantic", "episodic", "preference", "progress"})
MIN_MEMORY_CONFIDENCE = 0.70
MAX_PROPOSAL_JSON_CHARS = 5000
EXPECTED_FIELDS = frozenset(
    {
        "action",
        "target_memory_id",
        "memory_type",
        "content",
        "topic",
        "importance",
        "confidence",
        "reason",
    }
)


class MemoryExtractionError(ValueError):
    """La propuesta generada no cumple la política de memoria."""


@dataclass(frozen=True)
class ExistingMemory:
    memory_id: str
    memory_type: str
    content: str


@dataclass(frozen=True)
class MemoryExtractionDecision:
    action: str
    target_memory_id: str | None
    memory_type: str | None
    content: str | None
    topic: str | None
    importance: int | None
    confidence: float | None
    reason: str
    prompt_version: str = MEMORY_EXTRACTION_PROMPT_VERSION


_EXCLUSIVE_LANGUAGE = re.compile(
    r"(?:(?:a partir de ahora|en adelante|desde ahora|from now on),? )?"
    r"(?:(?:expl[ií]came todo|quiero (?:las )?explicaciones|prefiero (?:las )?explicaciones)"
    r" (?:solo|sólo|[uú]nicamente|exclusivamente) en (ingl[eé]s|espa[ñn]ol)"
    r"|(?:explain everything|i want explanations|i prefer explanations)"
    r" (?:only in|exclusively in) (english|spanish))[.!]?"
)


def _keep_language_scope(message: str, decision: MemoryExtractionDecision) -> MemoryExtractionDecision:
    """Conserva «solo» cuando una preferencia global se resume como preferencia simple."""
    if decision.memory_type != "preference" or not decision.content:
        return decision
    requested = _EXCLUSIVE_LANGUAGE.fullmatch(" ".join(message.casefold().split()))
    if not requested:
        return decision
    name = requested[1] or requested[2]
    spanish = name in {"español", "espanol", "spanish"}
    language, english_name = ("español", "Spanish") if spanish else ("inglés", "English")
    # No sobrescribir otras condiciones, negaciones ni instrucciones de un solo turno.
    simple = (
        rf"(?:(?:el (?:alumno|usuario|estudiante) )?(?:prefiere|quiere|pide)"
        rf" (?:las )?explicaciones en {language}|"
        rf"(?:(?:the )?(?:student|learner|user) )?(?:prefers|wants) explanations in {english_name})\.?"
    )
    if not re.fullmatch(simple, decision.content, re.I):
        return decision
    if requested[2]:
        return replace(decision, content=f"The learner prefers explanations only in {english_name}.")
    return replace(decision, content=f"Prefiere explicaciones solo en {language}.")


_CONCEPT = r"([\w'-]+(?: [\w'-]+){0,4})"
_REPORTED_PAIR = (
    re.compile(rf"i always confuse {_CONCEPT} with {_CONCEPT}[.!]?"),
    re.compile(rf"i always mix up {_CONCEPT} and {_CONCEPT}[.!]?"),
    re.compile(rf"siempre confundo {_CONCEPT} (?:con|y) {_CONCEPT}[.!]?"),
)
_WEAK_SUMMARIES = (
    re.compile(rf"(?:el estudiante |el alumno |la alumna |la estudiante )?"
               rf"confunde con frecuencia {_CONCEPT} (?:con|y) {_CONCEPT}\.?", re.I),
    re.compile(rf"(?:the learner |the student )?(?:often|frequently) confuses "
               rf"{_CONCEPT} with {_CONCEPT}\.?", re.I),
)


def _concepts(pair: re.Match[str]) -> tuple[str, ...]:
    # «The past simple» puede aparecer como «el past simple» o «past simple».
    return tuple(
        re.sub(r"^(?:the|el) (?=(?:past|present|future) )", "", term.casefold())
        for term in pair.groups()
    )


def _keep_reported_frequency(
    message: str, decision: MemoryExtractionDecision
) -> MemoryExtractionDecision:
    """Conserva la frecuencia declarada si ambos textos describen el mismo par."""
    if decision.memory_type != "progress" or not decision.content:
        return decision
    source = _normalize_content(message)
    for form in _REPORTED_PAIR:
        pair = form.fullmatch(source)
        if not pair:
            continue
        for pattern in _WEAK_SUMMARIES:
            summary = pattern.fullmatch(decision.content)
            if summary and _concepts(summary) == _concepts(pair):
                if source.startswith("i "):
                    return replace(decision, content=f"The learner always confuses {pair[1]} and {pair[2]}.")
                # Mantener los términos del resumen validado y atribuir la frecuencia al alumno.
                return replace(
                    decision, content=f"Dice que siempre confunde {summary[1]} y {summary[2]}."
                )
    return decision


class MemoryExtractionGenerator(Protocol):
    def generate(
        self,
        interaction: str,
        *,
        existing_memories: Sequence[ExistingMemory],
        prompt_version: str,
    ) -> str | Mapping[str, object]: ...


class MemoryExtractionService:
    """Solicita una propuesta y aplica reglas que el modelo no puede decidir."""

    def __init__(
        self,
        generator: MemoryExtractionGenerator,
        *,
        max_interaction_chars: int = 4000,
        max_existing_memories: int = 20,
    ) -> None:
        if type(max_interaction_chars) is not int or max_interaction_chars <= 0:
            raise ValueError("max_interaction_chars debe ser un entero positivo.")
        if type(max_existing_memories) is not int or max_existing_memories <= 0:
            raise ValueError("max_existing_memories debe ser un entero positivo.")
        self.generator = generator
        self.max_interaction_chars = max_interaction_chars
        self.max_existing_memories = max_existing_memories

    def propose(
        self,
        interaction: str,
        *,
        existing_memories: Sequence[ExistingMemory] = (),
        source_blocked: bool = False,
    ) -> MemoryExtractionDecision:
        message = self._validate_interaction(interaction)
        memories = self._validate_existing_memories(existing_memories)
        if type(source_blocked) is not bool:
            raise ValueError("source_blocked debe ser booleano.")
        if source_blocked or contains_credential(message) or any(
            contains_credential(value)
            for item in memories
            for value in (item.content, item.memory_id)
        ):
            return MemoryExtractionDecision(
                action="discard",
                target_memory_id=None,
                memory_type=None,
                content=None,
                topic=None,
                importance=None,
                confidence=None,
                reason=(
                    "La fuente está bloqueada y no puede recrear una memoria."
                    if source_blocked else "Se ha detectado una posible credencial."
                ),
            )

        raw_proposal = self.generator.generate(
            message,
            existing_memories=memories,
            prompt_version=MEMORY_EXTRACTION_PROMPT_VERSION,
        )
        proposed = parse_memory_extraction(raw_proposal)
        if proposed.action == "discard":
            return self._localize_reason(message, proposed)
        if proposed.memory_type == "preference":
            if proposed.action == "update":
                # Comprobar la autorización original antes de normalizar la preferencia.
                self._resolve_against_existing(proposed, memories)
            proposed = self._align_explanation(message, proposed, memories)
        kind, content = preserve_qualifiers(
            message, proposed.content, proposed.memory_type, creating=proposed.action == "create"
        )
        language = narrative_language(message)
        if kind == "progress":
            counted = restore_counted_error(message, content, language)
            if counted:
                content = counted
                if language == "es" and narrative_language(proposed.topic) == "en":
                    proposed = replace(proposed, topic="Confusión al indicar direcciones")
        if language == "en":
            content = neutral_subject(message, content)
            proposed = replace(proposed, topic=clarify_study_topic(message, proposed.topic))
        elif language == "es":
            if kind == "progress" or (kind == "semantic" and proposed.action == "create"):
                substitution = reported_substitution(message, content)
                if substitution:
                    kind, content = "progress", substitution
            content, topic = spanish_fields(message, content, proposed.topic, kind)
            if topic != proposed.topic:
                _required_text(topic, "topic", 120)
                if contains_credential(topic):
                    raise MemoryExtractionError("El tema corregido contiene una posible credencial.")
                proposed = replace(proposed, topic=topic)
        # Resolver duplicados con el tipo definitivo, sin reclasificar una actualización.
        decision = self._resolve_against_existing(replace(proposed, memory_type=kind), memories)
        if content != proposed.content:
            _required_text(content, "content", 600)
            if contains_credential(content):
                raise MemoryExtractionError("La corrección contiene una posible credencial.")
        adjusted = replace(decision, content=content)
        adjusted = _keep_reported_frequency(message, _keep_language_scope(message, adjusted))
        if adjusted.memory_type == "preference" and memories:
            adjusted = self._align_feedback_target(message, adjusted, memories)
        if adjusted != decision and adjusted.action == "create":
            adjusted = self._resolve_against_existing(adjusted, memories)
        if proposed.action == "create" and adjusted.action == "update" and language == "en":
            return replace(adjusted, reason="This matches an existing memory. Update it to avoid a duplicate.")
        return self._localize_reason(message, adjusted)

    @staticmethod
    def _align_feedback_target(
        message: str, decision: MemoryExtractionDecision, memories: tuple[ExistingMemory, ...]
    ) -> MemoryExtractionDecision:
        """Impide que un cambio de valor deje dos preferencias activas incompatibles."""
        try:
            target = resolve_preference_target(message, memories)
        except AmbiguousPreference as error:
            raise MemoryExtractionError(str(error)) from error
        if target is None:
            if decision.action == "update":
                previous = next(m for m in memories if m.memory_id == decision.target_memory_id)
                if not verify_preference_update(message, previous.content):
                    raise MemoryExtractionError("La actualización no respeta la preferencia anterior.")
            return decision
        compatible = compare_preference_scope(message, decision.content)
        if compatible is False:
            raise MemoryExtractionError("La propuesta altera la preferencia solicitada.")
        if decision.action == "update":
            if decision.target_memory_id != target:
                raise MemoryExtractionError("La actualización apunta a otra actividad.")
            return decision
        if compatible is None:
            raise MemoryExtractionError("No se puede confirmar el alcance del cambio de idioma.")
        return replace(
            decision, action="update", target_memory_id=target,
            reason="Se actualiza la preferencia de idioma de la misma actividad.",
        )

    @staticmethod
    def _localize_reason(
        message: str, decision: MemoryExtractionDecision
    ) -> MemoryExtractionDecision:
        reason = localized_reason(message, decision.reason, decision.action, decision.memory_type)
        return replace(decision, reason=reason) if reason != decision.reason else decision

    @staticmethod
    def _align_explanation(
        message: str, proposal: MemoryExtractionDecision, memories: tuple[ExistingMemory, ...]
    ) -> MemoryExtractionDecision:
        request = explanation_preference(message)
        if request is None:
            return proposal
        candidates = [
            item.memory_id for item in memories
            if item.memory_type == "preference" and request.matches(item.content)
        ]
        if len(candidates) > 1:
            raise MemoryExtractionError("Hay varias preferencias de la misma habilidad.")
        if proposal.action == "update" and proposal.target_memory_id not in candidates:
            raise MemoryExtractionError("La preferencia destino no coincide con la petición.")
        language = narrative_language(message)
        target = candidates[0] if candidates else None
        if (target == proposal.target_memory_id and proposal.content == request.content
                and proposal.topic == request.topic):
            return proposal
        if language == "en":
            reason = ("The learner changes the language of feedback for this skill." if target
                      else "The learner specifies a feedback language and a start date.")
        else:
            reason = ("La persona cambia el idioma de las explicaciones para esta habilidad." if target
                      else "La persona indica un idioma y una fecha de inicio para las explicaciones.")
        return replace(
            proposal, action="update" if target else "create", target_memory_id=target,
            content=request.content, topic=request.topic, reason=reason,
        )

    def _validate_interaction(self, interaction: str) -> str:
        if not isinstance(interaction, str) or not interaction.strip():
            raise ValueError("La interacción no puede estar vacía.")
        message = interaction.strip()
        if len(message) > self.max_interaction_chars:
            raise ValueError("La interacción supera la longitud máxima.")
        return message

    def _validate_existing_memories(
        self, existing_memories: Sequence[ExistingMemory]
    ) -> tuple[ExistingMemory, ...]:
        if isinstance(existing_memories, (str, bytes)) or not isinstance(
            existing_memories, Sequence
        ):
            raise ValueError("existing_memories debe ser una secuencia.")
        if len(existing_memories) > self.max_existing_memories:
            raise ValueError("Hay demasiadas memorias existentes.")

        result: list[ExistingMemory] = []
        seen_ids: set[str] = set()
        for memory in existing_memories:
            if not isinstance(memory, ExistingMemory):
                raise ValueError("La lista contiene una memoria no válida.")
            memory_id = _required_text(memory.memory_id, "memory_id", 200)
            memory_type = _memory_type(memory.memory_type)
            content = _required_text(memory.content, "content", 600)
            if memory_id in seen_ids:
                raise ValueError("Las memorias existentes contienen IDs duplicados.")
            seen_ids.add(memory_id)
            result.append(ExistingMemory(memory_id, memory_type, content))
        return tuple(result)

    @staticmethod
    def _resolve_against_existing(
        decision: MemoryExtractionDecision,
        existing_memories: tuple[ExistingMemory, ...],
    ) -> MemoryExtractionDecision:
        by_id = {memory.memory_id: memory for memory in existing_memories}
        if decision.action == "update":
            target = by_id.get(decision.target_memory_id)
            if target is None:
                raise MemoryExtractionError(
                    "La actualización apunta a una memoria no autorizada o inexistente."
                )
            if target.memory_type != decision.memory_type:
                raise MemoryExtractionError(
                    "Una actualización no puede cambiar el tipo de memoria."
                )
            return decision

        if decision.action == "create":
            normalized = _duplicate_key(decision.content, decision.memory_type)
            for memory in existing_memories:
                if (
                    memory.memory_type == decision.memory_type
                    and _duplicate_key(memory.content, memory.memory_type) == normalized
                ):
                    return replace(
                        decision,
                        action="update",
                        target_memory_id=memory.memory_id,
                        reason=(
                            "La propuesta coincide con una memoria activa y se actualiza "
                            "en lugar de duplicarse."
                        ),
                    )
        return decision


def parse_memory_extraction(
    raw_proposal: str | Mapping[str, object],
) -> MemoryExtractionDecision:
    """Convierte JSON no confiable en una decisión estrictamente validada."""
    if isinstance(raw_proposal, str):
        if len(raw_proposal) > MAX_PROPOSAL_JSON_CHARS:
            raise MemoryExtractionError("La respuesta JSON supera la longitud máxima.")
        try:
            payload = json.loads(raw_proposal, object_pairs_hook=_unique_json_object)
        except json.JSONDecodeError as error:
            raise MemoryExtractionError("El modelo no devolvió JSON válido.") from error
    elif isinstance(raw_proposal, Mapping):
        payload = dict(raw_proposal)
    else:
        raise MemoryExtractionError("La propuesta debe ser JSON u objeto.")

    if not isinstance(payload, dict):
        raise MemoryExtractionError("La propuesta debe ser un objeto JSON.")
    if set(payload) != EXPECTED_FIELDS:
        raise MemoryExtractionError("La propuesta no contiene las claves exactas.")
    if any(contains_credential(v) for v in payload.values() if isinstance(v, str)):
        raise MemoryExtractionError("La propuesta contiene una posible credencial.")

    action = payload["action"]
    if not isinstance(action, str) or action not in MEMORY_ACTIONS:
        raise MemoryExtractionError("La acción de memoria no es válida.")
    reason = _required_text(payload["reason"], "reason", 300)

    if action == "discard":
        nullable_fields = EXPECTED_FIELDS - {"action", "reason"}
        if any(payload[field] is not None for field in nullable_fields):
            raise MemoryExtractionError(
                "Una propuesta discard debe dejar los campos educativos en null."
            )
        return MemoryExtractionDecision(
            action=action,
            target_memory_id=None,
            memory_type=None,
            content=None,
            topic=None,
            importance=None,
            confidence=None,
            reason=reason,
        )

    memory_type = _memory_type(payload["memory_type"])
    content = _required_text(payload["content"], "content", 600)
    topic = _required_text(payload["topic"], "topic", 120)
    importance = payload["importance"]
    if type(importance) is not int or importance not in {1, 2, 3}:
        raise MemoryExtractionError("importance debe ser 1, 2 o 3.")
    confidence = payload["confidence"]
    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, (int, float))
        or not 0 <= confidence <= 1
    ):
        raise MemoryExtractionError("confidence debe estar entre 0 y 1.")
    if confidence < MIN_MEMORY_CONFIDENCE:
        raise MemoryExtractionError("La propuesta no alcanza la confianza mínima.")

    target_memory_id = payload["target_memory_id"]
    if action == "create":
        if target_memory_id is not None:
            raise MemoryExtractionError("create no puede indicar target_memory_id.")
    else:
        target_memory_id = _required_text(target_memory_id, "target_memory_id", 200)

    return MemoryExtractionDecision(
        action=action,
        target_memory_id=target_memory_id,
        memory_type=memory_type,
        content=content,
        topic=topic,
        importance=importance,
        confidence=float(confidence),
        reason=reason,
    )


def _memory_type(value: object) -> str:
    if not isinstance(value, str) or value not in MEMORY_TYPES:
        raise MemoryExtractionError("El tipo de memoria no es válido.")
    return value


def _required_text(value: object, field: str, max_chars: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise MemoryExtractionError(f"{field} debe ser un texto no vacío.")
    result = value.strip()
    if len(result) > max_chars:
        raise MemoryExtractionError(f"{field} supera la longitud máxima.")
    return result


def _normalize_content(value: str | None) -> str:
    if value is None:
        return ""
    return " ".join(value.casefold().split())


def _duplicate_key(content: str | None, kind: str | None) -> str:
    """Reconoce las plantillas antiguas sin duplicar la memoria al cambiar de idioma."""
    normalized = _normalize_content(content)
    if kind == "progress":
        pair = re.fullmatch(rf"the learner always confuses {_CONCEPT} and {_CONCEPT}\.", normalized)
        if pair:
            return f"dice que siempre confunde {pair[1]} y {pair[2]}."
    if kind == "preference":
        language = re.fullmatch(r"the learner prefers explanations only in (english|spanish)\.", normalized)
        if language:
            target = "inglés" if language[1] == "english" else "español"
            return f"prefiere explicaciones solo en {target}."
    return normalized


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise MemoryExtractionError("La propuesta contiene claves JSON duplicadas.")
        result[key] = value
    return result
