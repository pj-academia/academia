"""Demuestra memoria entre procesos sin red, modelo ni datos reales."""

from __future__ import annotations

import json
import multiprocessing
from multiprocessing.connection import Connection
from tempfile import TemporaryDirectory

from ai.memory.chroma_store import ChromaMemoryStore
from ai.memory.extraction import (
    MEMORY_EXTRACTION_PROMPT_VERSION,
    ExistingMemory,
    MemoryExtractionService,
)
from ai.memory.retrieval import MemoryRecord
from ai.memory.service import MemoryContextService
from ai.tutor.service import TutorTurnService


QUERY = "Can we practise present perfect?"
DIFFICULTY_MESSAGE = "I always confuse the present perfect with the past simple."
DIFFICULTY = "Confunde present perfect y past simple."
OTHER_STUDENT = "Prepara una entrevista de trabajo en inglés."
UNRELATED = "Practicó vocabulario de viajes."
COLLECTION = "tutor_memory_journey_demo"


class ScriptedMemoryGenerator:
    """Propuesta fija para probar el validador sin un proveedor externo."""

    def __init__(self, *, fail_if_called: bool = False) -> None:
        self.fail_if_called = fail_if_called
        self.call_count = 0

    def generate(
        self,
        interaction: str,
        *,
        existing_memories: tuple[ExistingMemory, ...],
        prompt_version: str,
    ) -> dict[str, object]:
        self.call_count += 1
        if self.fail_if_called:
            raise AssertionError("Una fuente bloqueada no debe llamar al generador.")
        if (
            interaction != DIFFICULTY_MESSAGE
            or existing_memories
            or prompt_version != MEMORY_EXTRACTION_PROMPT_VERSION
        ):
            raise AssertionError("La demo recibió una interacción inesperada.")
        return {
            "action": "create",
            "target_memory_id": None,
            "memory_type": "progress",
            "content": DIFFICULTY,
            "topic": "present perfect y past simple",
            "importance": 2,
            "confidence": 0.91,
            "reason": "Dificultad de aprendizaje expresada por el alumno.",
        }


class FixedEmbeddings:
    """Vectores de ejemplo; no miden comprensión semántica."""

    def embed_text(self, text: str) -> tuple[float, ...]:
        return {
            QUERY: (1.0, 0.0),
            DIFFICULTY: (0.95, 0.05),
            OTHER_STUDENT: (1.0, 0.0),
            UNRELATED: (0.0, 1.0),
        }[text]


def _prepared_memories(store: ChromaMemoryStore, user_id: str) -> list[dict[str, str]]:
    service = MemoryContextService(FixedEmbeddings(), store)
    tutor = TutorTurnService(service, model="demo-without-api-call")
    request = tutor.prepare(QUERY, user_id=user_id, estimated_level="B1")
    if request["store"] is not False or user_id in json.dumps(request):
        raise AssertionError("La petición del tutor contiene datos internos del alumno.")
    context = json.loads(request["input"][0]["content"])
    return context["educational_memory"]["memories"]


def _worker(stage: str, folder: str, sender: Connection) -> None:
    """Cada etapa termina el proceso para cerrar Chroma antes de reabrirlo."""
    try:
        import chromadb
        from chromadb.config import Settings

        client = chromadb.PersistentClient(
            path=folder, settings=Settings(anonymized_telemetry=False)
        )
        store = ChromaMemoryStore.from_client(client, collection_name=COLLECTION)
        if stage == "seed":
            baseline = _prepared_memories(store, "student-1")
            generator = ScriptedMemoryGenerator()
            decision = MemoryExtractionService(generator).propose(DIFFICULTY_MESSAGE)
            if (
                decision.action != "create"
                or decision.memory_type is None
                or decision.content is None
                or decision.importance is None
            ):
                raise AssertionError("La dificultad no produjo una memoria válida.")
            store.upsert_memory(
                MemoryRecord(
                    memory_id="difficulty",
                    user_id="student-1",
                    memory_type=decision.memory_type,
                    content=decision.content,
                    embedding=FixedEmbeddings().embed_text(decision.content),
                    importance=decision.importance,
                ),
                user_id="student-1",
            )
            # Estos registros adicionales son datos sintéticos para probar aislamiento.
            for memory_id, owner, content, vector in (
                ("difficulty", "student-2", OTHER_STUDENT, (1.0, 0.0)),
                ("travel", "student-1", UNRELATED, (0.0, 1.0)),
            ):
                store.upsert_memory(
                    MemoryRecord(
                        memory_id=memory_id,
                        user_id=owner,
                        memory_type="progress",
                        content=content,
                        embedding=vector,
                    ),
                    user_id=owner,
                )
            sender.send(
                {
                    "baseline": baseline,
                    "extraction_action": decision.action,
                    "extraction_confidence": decision.confidence,
                    "seed_generator_calls": generator.call_count,
                }
            )
        elif stage == "recall":
            sender.send(
                {
                    "next_session": _prepared_memories(store, "student-1"),
                    "other_student": _prepared_memories(store, "student-2"),
                }
            )
        elif stage == "delete":
            store.delete_memory("difficulty", user_id="student-1")
            blocked_generator = ScriptedMemoryGenerator(fail_if_called=True)
            blocked_decision = MemoryExtractionService(blocked_generator).propose(
                DIFFICULTY_MESSAGE,
                source_blocked=True,
            )
            sender.send(
                {
                    "after_deletion": _prepared_memories(store, "student-1"),
                    "other_after_deletion": _prepared_memories(store, "student-2"),
                    "blocked_source_action": blocked_decision.action,
                    "blocked_generator_calls": blocked_generator.call_count,
                }
            )
        else:
            raise ValueError("Etapa de demostración desconocida.")
    except Exception as error:
        sender.send({"error": type(error).__name__, "detail": str(error)[:200]})
    finally:
        sender.close()


def _run_stage(stage: str, folder: str) -> dict[str, object]:
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=_worker, args=(stage, folder, sender))
    try:
        try:
            process.start()
        finally:
            sender.close()
        process.join(timeout=45)
        if process.is_alive():
            process.terminate()
            process.join()
            raise RuntimeError(f"La etapa {stage} agotó el tiempo de espera.")
        if process.exitcode != 0 or not receiver.poll():
            raise RuntimeError(f"La etapa {stage} terminó sin resultado.")
        result = receiver.recv()
        if "error" in result:
            if result["error"] == "ImportError":
                raise ImportError("Chroma no está instalado.")
            raise RuntimeError(
                f"La etapa {stage} falló: {result['error']}: {result['detail']}."
            )
        return result
    finally:
        receiver.close()


def run_journey() -> dict[str, object]:
    """Comprueba recuperación, aislamiento y borrado en procesos distintos."""
    with TemporaryDirectory(prefix="jupiter-memory-") as folder:
        baseline = _run_stage("seed", folder)
        recalled = _run_stage("recall", folder)
        deleted = _run_stage("delete", folder)

    expected_own = [
        {"memory_id": "difficulty", "memory_type": "progress", "content": DIFFICULTY}
    ]
    expected_other = [
        {"memory_id": "difficulty", "memory_type": "progress", "content": OTHER_STUDENT}
    ]
    if (
        baseline["baseline"] != []
        or baseline["extraction_action"] != "create"
        or baseline["extraction_confidence"] != 0.91
        or baseline["seed_generator_calls"] != 1
        or recalled["next_session"] != expected_own
        or recalled["other_student"] != expected_other
        or deleted["after_deletion"] != []
        or deleted["other_after_deletion"] != expected_other
        or deleted["blocked_source_action"] != "discard"
        or deleted["blocked_generator_calls"] != 0
    ):
        raise AssertionError("El recorrido de extracción, memoria y tutor no es válido.")
    return {**baseline, **recalled, **deleted}


def main() -> None:
    try:
        result = run_journey()
    except ImportError as error:
        raise SystemExit("Instala requirements-chroma.txt para ejecutar la demo.") from error
    print("Demo local: extracción validada, Chroma persistente y tutor sin OpenAI.")
    print("Primera sesión, antes de guardar la dificultad:", result["baseline"])
    print("Extracción validada de la dificultad:", result["extraction_action"])
    print("Nueva sesión, contexto preparado para el tutor:", result["next_session"])
    print("Otro alumno, mismo ID lógico pero memoria propia:", result["other_student"])
    print("Tras borrar la dificultad del primer alumno:", result["after_deletion"])
    print("Reextracción desde una fuente bloqueada:", result["blocked_source_action"])
    print("La memoria del otro alumno sigue disponible:", result["other_after_deletion"])


if __name__ == "__main__":
    main()
