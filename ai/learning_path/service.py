"""Motor determinista de misiones breves y personalizadas.

No conoce identidades ni persiste datos. El backend debe proporcionar solo la
evidencia educativa autorizada del alumno y guardar, si procede, el resultado
de cada misión. Mantener la planificación fuera del proveedor de LLM permite
explicar por qué se ha elegido una actividad y probarla sin coste.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date


SUPPORTED_LEVELS = frozenset({"A1", "A2", "B1", "B2+"})
SUPPORTED_SKILLS = frozenset({"grammar", "vocabulary", "comprehension", "writing"})


class LearningPathError(ValueError):
    """La evidencia recibida no permite crear una misión segura."""


@dataclass(frozen=True)
class PracticeEvidence:
    """Resultado agregado de un alumno en un tema concreto.

    ``correct_answers`` y ``total_answers`` son contadores, no respuestas ni
    texto de conversación. Así se reduce la información necesaria para decidir
    la siguiente práctica.
    """

    topic: str
    skill: str
    correct_answers: int
    total_answers: int
    last_practiced_at: date

    def __post_init__(self) -> None:
        if not isinstance(self.topic, str) or not self.topic.strip():
            raise LearningPathError("Cada evidencia debe indicar un tema.")
        if self.skill not in SUPPORTED_SKILLS:
            raise LearningPathError(f"La destreza {self.skill!r} no está admitida.")
        if isinstance(self.correct_answers, bool) or not isinstance(self.correct_answers, int):
            raise LearningPathError("Las respuestas correctas deben ser un entero.")
        if isinstance(self.total_answers, bool) or not isinstance(self.total_answers, int):
            raise LearningPathError("El número de respuestas debe ser un entero.")
        if self.total_answers <= 0 or not 0 <= self.correct_answers <= self.total_answers:
            raise LearningPathError("Los contadores de resultados no son válidos.")
        if not isinstance(self.last_practiced_at, date):
            raise LearningPathError("La fecha de práctica debe ser una fecha válida.")

    @property
    def accuracy(self) -> float:
        return self.correct_answers / self.total_answers


@dataclass(frozen=True)
class LearnerSnapshot:
    """Información mínima para preparar una práctica diaria."""

    estimated_level: str
    current_streak_days: int
    evidence: tuple[PracticeEvidence, ...]

    def __post_init__(self) -> None:
        if self.estimated_level not in SUPPORTED_LEVELS:
            raise LearningPathError("El nivel estimado no está admitido.")
        if isinstance(self.current_streak_days, bool) or not isinstance(
            self.current_streak_days, int
        ):
            raise LearningPathError("La racha debe ser un número entero.")
        if self.current_streak_days < 0:
            raise LearningPathError("La racha no puede ser negativa.")
        if not isinstance(self.evidence, tuple):
            raise LearningPathError("La evidencia debe ser una tupla inmutable.")


@dataclass(frozen=True)
class MissionStep:
    """Un paso breve, visible para el alumno, de una misión."""

    kind: str
    minutes: int
    instruction_es: str


@dataclass(frozen=True)
class DailyMission:
    """Plan explicable que el backend puede entregar al frontend."""

    mission_id: str
    level: str
    topic: str
    skill: str
    title_es: str
    reason_es: str
    minutes: int
    steps: tuple[MissionStep, ...]
    completion_message_es: str


@dataclass(frozen=True)
class _TopicAggregate:
    topic: str
    skill: str
    correct_answers: int
    total_answers: int
    last_practiced_at: date

    @property
    def accuracy(self) -> float:
        return self.correct_answers / self.total_answers


def build_daily_mission(snapshot: LearnerSnapshot, today: date) -> DailyMission:
    """Devuelve una única misión diaria de siete minutos como máximo.

    La prioridad es deliberadamente sencilla y explicable: primero las
    dificultades de precisión, después los temas olvidados y finalmente el
    mantenimiento. Los desempates son estables, para evitar recomendaciones
    arbitrarias entre sesiones.
    """
    if not isinstance(today, date):
        raise LearningPathError("La fecha de hoy debe ser válida.")

    if not snapshot.evidence:
        return _first_mission(snapshot.estimated_level, today)

    candidates = _aggregate(snapshot.evidence)
    selected = max(candidates, key=lambda candidate: _priority(candidate, today))
    days_since_practice = max((today - selected.last_practiced_at).days, 0)
    reason = _reason_for(selected, days_since_practice)

    return DailyMission(
        mission_id=_mission_id(today, selected.skill, selected.topic),
        level=snapshot.estimated_level,
        topic=selected.topic,
        skill=selected.skill,
        title_es=f"Misión de hoy: {selected.topic}",
        reason_es=reason,
        minutes=7,
        steps=_steps_for(selected.topic, selected.skill),
        completion_message_es=_completion_message(snapshot.current_streak_days),
    )


def record_mission_result(
    snapshot: LearnerSnapshot,
    mission: DailyMission,
    *,
    correct_answers: int,
    total_answers: int,
    completed_at: date,
) -> LearnerSnapshot:
    """Añade evidencia de una misión terminada sin alterar el estado original.

    El backend autentica al alumno y persiste el resultado. Esta función solo
    transforma el estado educativo ya autorizado. La racha se mantiene porque
    calcularla correctamente requiere el historial de días que posee el
    backend, no el motor de recomendaciones.
    """
    if not isinstance(mission, DailyMission):
        raise LearningPathError("El resultado debe corresponder a una misión válida.")
    if mission.level != snapshot.estimated_level:
        raise LearningPathError("La misión no corresponde al nivel actual del alumno.")

    result = PracticeEvidence(
        topic=mission.topic,
        skill=mission.skill,
        correct_answers=correct_answers,
        total_answers=total_answers,
        last_practiced_at=completed_at,
    )
    return LearnerSnapshot(
        estimated_level=snapshot.estimated_level,
        current_streak_days=snapshot.current_streak_days,
        evidence=(*snapshot.evidence, result),
    )


def _aggregate(evidence: tuple[PracticeEvidence, ...]) -> tuple[_TopicAggregate, ...]:
    grouped: dict[tuple[str, str], list[PracticeEvidence]] = defaultdict(list)
    for item in evidence:
        grouped[(item.topic.strip(), item.skill)].append(item)

    aggregates = []
    for (topic, skill), items in grouped.items():
        aggregates.append(
            _TopicAggregate(
                topic=topic,
                skill=skill,
                correct_answers=sum(item.correct_answers for item in items),
                total_answers=sum(item.total_answers for item in items),
                last_practiced_at=max(item.last_practiced_at for item in items),
            )
        )
    return tuple(aggregates)


def _priority(candidate: _TopicAggregate, today: date) -> tuple[float, int, str, str]:
    days_since_practice = max((today - candidate.last_practiced_at).days, 0)
    # Máximo 30 puntos de repaso espaciado: la precisión sigue siendo el factor
    # principal y un tema reciente con muchos fallos no queda escondido.
    score = (1 - candidate.accuracy) * 100 + min(days_since_practice, 15) * 2
    return (score, days_since_practice, candidate.topic.casefold(), candidate.skill)


def _reason_for(candidate: _TopicAggregate, days_since_practice: int) -> str:
    if candidate.accuracy < 0.7:
        return (
            "Es el punto que más conviene reforzar: tus últimos intentos "
            "muestran margen de mejora."
        )
    if days_since_practice >= 7:
        return "Lo recuperamos ahora para consolidarlo antes de que se enfríe."
    return "Lo practicamos de nuevo para afianzar lo que ya estás construyendo."


def _first_mission(level: str, today: date) -> DailyMission:
    return DailyMission(
        mission_id=f"{today.isoformat()}:start:placement",
        level=level,
        topic="tu punto de partida",
        skill="comprehension",
        title_es="Misión de hoy: descubre tu punto de partida",
        reason_es="Con tres retos breves podremos personalizar tu siguiente sesión.",
        minutes=6,
        steps=(
            MissionStep("warm_up", 1, "Lee un ejemplo y elige la opción que te suene más natural."),
            MissionStep("challenge", 3, "Responde tres retos cortos de inglés sin mirar pistas."),
            MissionStep(
                "reflect",
                2,
                "Revisa la explicación y marca qué quieres practicar primero.",
            ),
        ),
        completion_message_es="Has creado el punto de partida de tu ruta personalizada.",
    )


def _steps_for(topic: str, skill: str) -> tuple[MissionStep, ...]:
    practice_instruction = {
        "grammar": f"Resuelve tres frases cortas sobre {topic} y explica una de tus decisiones.",
        "vocabulary": f"Recupera palabras de {topic} y úsalas en una frase propia.",
        "comprehension": f"Lee un texto breve de {topic} y encuentra la idea clave.",
        "writing": (
            f"Escribe dos frases sobre {topic}; después mejora una con la sugerencia "
            "del tutor."
        ),
    }[skill]
    return (
        MissionStep("warm_up", 1, f"Recuerda sin pistas una regla o ejemplo sobre {topic}."),
        MissionStep("challenge", 4, practice_instruction),
        MissionStep(
            "reflect",
            2,
            "Compara tu respuesta con la explicación y guarda una idea clave.",
        ),
    )


def _completion_message(current_streak_days: int) -> str:
    if current_streak_days == 0:
        return "Primera misión completada: mañana tendrás un reto conectado con este resultado."
    return "Misión completada: tu siguiente reto partirá de lo que acabas de demostrar."


def _mission_id(today: date, skill: str, topic: str) -> str:
    normalized_topic = "-".join(topic.casefold().split())
    return f"{today.isoformat()}:{skill}:{normalized_topic}"
