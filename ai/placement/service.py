"""Contrato de servidor para el test diagnóstico inicial.

Este módulo no depende todavía de FastAPI. Peio podrá importarlo desde un
endpoint cuando se construya el backend. Las soluciones se mantienen siempre
en el servidor: ``public_test`` nunca las devuelve.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any


LEVELS = ("A1", "A2", "B1", "B2+")
TARGET_BANDS = ("A1", "A2", "B1", "B2")
SKILLS = frozenset({"grammar", "vocabulary", "comprehension"})
EXPECTED_ITEM_COUNT = 12
ITEMS_PER_BAND = 3


class PlacementAnswerError(ValueError):
    """Una respuesta no corresponde con las preguntas publicadas."""


@dataclass(frozen=True)
class PlacementResult:
    """Resultado orientativo y no certificador de la prueba inicial."""

    score: int
    level: str
    total_items: int
    message_es: str
    score_by_band: tuple[tuple[str, int, int], ...]
    explanation_es: str


def load_test(path: Path) -> dict[str, Any]:
    """Carga y valida el contrato de contenido del test."""
    with path.open(encoding="utf-8") as source:
        test = json.load(source)

    if not isinstance(test, dict) or test.get("version") != "v1":
        raise ValueError("La versión del test inicial no es válida.")
    if not isinstance(test.get("purpose"), str) or not test["purpose"].strip():
        raise ValueError("El propósito del test inicial es obligatorio.")
    items = test.get("items")
    if not isinstance(items, list) or len(items) != EXPECTED_ITEM_COUNT:
        raise ValueError("El test inicial debe contener 12 preguntas.")
    if any(not isinstance(item, dict) for item in items):
        raise ValueError("Cada pregunta debe ser un objeto JSON.")

    ids = [item.get("id") for item in items]
    if any(not isinstance(item_id, str) or not item_id.strip() for item_id in ids):
        raise ValueError("Cada pregunta debe tener un identificador único.")
    if len(ids) != len(set(ids)):
        raise ValueError("Cada pregunta debe tener un identificador único.")

    for position, item in enumerate(items):
        options = item.get("options")
        correct = item.get("correct_option")
        expected_band = TARGET_BANDS[position // ITEMS_PER_BAND]
        if item.get("target_band") != expected_band:
            raise ValueError(
                f"La pregunta {item['id']} debe estar en el bloque {expected_band}."
            )
        skill = item.get("skill")
        if not isinstance(skill, str) or skill not in SKILLS:
            raise ValueError(f"La destreza de {item['id']} no es válida.")
        if not isinstance(item.get("question"), str) or not item["question"].strip():
            raise ValueError(f"La pregunta {item['id']} no tiene enunciado válido.")
        if not isinstance(item.get("explanation_es"), str) or not item["explanation_es"].strip():
            raise ValueError(f"La pregunta {item['id']} no tiene explicación válida.")
        if not isinstance(options, list) or len(options) != 4 or any(
            not isinstance(option, str) or not option.strip() for option in options
        ):
            raise ValueError(f"La pregunta {item['id']} no tiene opciones válidas.")
        if len({" ".join(option.casefold().split()) for option in options}) != len(options):
            raise ValueError(f"La pregunta {item['id']} tiene opciones duplicadas.")
        if type(correct) is not int or not 0 <= correct < len(options):
            raise ValueError(f"La solución de {item['id']} no es válida.")

    _validate_scoring(test.get("scoring"), len(items))

    return test


def _validate_scoring(scoring: object, item_count: int) -> None:
    """Exige un nivel único y ordenado para cada puntuación posible."""
    if not isinstance(scoring, Mapping):
        raise ValueError("Los rangos de puntuación del test no son válidos.")
    assigned: dict[int, str] = {}
    for score_range, level in scoring.items():
        if not isinstance(score_range, str):
            raise ValueError("Un rango de puntuación no es válido.")
        if score_range == "note":
            if not isinstance(level, str):
                raise ValueError("La nota de puntuación no es válida.")
            continue
        match = re.fullmatch(r"(\d+)-(\d+)", score_range)
        if match is None or level not in LEVELS:
            raise ValueError("Un rango o nivel de puntuación no es válido.")
        start, end = map(int, match.groups())
        if start > end or end > item_count:
            raise ValueError("Un rango de puntuación está fuera de los límites.")
        for score in range(start, end + 1):
            if score in assigned:
                raise ValueError("Los rangos de puntuación se solapan.")
            assigned[score] = level

    if set(assigned) != set(range(item_count + 1)):
        raise ValueError("Los rangos no cubren todas las puntuaciones posibles.")
    ranks = [LEVELS.index(assigned[score]) for score in range(item_count + 1)]
    if set(assigned.values()) != set(LEVELS) or any(
        left > right for left, right in zip(ranks, ranks[1:])
    ):
        raise ValueError("Los niveles de puntuación deben progresar de A1 a B2+.")


def public_test(test: Mapping[str, Any]) -> dict[str, Any]:
    """Prepara el contenido seguro para el frontend, sin claves de respuesta."""
    return {
        "version": test["version"],
        "purpose": test["purpose"],
        "items": [
            {
                "id": item["id"],
                "question": item["question"],
                "options": item["options"],
            }
            for item in test["items"]
        ],
    }


def evaluate_answers(
    test: Mapping[str, Any], answers: Mapping[str, int]
) -> PlacementResult:
    """Calcula la estimación inicial a partir de respuestas completas.

    La API deberá asociar estas respuestas al usuario autenticado. Este módulo
    no recibe ni persiste identificadores personales.
    """
    items_by_id = {item["id"]: item for item in test["items"]}

    unknown_ids = set(answers) - set(items_by_id)
    missing_ids = set(items_by_id) - set(answers)
    if unknown_ids or missing_ids:
        raise PlacementAnswerError(
            "Las respuestas deben corresponder exactamente con las preguntas publicadas."
        )

    for item_id, selected_option in answers.items():
        if not isinstance(selected_option, int) or isinstance(selected_option, bool):
            raise PlacementAnswerError(f"La respuesta de {item_id} debe ser un número entero.")
        if not 0 <= selected_option < len(items_by_id[item_id]["options"]):
            raise PlacementAnswerError(f"La opción seleccionada en {item_id} no existe.")

    score = sum(
        answers[item_id] == item["correct_option"]
        for item_id, item in items_by_id.items()
    )
    level = level_for_score(test["scoring"], score)
    score_by_band = tuple(
        (
            band,
            sum(
                answers[item_id] == item["correct_option"]
                for item_id, item in items_by_id.items()
                if item["target_band"] == band
            ),
            sum(item["target_band"] == band for item in items_by_id.values()),
        )
        for band in TARGET_BANDS
    )
    matching_range = next(
        score_range
        for score_range, band_level in test["scoring"].items()
        if score_range != "note"
        and band_level == level
        and int(score_range.split("-", maxsplit=1)[0]) <= score
        <= int(score_range.split("-", maxsplit=1)[1])
    )

    return PlacementResult(
        score=score,
        level=level,
        total_items=len(items_by_id),
        message_es=(
            f"Tu nivel inicial estimado es {level}. No es una certificación; "
            "lo ajustaremos con tus ejercicios y conversaciones."
        ),
        score_by_band=score_by_band,
        explanation_es=(
            f"Has acertado {score} de {len(items_by_id)} preguntas. "
            f"En esta prueba, {matching_range} aciertos corresponden a {level}. "
            "Aciertos por bloque: "
            + ", ".join(f"{band} {correct}/{total}" for band, correct, total in score_by_band)
            + ". El resultado es orientativo: esta prueba breve no evalúa comprensión "
            "auditiva ni expresión oral."
        ),
    )


def level_for_score(scoring: Mapping[str, str], score: int) -> str:
    """Convierte los rangos declarados en JSON al nivel correspondiente."""
    for score_range, level in scoring.items():
        if score_range == "note":
            continue
        start, end = (int(value) for value in score_range.split("-", maxsplit=1))
        if start <= score <= end:
            return level
    raise ValueError(f"No hay nivel configurado para la puntuación {score}.")
