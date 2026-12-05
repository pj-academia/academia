"""Demo sin red del ciclo: evidencia -> misión -> resultado -> nueva misión."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Sequence

from ai.learning_path.service import (
    DailyMission,
    LearnerSnapshot,
    PracticeEvidence,
    build_daily_mission,
    record_mission_result,
)


@dataclass(frozen=True)
class DemoStep:
    day: date
    mission: DailyMission
    result_correct_answers: int | None
    result_total_answers: int | None


@dataclass(frozen=True)
class DemoReport:
    initial_mission: DemoStep
    next_mission: DemoStep
    evidence_count_after_completion: int


def run_demo() -> DemoReport:
    """Muestra que un resultado modifica la recomendación posterior.

    Usa fechas y resultados fijos, vive solo en memoria y no llama a un modelo,
    una API ni una base de datos.
    """
    today = date(2026, 11, 28)
    initial_snapshot = LearnerSnapshot(
        estimated_level="A2",
        current_streak_days=2,
        evidence=(
            PracticeEvidence("past simple", "grammar", 3, 5, date(2026, 11, 27)),
            PracticeEvidence(
                "travel vocabulary",
                "vocabulary",
                9,
                10,
                date(2026, 11, 14),
            ),
        ),
    )
    first_mission = build_daily_mission(initial_snapshot, today)
    updated_snapshot = record_mission_result(
        initial_snapshot,
        first_mission,
        correct_answers=5,
        total_answers=5,
        completed_at=today,
    )
    next_mission = build_daily_mission(updated_snapshot, today + timedelta(days=1))

    return DemoReport(
        initial_mission=DemoStep(today, first_mission, 5, 5),
        next_mission=DemoStep(today + timedelta(days=1), next_mission, None, None),
        evidence_count_after_completion=len(updated_snapshot.evidence),
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Imprime el informe como JSON.")
    args = parser.parse_args(argv)
    report = run_demo()

    if args.json:
        print(json.dumps(asdict(report), ensure_ascii=False, default=str))
        return 0

    print("Demo del ciclo de aprendizaje adaptativo, sin API ni créditos.\n")
    first = report.initial_mission
    print(f"1. {first.day}: {first.mission.title_es}")
    print(f"   Motivo: {first.mission.reason_es}")
    print(f"   Resultado simulado: {first.result_correct_answers}/{first.result_total_answers}.")
    following = report.next_mission
    print(f"2. {following.day}: {following.mission.title_es}")
    print(f"   Motivo: {following.mission.reason_es}")
    print(
        "   La siguiente misión cambia porque el resultado anterior se convirtió "
        "en evidencia educativa."
    )
    print(
        "\nEvidencias agregadas tras completar la primera misión: "
        f"{report.evidence_count_after_completion}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
