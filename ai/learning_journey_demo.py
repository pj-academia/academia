"""Dos días de un alumno sintético, desde el diagnóstico hasta el contexto del tutor."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

from ai.learning_path import practice
from ai.learning_path.service import LearnerSnapshot, record_mission_result
from ai.memory.chroma_store import ChromaMemoryStore
from ai.memory.retrieval import MemoryRecord
from ai.memory.service import MemoryContextService
from ai.placement import service as placement
from ai.tutor.service import TutorTurnService

TEST = Path(__file__).resolve().parents[1] / "content" / "placement-test-v1.json"
QUESTION = "¿Qué debería practicar ahora?"


class DemoEmbedding:
    """La similitud 0,60 fuerza la vía de recuperación por progreso."""

    def embed_text(self, text: str) -> tuple[float, ...]:
        if text != QUESTION:
            raise ValueError("Esta demo solo acepta su consulta sintética.")
        return (1.0, 0.0)


def simulate_days(score: int, hits: int, store: ChromaMemoryStore) -> dict[str, object]:
    """Usa respuestas simuladas. El cálculo de notas y la recuperación son reales."""
    test = placement.load_test(TEST)
    published = placement.public_test(test)
    if type(score) is not int or not 0 <= score <= len(published["items"]):
        raise ValueError("Puntuación del diagnóstico fuera de rango.")
    answers = {
        row["id"]: (row["correct_option"] + (i >= score)) % len(row["options"])
        for i, row in enumerate(test["items"])
    }
    diagnosis = placement.evaluate_answers(test, answers)
    today = date(2026, 12, 1)
    profile = LearnerSnapshot(diagnosis.level, 0, ())
    bank = practice.load_exercise_bank()
    mission, activity = practice.build_practice_session(profile, today, bank=bank)
    if type(hits) is not int or not 0 <= hits <= len(activity.questions):
        raise ValueError("Puntuación de la práctica fuera de rango.")
    options = {e.exercise_id: e.options[e.correct_option] for e in bank}
    choices = {}
    for i, item in enumerate(activity.questions):
        index = item.options.index(options[item.question_id])
        choices[item.question_id] = (index + (i >= hits)) % len(item.options)
    result = practice.evaluate_answers(mission, choices, bank=bank)
    updated = record_mission_result(
        profile, mission, correct_answers=result.correct_answers,
        total_answers=result.total_answers, completed_at=today,
    )
    tomorrow, new_activity = practice.build_practice_session(
        updated, today + timedelta(days=1), bank=bank
    )
    # La nota procede de la corrección del servidor. No se infieren errores personales.
    owner = "demo-" + uuid4().hex
    summary = (
        f"En la prueba de {mission.topic} obtuvo "
        f"{result.correct_answers}/{result.total_answers}."
    )
    record = MemoryRecord(result.activity_id, owner, "progress", summary, (0.6, 0.8))

    def prepare() -> dict:
        tutor = TutorTurnService(MemoryContextService(DemoEmbedding(), store), model="demo")
        request = tutor.prepare(
            QUESTION, user_id=owner, estimated_level=updated.estimated_level,
            daily_mission=tomorrow,
        )
        if request["store"] is not False or owner in json.dumps(request):
            raise AssertionError("El turno contiene datos de identificación.")
        return json.loads(request["input"][0]["content"])

    before = prepare()
    store.upsert_memory(record, user_id=owner)
    try:
        context = prepare()
    finally:
        store.delete_memory(record.memory_id, user_id=owner)
    removed = prepare()
    if (
        before != removed
        or before["educational_memory"]["memories"]
        or context["educational_memory"]["memories"] != [
            {"memory_id": record.memory_id, "memory_type": "progress", "content": summary}
        ]
        or context["daily_mission"]["topic"] != new_activity.topic
        or context["estimated_level"] != diagnosis.level
        or context["daily_mission"]["level"] != diagnosis.level
    ):
        raise AssertionError("La nota, la misión o el borrado no coinciden con el turno.")
    for payload in (published, practice.public_activity(activity),
                    practice.public_activity(new_activity), context):
        if any(name in json.dumps(payload) for name in ("correct_option", "explanation_es")):
            raise AssertionError("Una solución salió del corrector antes del intento.")
    return {
        "score": diagnosis.score, "level": diagnosis.level,
        "hits": result.correct_answers, "count": result.total_answers,
        "initial_topic": mission.topic, "next_topic": new_activity.topic,
        "summary": summary, "reason": tomorrow.reason_es,
    }


def main() -> None:
    import chromadb
    from chromadb.config import Settings

    client = chromadb.EphemeralClient(Settings(anonymized_telemetry=False))
    name = "demo-progress-" + uuid4().hex
    store = ChromaMemoryStore.from_client(client, collection_name=name)
    try:
        print("Dos días simulados con Chroma temporal y vectores fijos. Sin llamadas a OpenAI.")
        for score in (3, 5, 8, 11):
            for hits in (1, 3):
                row = simulate_days(score, hits, store)
                print(f"{row['score']}/12 · {row['level']} · {row['hits']}/{row['count']} "
                      f"→ {row['next_topic']}")
        print("Se verificaron el nivel, el progreso en el turno del tutor y su borrado.")
    finally:
        client.delete_collection(name)


if __name__ == "__main__":
    main()
