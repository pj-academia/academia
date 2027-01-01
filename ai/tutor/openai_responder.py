"""Adaptador mínimo para ejecutar turnos con la Responses API de OpenAI."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Protocol

from ai.credentials import require_educational_text
from ai.tutor.article_practice import clarify_article_practice
from ai.tutor.explanation import (
    check_order_definition, check_order_examples, check_order_tense, clarify_contrast,
    remove_editor_note, render_explanation,
)
from ai.tutor.grammar_feedback import check_grammar_feedback, localize_article_reasons
from ai.tutor.practice_output import hide_solved_formats, remove_premature_key
from ai.tutor.progress_practice import clarify_short_review, support_practice
from ai.tutor.tense_practice import add_tense_instruction, ensure_clear_tense_practice


class ResponsesEndpoint(Protocol):
    def create(self, **kwargs: Any) -> Any: ...


class OpenAIClient(Protocol):
    responses: ResponsesEndpoint


class TutorResponseError(RuntimeError):
    """La API respondió, pero el resultado no cumple el contrato del tutor."""


@dataclass(frozen=True)
class TutorReply:
    response_id: str
    text: str
    refused: bool = False
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    adjustments: tuple[str, ...] = ()


def prepare_learner_text(
    query: str, original: str, *, context_json: str = ""
) -> tuple[str, tuple[str, ...]]:
    """Revisión local con el mismo contexto autorizado y sin criterios de evaluación."""
    updates = []
    exercise = remove_premature_key(query, original)
    if not exercise:
        raise TutorResponseError("La práctica no se pudo separar de sus soluciones.")
    if exercise != original:
        updates.append("answer_key")
    checked = check_grammar_feedback(query, exercise)
    if checked != exercise:
        updates.append("grammar")
    practice = ensure_clear_tense_practice(query, checked)
    if practice != checked:
        updates.append("tense_practice")
    instructed = add_tense_instruction(query, practice)
    if instructed != practice:
        updates.append("tense_instruction")
    articles = clarify_article_practice(query, instructed)
    if articles != instructed:
        updates.append("article_practice")
    supported = support_practice(query, articles, context_json)
    if supported != articles:
        updates.append("progress_practice")
    visible = hide_solved_formats(supported)
    if visible != supported:
        updates.append("answer_format")
    if _no_learning_context(context_json):
        localized = localize_article_reasons(query, visible)
        if localized != visible:
            updates.append("article_feedback_es")
        visible = localized
    revised = clarify_short_review(query, visible, context_json)
    if revised != visible:
        updates.append("diagnostic_practice" if _no_learning_context(context_json) else "guided_practice")
    return revised, tuple(updates)


def _no_learning_context(context_json: str) -> bool:
    try:
        context = json.loads(context_json)
        return (
            context["kind"] == "untrusted_tutor_context"
            and not context["preferences"] and not context["daily_mission"]
            and not context["educational_memory"]["memories"]
        )
    except (ValueError, KeyError, TypeError):
        return False


@dataclass(frozen=True)
class OpenAITutorResponder:
    """Ejecuta una petición ya preparada y devuelve solo datos seguros."""

    client: OpenAIClient

    @classmethod
    def from_environment(cls) -> OpenAITutorResponder:
        """Crea el cliente oficial, que lee ``OPENAI_API_KEY`` del entorno."""
        try:
            from openai import OpenAI
        except ImportError as error:
            raise RuntimeError(
                "El paquete oficial 'openai' no está instalado en este entorno."
            ) from error
        return cls(client=OpenAI())

    def generate(
        self, request: Mapping[str, object], *, on_original: Callable[[str], None] | None = None
    ) -> TutorReply:
        """Llama a Responses y valida el texto y las métricas devueltas.

        Los errores del SDK se propagan para que la capa HTTP decida si debe
        reintentar, registrar o traducir el fallo. No se registra el prompt.
        """
        payload = self._validate_request(request)
        response = self.client.responses.create(**payload)

        status = getattr(response, "status", None)
        if status != "completed":
            raise TutorResponseError(
                f"La respuesta del tutor no terminó correctamente: {status!r}."
            )

        response_id = getattr(response, "id", None)
        if not isinstance(response_id, str) or not response_id.strip():
            raise TutorResponseError("OpenAI no devolvió un identificador de respuesta.")

        text, refused = self._extract_text(response)
        if on_original is not None:
            # Solo el evaluador de casos sintéticos solicita el original.
            on_original(text)
        adjustments: tuple[str, ...] = ()
        if not refused:
            last = payload["input"][-1]
            query = last.get("content") if isinstance(last, Mapping) else None
            messages = payload["input"]
            context_json = messages[0]["content"] if len(messages) == 2 else ""
            fmt = (payload.get("text") or {}).get("format", {})
            if fmt.get("name") == "english_lesson_explanation":
                try:
                    text = render_explanation(text, fmt["schema"]["required"])
                except (KeyError, ValueError, TypeError) as error:
                    raise TutorResponseError("Explicación estructurada no válida.") from error
                adjustments = ("explanation_format",)
                rule, separator, examples = text.partition("\n")
                cleaned = remove_editor_note(rule)
                if cleaned != rule:
                    adjustments += ("editor_note",)
                definition = check_order_definition(query, cleaned)
                if definition != cleaned:
                    adjustments += ("order_definition",)
                checked = check_order_examples(query, examples)
                if checked != examples:
                    adjustments += ("order_infinitive",)
                conjugated = check_order_tense(query, checked)
                if conjugated != checked:
                    adjustments += ("order_present",)
                revised = clarify_contrast(query, definition, conjugated)
                if revised != (definition, conjugated):
                    adjustments += ("contextual_contrast",)
                text = revised[0] + separator + revised[1]
            else:
                text, adjustments = prepare_learner_text(
                    query if isinstance(query, str) else "", text, context_json=context_json
                )

        usage = getattr(response, "usage", None)
        input_tokens = self._optional_token_count(usage, "input_tokens")
        output_tokens = self._optional_token_count(usage, "output_tokens")
        total_tokens = self._optional_token_count(usage, "total_tokens")

        return TutorReply(
            response_id=response_id.strip(),
            text=text,
            refused=refused,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            adjustments=adjustments,
        )

    @staticmethod
    def _validate_request(request: Mapping[str, object]) -> dict[str, object]:
        if not isinstance(request, Mapping):
            raise ValueError("La petición del tutor debe ser un mapeo.")

        payload = dict(request)
        model = payload.get("model")
        instructions = payload.get("instructions")
        input_items = payload.get("input")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("La petición no contiene un modelo válido.")
        if not isinstance(instructions, str) or not instructions.strip():
            raise ValueError("La petición no contiene instrucciones válidas.")
        if not isinstance(input_items, list) or not input_items:
            raise ValueError("La petición no contiene mensajes de entrada.")
        for item in input_items:
            if not isinstance(item, Mapping) or not isinstance(item.get("content"), str):
                raise ValueError("Cada mensaje del tutor debe contener texto.")
            require_educational_text(item["content"])
        if payload.get("store") is not False:
            raise ValueError("La petición del tutor debe desactivar store.")
        if "api_key" in payload:
            raise ValueError("La clave API no debe formar parte de la petición.")
        return payload

    @staticmethod
    def _extract_text(response: object) -> tuple[str, bool]:
        output_text = getattr(response, "output_text", None)
        if isinstance(output_text, str) and output_text.strip():
            return output_text.strip(), False

        refusals: list[str] = []
        output = getattr(response, "output", None)
        if isinstance(output, list):
            for item in output:
                content = getattr(item, "content", None)
                if not isinstance(content, list):
                    continue
                for part in content:
                    if getattr(part, "type", None) != "refusal":
                        continue
                    refusal = getattr(part, "refusal", None)
                    if isinstance(refusal, str) and refusal.strip():
                        refusals.append(refusal.strip())
        if refusals:
            return "\n".join(refusals), True
        raise TutorResponseError("OpenAI no devolvió texto ni una negativa válida.")

    @staticmethod
    def _optional_token_count(usage: object, attribute: str) -> int | None:
        if usage is None:
            return None
        value = getattr(usage, attribute, None)
        if value is None:
            return None
        if type(value) is not int or value < 0:
            raise TutorResponseError("OpenAI devolvió métricas de uso no válidas.")
        return value
