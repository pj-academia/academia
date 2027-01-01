"""Banco original de ejercicios y corrección de misiones diarias.

Las soluciones permanecen en el servidor. El frontend debe recibir el objeto
devuelto por ``public_activity`` y mandar sus opciones a ``evaluate_answers``;
no debe enviar los registros internos del banco al navegador.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date
from hashlib import sha256
from pathlib import Path
from typing import Mapping, Sequence

from ai.learning_path.service import (
    SUPPORTED_LEVELS,
    SUPPORTED_SKILLS,
    DailyMission,
    LearnerSnapshot,
    LearningPathError,
    MissionStep,
    _aggregate,
    build_daily_mission,
)


DEFAULT_BANK_PATH = Path(__file__).resolve().parents[2] / "content" / "daily-exercises-v1.json"
DEFAULT_QUESTION_COUNT = 3
MAX_QUESTION_COUNT = 5


class PracticeBankError(LearningPathError):
    """El banco de ejercicios está incompleto o no es seguro de publicar."""


class PracticeSubmissionError(LearningPathError):
    """La entrega no corresponde exactamente al ejercicio publicado."""


@dataclass(frozen=True)
class Exercise:
    """Ejercicio privado; contiene la solución y su explicación."""

    exercise_id: str
    topic: str
    skill: str
    level: str
    question: str
    options: tuple[str, ...]
    correct_option: int
    explanation_es: str


@dataclass(frozen=True)
class PublicQuestion:
    """Pregunta segura para el navegador, sin clave ni explicación anticipada."""

    question_id: str
    question: str
    options: tuple[str, ...]


@dataclass(frozen=True)
class PracticeActivity:
    """Reto breve preparado para una misión."""

    activity_id: str
    level: str
    topic: str
    title_es: str
    minutes: int
    questions: tuple[PublicQuestion, ...]


@dataclass(frozen=True)
class QuestionFeedback:
    question_id: str
    selected_option: int
    correct: bool
    correct_option: int
    explanation_es: str


@dataclass(frozen=True)
class PracticeResult:
    activity_id: str
    correct_answers: int
    total_answers: int
    feedback: tuple[QuestionFeedback, ...]


def load_exercise_bank(path: Path = DEFAULT_BANK_PATH) -> tuple[Exercise, ...]:
    """Carga el catálogo local y valida forma, referencias y respuestas."""
    try:
        with path.open(encoding="utf-8") as source:
            payload = json.load(source)
    except (OSError, json.JSONDecodeError) as error:
        raise PracticeBankError("No se pudo leer el banco de ejercicios.") from error

    if not isinstance(payload, dict) or payload.get("version") != "v1":
        raise PracticeBankError("La versión del banco de ejercicios no es válida.")
    items = payload.get("items")
    if not isinstance(items, list) or not items:
        raise PracticeBankError("El banco debe contener ejercicios.")

    exercises = tuple(_parse_exercise(item) for item in items)
    ids = tuple(item.exercise_id for item in exercises)
    if len(set(ids)) != len(ids):
        raise PracticeBankError("Los identificadores del banco deben ser únicos.")
    return exercises


def build_activity(
    mission: DailyMission,
    *,
    bank: Sequence[Exercise] | None = None,
    question_count: int = DEFAULT_QUESTION_COUNT,
) -> PracticeActivity:
    """Elige ejercicios originales acordes al tema, la destreza y el nivel."""
    if not isinstance(mission, DailyMission):
        raise PracticeBankError("La actividad necesita una misión válida.")
    if (
        not isinstance(mission.mission_id, str)
        or not mission.mission_id.strip()
        or len(mission.mission_id) > 200
        or "\n" in mission.mission_id
        or "\r" in mission.mission_id
    ):
        raise PracticeBankError("El identificador de misión no es válido.")
    if (
        not isinstance(mission.level, str)
        or mission.level not in SUPPORTED_LEVELS
        or not isinstance(mission.skill, str)
        or mission.skill not in SUPPORTED_SKILLS
    ):
        raise PracticeBankError("El nivel o la destreza de misión no es válida.")
    if (
        not isinstance(mission.topic, str)
        or not mission.topic.strip()
        or len(mission.topic) > 120
    ):
        raise PracticeBankError("El tema de misión no es válido.")
    if (
        not isinstance(mission.title_es, str)
        or not mission.title_es.strip()
        or len(mission.title_es) > 160
    ):
        raise PracticeBankError("El título de misión no es válido.")
    if type(mission.minutes) is not int or not 1 <= mission.minutes <= 10:
        raise PracticeBankError("La duración de misión no es válida.")
    if type(question_count) is not int or not 1 <= question_count <= MAX_QUESTION_COUNT:
        raise PracticeBankError("El número de preguntas solicitado no es válido.")

    exercise_bank = tuple(bank) if bank is not None else load_exercise_bank()
    matching = tuple(
        exercise
        for exercise in exercise_bank
        if _normalize(exercise.topic) == _normalize(mission.topic)
        and exercise.skill == mission.skill
        and exercise.level == mission.level
    )
    if len(matching) < question_count:
        raise PracticeBankError(
            "No hay suficientes preguntas originales para este tema, destreza y nivel."
        )

    mission_seed = mission.mission_id.encode("utf-8")
    offset = int.from_bytes(sha256(mission_seed).digest()[:4])
    start = offset % len(matching)
    rotated = matching[start:] + matching[:start]
    selected = rotated[:question_count]
    questions = tuple(_public_question(mission_seed, exercise) for exercise in selected)
    # Identifica el contenido publicado, nunca al alumno ni a un intento individual.
    identity = json.dumps([
        mission.mission_id, mission.level, mission.skill, mission.topic,
        [(q.question_id, q.question, q.options) for q in questions],
    ], separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return PracticeActivity(
        activity_id=f"practice-v2-{sha256(identity).hexdigest()[:32]}",
        level=mission.level,
        topic=mission.topic,
        title_es=mission.title_es,
        minutes=mission.minutes,
        questions=questions,
    )


def build_practice_session(
    snapshot: LearnerSnapshot,
    today: date,
    *,
    bank: Sequence[Exercise] | None = None,
    question_count: int = DEFAULT_QUESTION_COUNT,
) -> tuple[DailyMission, PracticeActivity]:
    """Elige una misión que el banco pueda convertir en actividad hoy."""
    if not isinstance(snapshot, LearnerSnapshot):
        raise PracticeBankError("La actividad necesita un perfil de aprendizaje válido.")
    if type(question_count) is not int or not 1 <= question_count <= MAX_QUESTION_COUNT:
        raise PracticeBankError("El número de preguntas solicitado no es válido.")

    exercise_bank = tuple(bank) if bank is not None else load_exercise_bank()
    if len({exercise.exercise_id for exercise in exercise_bank}) != len(exercise_bank):
        raise PracticeBankError("Los identificadores del banco deben ser únicos.")
    counts: Counter[tuple[str, str, str]] = Counter()
    canonical_topics: dict[tuple[str, str, str], str] = {}
    for exercise in exercise_bank:
        key = (exercise.level, exercise.skill, _normalize(exercise.topic))
        counts[key] += 1
        canonical_topics.setdefault(key, exercise.topic)
    # El orden del banco fija la secuencia de temas por nivel.
    covered = {
        (skill, topic): canonical_topics[(level, skill, topic)]
        for (level, skill, topic), count in counts.items()
        if level == snapshot.estimated_level and count >= question_count
    }
    eligible_evidence = tuple(
        replace(item, topic=covered[(item.skill, _normalize(item.topic))])
        for item in snapshot.evidence
        if (item.skill, _normalize(item.topic)) in covered
    )
    planning_snapshot = LearnerSnapshot(
        estimated_level=snapshot.estimated_level,
        current_streak_days=snapshot.current_streak_days,
        evidence=eligible_evidence,
    )
    mission = build_daily_mission(planning_snapshot, today)
    if snapshot.evidence and not eligible_evidence:
        # Es un repaso disponible, no el inicio de la ruta de un alumno nuevo.
        mission = replace(
            mission,
            title_es="Misión de hoy: repaso de base",
            reason_es="Un repaso breve nos ayudará a ajustar tu siguiente reto.",
            completion_message_es="Misión completada: usaremos este resultado en tu ruta.",
        )
    elif len(eligible_evidence) < len(snapshot.evidence):
        mission = replace(
            mission,
            reason_es=(
                "Entre los temas con práctica disponible, este es un buen siguiente paso "
                "para ti."
            ),
        )
    if not eligible_evidence and (mission.skill, _normalize(mission.topic)) not in covered:
        raise PracticeBankError(
            "El banco no tiene suficientes preguntas para una misión inicial de este nivel."
        )
    if eligible_evidence:
        mission = _introduce_new_topic(planning_snapshot, mission, today, covered)
    if question_count != DEFAULT_QUESTION_COUNT:
        # La misión genérica presupone tres preguntas. La actividad puede tener otra longitud.
        mission = replace(
            mission,
            reason_es=(
                mission.reason_es if snapshot.evidence
                else "Este primer reto nos ayudará a personalizar tu siguiente sesión."
            ),
            steps=tuple(
                replace(step, instruction_es="Responde la actividad y explica una de tus decisiones.")
                if step.kind == "challenge" else step
                for step in mission.steps
            ),
        )
    activity = build_activity(mission, bank=exercise_bank, question_count=question_count)
    return mission, activity


def _introduce_new_topic(
    snapshot: LearnerSnapshot,
    review: DailyMission,
    today: date,
    covered: Mapping[tuple[str, str], str],
) -> DailyMission:
    """Avanza solo si no hay refuerzos ni repasos pendientes entre los temas jugables."""
    practiced = _aggregate(snapshot.evidence)
    if any(
        item.accuracy < 0.70 or (today - item.last_practiced_at).days >= 7
        for item in practiced
    ):
        return review
    seen = {(item.skill, _normalize(item.topic)) for item in practiced}
    for (skill, key), topic in covered.items():
        if (skill, key) in seen or key == "tu punto de partida":
            continue
        return replace(
            review,
            mission_id=f"{today.isoformat()}:new:{skill}:{key.replace(' ', '-')}",
            topic=topic,
            skill=skill,
            title_es=f"Misión de hoy: descubre {topic}",
            reason_es=(
                "Has acertado al menos el 70 % en cada tema practicado del banco disponible. "
                "Hoy probamos un tema nuevo de tu nivel."
            ),
            steps=(
                MissionStep("warm_up", 1, f"Piensa en un ejemplo de {topic}."),
                MissionStep("challenge", 4, "Responde las tres preguntas y explica una elección."),
                MissionStep("reflect", 2, "Revisa las explicaciones y anota algo que hayas aprendido."),
            ),
            completion_message_es="Tema nuevo practicado. Usaremos el resultado en tu ruta.",
        )
    return review


def public_activity(activity: PracticeActivity) -> dict[str, object]:
    """Devuelve el contrato JSON para frontend sin soluciones ni feedback."""
    if not isinstance(activity, PracticeActivity):
        raise PracticeBankError("La actividad no es válida.")
    return {
        "activity_id": activity.activity_id,
        "level": activity.level,
        "topic": activity.topic,
        "title_es": activity.title_es,
        "minutes": activity.minutes,
        "questions": [
            {
                "question_id": question.question_id,
                "question": question.question,
                "options": list(question.options),
            }
            for question in activity.questions
        ],
    }


def evaluate_answers(
    mission: DailyMission,
    answers: Mapping[str, int],
    *,
    bank: Sequence[Exercise] | None = None,
    question_count: int = DEFAULT_QUESTION_COUNT,
) -> PracticeResult:
    """Corrige la entrega completa y devuelve feedback solo después de responder."""
    if not isinstance(answers, Mapping):
        raise PracticeSubmissionError("Las respuestas deben ser un objeto por pregunta.")
    exercise_bank = tuple(bank) if bank is not None else load_exercise_bank()
    activity = build_activity(
        mission,
        bank=exercise_bank,
        question_count=question_count,
    )
    expected_ids = {question.question_id for question in activity.questions}
    if set(answers) != expected_ids:
        raise PracticeSubmissionError(
            "La entrega debe incluir exactamente las preguntas de esta actividad."
        )

    by_id = {exercise.exercise_id: exercise for exercise in exercise_bank}
    feedback: list[QuestionFeedback] = []
    correct_answers = 0
    for question in activity.questions:
        selected = answers[question.question_id]
        exercise = by_id[question.question_id]
        if type(selected) is not int or not 0 <= selected < len(exercise.options):
            raise PracticeSubmissionError(
                f"La opción enviada para {question.question_id} no es válida."
            )
        correct_answer = exercise.options[exercise.correct_option]
        is_correct = question.options[selected] == correct_answer
        correct_answers += is_correct
        feedback.append(
            QuestionFeedback(
                question_id=question.question_id,
                selected_option=selected,
                correct=is_correct,
                correct_option=question.options.index(correct_answer),
                explanation_es=exercise.explanation_es,
            )
        )

    return PracticeResult(
        activity_id=activity.activity_id,
        correct_answers=correct_answers,
        total_answers=len(feedback),
        feedback=tuple(feedback),
    )


def _parse_exercise(item: object) -> Exercise:
    if not isinstance(item, dict):
        raise PracticeBankError("Cada ejercicio debe ser un objeto JSON.")
    exercise_id = _required_text(item, "id", 80)
    topic = _required_text(item, "topic", 120)
    skill = _required_text(item, "skill", 40)
    level = _required_text(item, "level", 8)
    question = _required_text(item, "question", 500)
    explanation = _required_text(item, "explanation_es", 500)
    options = item.get("options")
    correct_option = item.get("correct_option")
    if skill not in SUPPORTED_SKILLS or level not in SUPPORTED_LEVELS:
        raise PracticeBankError(f"El ejercicio {exercise_id} tiene destreza o nivel no válido.")
    if not isinstance(options, list) or not 2 <= len(options) <= 6:
        raise PracticeBankError(f"Las opciones de {exercise_id} no son válidas.")
    if any(
        not isinstance(option, str) or not option.strip() or len(option) > 160
        for option in options
    ):
        raise PracticeBankError(f"Las opciones de {exercise_id} no son válidas.")
    if len({_normalize(option) for option in options}) != len(options):
        raise PracticeBankError(f"Las opciones de {exercise_id} deben ser distintas.")
    if type(correct_option) is not int or not 0 <= correct_option < len(options):
        raise PracticeBankError(f"La respuesta correcta de {exercise_id} no es válida.")
    return Exercise(
        exercise_id=exercise_id,
        topic=topic,
        skill=skill,
        level=level,
        question=question,
        options=tuple(option.strip() for option in options),
        correct_option=correct_option,
        explanation_es=explanation,
    )


def _required_text(source: Mapping[str, object], key: str, max_chars: int) -> str:
    value = source.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > max_chars:
        raise PracticeBankError(f"El campo {key} falta o no es válido.")
    if "\n" in value or "\r" in value:
        raise PracticeBankError(f"El campo {key} no puede tener saltos de línea.")
    return value.strip()


def _normalize(value: str) -> str:
    return " ".join(value.casefold().split())


def _public_question(mission_seed: bytes, exercise: Exercise) -> PublicQuestion:
    option_seed = mission_seed + b":" + exercise.exercise_id.encode("utf-8")
    offset = int.from_bytes(sha256(option_seed).digest()[:4]) % len(exercise.options)
    options = exercise.options[offset:] + exercise.options[:offset]
    return PublicQuestion(
        question_id=exercise.exercise_id,
        question=exercise.question,
        options=options,
    )
