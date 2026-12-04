"""Demo de un reto real, su corrección y la siguiente misión, sin API ni red."""

from __future__ import annotations

from datetime import date, timedelta

from ai.learning_path.practice import (
    build_activity,
    evaluate_answers,
    load_exercise_bank,
    public_activity,
)
from ai.learning_path.service import (
    LearnerSnapshot,
    PracticeEvidence,
    build_daily_mission,
    record_mission_result,
)


def main() -> int:
    today = date(2026, 12, 4)
    snapshot = LearnerSnapshot(
        estimated_level="A2",
        current_streak_days=2,
        evidence=(
            PracticeEvidence("past simple", "grammar", 3, 5, today - timedelta(days=1)),
            PracticeEvidence(
                "travel vocabulary",
                "vocabulary",
                9,
                10,
                today - timedelta(days=14),
            ),
        ),
    )
    mission = build_daily_mission(snapshot, today)
    bank = load_exercise_bank()
    activity = build_activity(mission, bank=bank)

    print("Misión:", mission.title_es)
    print("Por qué:", mission.reason_es)
    print("Preguntas para el alumno:")
    for number, question in enumerate(activity.questions, start=1):
        print(f"  {number}. {question.question}")
        for option_index, option in enumerate(question.options):
            print(f"     {option_index + 1}) {option}")

    # Respuestas guionizadas para esta demostración local. La API solo devuelve
    # estas opciones después de que la persona envíe su propio formulario.
    private_items = {item.exercise_id: item for item in bank}
    answers = {
        question.question_id: question.options.index(
            private_items[question.question_id].options[
                private_items[question.question_id].correct_option
            ]
        )
        for question in activity.questions
    }
    result = evaluate_answers(mission, answers, bank=bank)
    print(f"Resultado simulado: {result.correct_answers}/{result.total_answers}.")
    for item in result.feedback:
        status = "Correcta" if item.correct else "Repásala"
        print(f"  {status}: {item.explanation_es}")

    updated_snapshot = record_mission_result(
        snapshot,
        mission,
        correct_answers=result.correct_answers,
        total_answers=result.total_answers,
        completed_at=today,
    )
    following = build_daily_mission(updated_snapshot, today + timedelta(days=1))
    print("Siguiente misión:", following.title_es)
    print("Contrato para el frontend:")
    print(public_activity(activity))
    print("Las respuestas correctas permanecen fuera del contrato público.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

