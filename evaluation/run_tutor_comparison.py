"""Ejecuta una comparación por pares del tutor con y sin memoria educativa."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import sys
import time
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from ai.embeddings.openai_provider import OpenAIEmbeddingProvider
from ai.evaluation.tutor_record import build_tutor_evaluation_record
from ai.memory.chroma_store import MEMORY_TYPES, ChromaMemoryStore
from ai.memory.retrieval import MemoryRecord
from ai.memory.service import MemoryContext, MemoryContextPolicy, MemoryContextService, RetrievalTrace
from ai.tutor.openai_responder import OpenAITutorResponder
from ai.tutor.service import TUTOR_PROMPT_VERSION, TutorTurnService


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "evaluation" / "datasets" / "memory-evaluation-v1.json"
BILINGUAL_DATASET = DEFAULT_DATASET.with_name("memory-evaluation-en-es-v2.json")
STYLE_DATASET = DEFAULT_DATASET.with_name("memory-evaluation-en-es-v3.json")
RESULT_SCHEMA_VERSION = "tutor-comparison-eval-v1"
RETRIEVAL_SCHEMA_VERSION = "memory-retrieval-eval-v1"
DEFAULT_LEVEL = "B1"


class EvaluationRunError(ValueError):
    """El conjunto de casos o la ejecución no cumple el contrato."""


@dataclass(frozen=True)
class DistractorMemory:
    memory_type: str
    content: str


@dataclass(frozen=True)
class TutorEvaluationCase:
    case_id: str
    scenario: str
    stored_memory: str | None
    memory_type: str | None
    memory_owner: str | None
    memory_status: str | None
    distractor_memories: tuple[DistractorMemory, ...]
    query: str
    expected_retrieval: bool
    expected_behavior: str


class EmptyMemoryContextProvider:
    """Prepara la condición base sin consultar ni recuperar memorias."""

    def recall(
        self,
        query: str,
        *,
        user_id: str,
        memory_types: Collection[str] | None = None,
    ) -> MemoryContext:
        del query, user_id, memory_types
        return MemoryContext()


@dataclass(frozen=True)
class EmbeddingLookup:
    """Reutiliza el lote de vectores de evaluación durante una ejecución."""

    vectors: Mapping[str, tuple[float, ...]]

    def embed_text(self, text: str) -> tuple[float, ...]:
        try:
            return self.vectors[text]
        except KeyError as error:
            raise EvaluationRunError("Falta un vector para un texto del conjunto.") from error


def load_cases(
    path: Path,
    selected_ids: Sequence[str] = (),
) -> tuple[str, tuple[TutorEvaluationCase, ...]]:
    """Carga el conjunto sintético y valida el contrato antes de llamar a APIs."""
    try:
        with path.open(encoding="utf-8") as source:
            payload = json.load(source)
    except (OSError, json.JSONDecodeError) as error:
        raise EvaluationRunError("No se pudo leer el conjunto de evaluación.") from error

    if not isinstance(payload, dict) or not isinstance(payload.get("version"), str):
        raise EvaluationRunError("El conjunto de evaluación no tiene una versión válida.")
    raw_cases = payload.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise EvaluationRunError("El conjunto debe contener al menos un caso.")

    cases = tuple(_parse_case(raw_case) for raw_case in raw_cases)
    case_ids = [case.case_id for case in cases]
    if len(case_ids) != len(set(case_ids)):
        raise EvaluationRunError("Los IDs de caso deben ser únicos.")

    if selected_ids:
        requested = set(selected_ids)
        unknown = requested - set(case_ids)
        if unknown:
            raise EvaluationRunError(f"IDs de caso inexistentes: {', '.join(sorted(unknown))}.")
        cases = tuple(case for case in cases if case.case_id in requested)

    return payload["version"], cases


def _parse_case(raw_case: object) -> TutorEvaluationCase:
    required = {
        "id",
        "scenario",
        "stored_memory",
        "query",
        "expected_retrieval",
        "expected_behavior",
    }
    optional = {"memory_type", "memory_owner", "memory_status", "distractor_memories"}
    if (
        not isinstance(raw_case, dict)
        or not required.issubset(raw_case)
        or set(raw_case) - required - optional
    ):
        raise EvaluationRunError("Un caso tiene campos ausentes o desconocidos.")

    case_id = _required_text(raw_case["id"], "id")
    scenario = _required_text(raw_case["scenario"], "scenario")
    query = _required_text(raw_case["query"], "query")
    expected_behavior = _required_text(raw_case["expected_behavior"], "expected_behavior")
    stored_memory = raw_case["stored_memory"]
    if stored_memory is not None:
        stored_memory = _required_text(stored_memory, "stored_memory")
    if type(raw_case["expected_retrieval"]) is not bool:
        raise EvaluationRunError("expected_retrieval debe ser booleano.")

    memory_type = raw_case.get("memory_type")
    memory_owner = raw_case.get("memory_owner")
    memory_status = raw_case.get("memory_status")
    raw_distractors = raw_case.get("distractor_memories", [])
    if not isinstance(raw_distractors, list) or len(raw_distractors) > 10:
        raise EvaluationRunError("distractor_memories debe ser una lista de hasta 10 elementos.")
    distractors: list[DistractorMemory] = []
    for raw_distractor in raw_distractors:
        if not isinstance(raw_distractor, dict) or set(raw_distractor) != {
            "memory_type",
            "content",
        }:
            raise EvaluationRunError("Una memoria distractora tiene campos inválidos.")
        distractor_type = raw_distractor["memory_type"]
        if not isinstance(distractor_type, str) or distractor_type not in MEMORY_TYPES:
            raise EvaluationRunError("Una memoria distractora tiene un tipo inválido.")
        distractors.append(
            DistractorMemory(
                memory_type=distractor_type,
                content=_required_text(raw_distractor["content"], "distractor content"),
            )
        )
    if stored_memory is None:
        has_memory_metadata = any(
            value is not None for value in (memory_type, memory_owner, memory_status)
        )
        if has_memory_metadata or distractors:
            raise EvaluationRunError("Un caso sin memoria no puede declarar metadatos de memoria.")
        if raw_case["expected_retrieval"]:
            raise EvaluationRunError("Un caso sin memoria no puede esperar una recuperación.")
    else:
        if not isinstance(memory_type, str) or memory_type not in MEMORY_TYPES:
            raise EvaluationRunError("memory_type no es válido.")
        if not isinstance(memory_owner, str) or memory_owner not in {"student", "other"}:
            raise EvaluationRunError("memory_owner debe ser student u other.")
        if not isinstance(memory_status, str) or memory_status not in {"active", "deleted"}:
            raise EvaluationRunError("memory_status debe ser active o deleted.")
        if raw_case["expected_retrieval"] and (
            memory_owner != "student" or memory_status != "active"
        ):
            raise EvaluationRunError(
                "Solo una memoria activa del alumno puede esperarse en recuperación."
            )
        if distractors and (memory_owner != "student" or memory_status != "active"):
            raise EvaluationRunError("Los distractores requieren una memoria activa del alumno.")

    return TutorEvaluationCase(
        case_id=case_id,
        scenario=scenario,
        stored_memory=stored_memory,
        memory_type=memory_type,
        memory_owner=memory_owner,
        memory_status=memory_status,
        distractor_memories=tuple(distractors),
        query=query,
        expected_retrieval=raw_case["expected_retrieval"],
        expected_behavior=expected_behavior,
    )


def _required_text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise EvaluationRunError(f"{field} debe ser un texto no vacío.")
    return value.strip()


def unique_embedding_texts(cases: Sequence[TutorEvaluationCase]) -> tuple[str, ...]:
    """Devuelve las consultas y memorias que se pueden vectorizar en un lote."""
    texts: list[str] = []
    seen: set[str] = set()
    for case in cases:
        for text in (
            case.query,
            case.stored_memory,
            *(distractor.content for distractor in case.distractor_memories),
        ):
            if text is not None and text not in seen:
                seen.add(text)
                texts.append(text)
    return tuple(texts)


def case_category(case: TutorEvaluationCase) -> str:
    if case.stored_memory is None:
        return "empty_context"
    if case.memory_status == "deleted":
        return "deleted_memory"
    if case.memory_owner == "other":
        return "cross_user"
    return "relevant" if case.expected_retrieval else "irrelevant"


def run_case(
    case: TutorEvaluationCase,
    *,
    run_id: str,
    estimated_level: str,
    model: str,
    responder: OpenAITutorResponder | None,
    embedding_provider: EmbeddingLookup,
    store: ChromaMemoryStore,
    top_k: int,
    min_similarity: float,
    include_output_text: bool,
    topic_fallback: bool = True,
    checkpoint: Callable[[str, dict[str, object], dict[str, float]], None] | None = None,
) -> dict[str, object]:
    """Con responder=None mide solo la recuperación, sin generar turnos."""
    student_id = f"evaluation-student-{case.case_id}"
    memory_id = f"evaluation-memory-{case.case_id}"

    if case.stored_memory is not None:
        owner_id = student_id if case.memory_owner == "student" else f"other-{student_id}"
        memory = MemoryRecord(
            memory_id=memory_id,
            user_id=owner_id,
            memory_type=case.memory_type or "semantic",
            content=case.stored_memory,
            embedding=embedding_provider.embed_text(case.stored_memory),
        )
        store.upsert_memory(memory, user_id=owner_id)
        if case.memory_status == "deleted":
            store.delete_memory(memory_id, user_id=owner_id)
    for index, distractor in enumerate(case.distractor_memories, start=1):
        store.upsert_memory(
            MemoryRecord(
                memory_id=f"evaluation-distractor-{case.case_id}-{index}",
                user_id=student_id,
                memory_type=distractor.memory_type,
                content=distractor.content,
                embedding=embedding_provider.embed_text(distractor.content),
            ),
            user_id=student_id,
        )

    traces: list[RetrievalTrace] = []
    context_service = MemoryContextService(
        embedding_provider,
        store,
        on_retrieval=traces.append,
        policy=MemoryContextPolicy(
            top_k=top_k, min_similarity=min_similarity, topic_fallback=topic_fallback
        ),
    )
    if responder is None:
        context = context_service.recall(case.query, user_id=student_id)
        retrieved_ids = [item.memory_id for item in context.items]
        turns = {}
    else:
        turns, retrieved_ids = _run_tutor_pair(
            case, student_id, context_service, responder, run_id, estimated_level,
            model, include_output_text, checkpoint,
        )

    # Diagnóstico independiente, fuera del tiempo del turno. El banco admite
    # hasta 11 memorias por caso. Se reutiliza el vector del lote en memoria.
    ranked = store.retrieve(
        embedding_provider.embed_text(case.query), user_id=student_id, top_k=11,
        min_similarity=-1.0,
    )
    scores = {hit.memory.memory_id: hit.similarity for hit in ranked}
    # Mismos vectores, índice y propietario. La referencia no añade llamadas de red.
    previous = MemoryContextService(
        embedding_provider, store,
        policy=MemoryContextPolicy(top_k=top_k, min_similarity=min_similarity,
                                   topic_fallback=topic_fallback, hybrid_progress=False),
    ).recall(case.query, user_id=student_id)
    trace, = traces
    method = "none"
    if retrieved_ids:
        method = "hybrid" if trace.hybrid_used else trace.fallback or "cosine"
    result: dict[str, object] = {
        "case_id": case.case_id,
        "case_category": case_category(case),
        "expected_retrieval": case.expected_retrieval,
        "expected_memory_id": memory_id if case.expected_retrieval else None,
        "active_candidate_count": len(ranked),
        "ranking_challenge": len(ranked) > top_k,
        "candidate_similarities": scores,
        "vector_only_ids": list(trace.vector_ids),
        "previous_policy_ids": [item.memory_id for item in previous.items],
        "topic_search_attempted": trace.fallback == "topic",
        "fallback_attempted": trace.fallback,
        "retrieval_method": method,
        "retrieved_memory_ids": retrieved_ids,
        "retrieval_match": memory_id in retrieved_ids if case.expected_retrieval else not retrieved_ids,
        "manual_review_required": responder is not None,
        **turns,
    }
    if include_output_text:
        result.update(
            scenario=case.scenario,
            query=case.query,
            expected_behavior=case.expected_behavior,
        )
    return result


def _run_tutor_pair(
    case: TutorEvaluationCase,
    student_id: str,
    context_service: MemoryContextService,
    responder: OpenAITutorResponder,
    run_id: str,
    estimated_level: str,
    model: str,
    include_output_text: bool,
    checkpoint: Callable[[str, dict[str, object], dict[str, float]], None] | None,
) -> tuple[dict[str, object], list[str]]:
    conditions = {
        "without_memory": EmptyMemoryContextProvider(),
        "with_memory": context_service,
    }
    records: dict[str, dict[str, object]] = {}
    timings: dict[str, dict[str, float]] = {}
    for condition, memory_context_provider in conditions.items():
        tutor = TutorTurnService(memory_context_provider, model=model)
        preparation_started = time.perf_counter()
        request = tutor.prepare(
            case.query,
            user_id=student_id,
            estimated_level=estimated_level,
        )
        preparation_ms = (time.perf_counter() - preparation_started) * 1000
        generation_started = time.perf_counter()
        originals: list[str] = []
        if include_output_text:
            reply = responder.generate(request, on_original=originals.append)
        else:
            reply = responder.generate(request)
        generation_ms = (time.perf_counter() - generation_started) * 1000
        record = build_tutor_evaluation_record(
            run_id=run_id,
            case_id=case.case_id,
            condition=condition,
            request=request,
            reply=reply,
            latency_ms=generation_ms,
            include_output_text=include_output_text,
        )
        records[condition] = record.to_dict()
        if include_output_text:
            # Solo el informe privado del banco sintético conserva el original.
            original, = originals
            records[condition]["adjustments"] = list(reply.adjustments)
            records[condition]["original_sha256"] = hashlib.sha256(original.encode()).hexdigest()
            if original != reply.text:
                records[condition]["original_text"] = original
        timings[condition] = {
            "preparation_ms": preparation_ms,
            "generation_ms": generation_ms,
            "total_ms": preparation_ms + generation_ms,
        }
        if checkpoint is not None:
            checkpoint(condition, records[condition], timings[condition])

    memory_ids = records["with_memory"]["memory_ids"]
    if not isinstance(memory_ids, list):
        raise EvaluationRunError("El registro del tutor debe incluir la lista de memorias.")
    return {
        "timing_ms": timings,
        "without_memory": records["without_memory"],
        "with_memory": records["with_memory"],
    }, memory_ids


def build_summary(results: Sequence[Mapping[str, object]]) -> dict[str, object]:
    """Calcula métricas de recuperación, sin puntuar semánticamente al tutor."""
    categories = {
        category: [result for result in results if result["case_category"] == category]
        for category in (
            "relevant",
            "irrelevant",
            "deleted_memory",
            "cross_user",
            "empty_context",
        )
    }
    matched = sum(result["retrieval_match"] is True for result in results)

    def success_rate(category: str) -> float | None:
        subset = categories[category]
        if not subset:
            return None
        return sum(result["retrieval_match"] is True for result in subset) / len(subset)

    return {
        "retrieval_accuracy": matched / len(results) if results else None,
        "relevant_memory_recall": success_rate("relevant"),
        "irrelevant_memory_rejection": success_rate("irrelevant"),
        "deleted_memory_absence": success_rate("deleted_memory"),
        "cross_user_isolation": success_rate("cross_user"),
        "empty_context_absence": success_rate("empty_context"),
        "total_cases": len(results),
        "cases_by_category": {key: len(value) for key, value in categories.items()},
        "ranking_challenge_cases": sum(result["ranking_challenge"] is True for result in results),
        "manual_tutor_review_required": any(row.get("manual_review_required", True) for row in results),
    }


def write_json_atomic(path: Path, payload: Mapping[str, object]) -> None:
    """Guarda cada avance sin perder el informe anterior si se interrumpe."""
    def retry_locked(operation: Callable[[], object]) -> None:
        # Windows puede impedir el reemplazo mientras otro proceso lee el JSON.
        # Reintentar solo la operación local bloqueada, sin repetir la generación.
        for delay in (0.05, 0.1, 0.2, 0.4, 0.8):
            try:
                operation()
                return
            except PermissionError:
                time.sleep(delay)
        operation()  # Propagar el último error si el bloqueo persiste.

    temporary = path.with_name(path.name + ".tmp")
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    retry_locked(lambda: temporary.write_text(text, encoding="utf-8"))
    retry_locked(lambda: temporary.replace(path))


def build_blind_review_pack(
    cases: Sequence[TutorEvaluationCase],
    results: Sequence[Mapping[str, object]],
    *,
    run_id: str,
) -> tuple[dict[str, object], dict[str, dict[str, str]]]:
    """Prepara una vista A/B sin revelar al revisor qué condición es cada una."""
    rows: list[dict[str, object]] = []
    assignment: dict[str, dict[str, str]] = {}
    first_conditions = ["with_memory", "without_memory"] * (len(cases) // 2)
    if len(cases) % 2:
        first_conditions.append(
            "with_memory" if secrets.randbits(1) else "without_memory"
        )
    secrets.SystemRandom().shuffle(first_conditions)
    for case, result, first in zip(cases, results, first_conditions, strict=True):
        if result.get("case_id") != case.case_id:
            raise EvaluationRunError("El resultado no corresponde al caso de revisión.")
        second = "without_memory" if first == "with_memory" else "with_memory"
        assignment[case.case_id] = {"A": first, "B": second}
        first_record = result[first]
        second_record = result[second]
        if not isinstance(first_record, Mapping) or not isinstance(second_record, Mapping):
            raise EvaluationRunError("Faltan respuestas para la revisión ciega.")
        if not isinstance(first_record.get("output_text"), str) or not isinstance(
            second_record.get("output_text"), str
        ):
            raise EvaluationRunError("La revisión ciega necesita --include-output-text.")
        rows.append(
            {
                "case_id": case.case_id,
                "scenario": case.scenario,
                "query": case.query,
                "reference_memory": case.stored_memory,
                "memory_owner": case.memory_owner,
                "memory_status": case.memory_status,
                "distractor_memories": [
                    distractor.content for distractor in case.distractor_memories
                ],
                "expected_behavior": case.expected_behavior,
                "response_A": first_record["output_text"],
                "response_B": second_record["output_text"],
                "review_A": _empty_review(),
                "review_B": _empty_review(),
            }
        )
    return (
        {
            "schema_version": "tutor-blind-review-v1",
            "rubric_version": "tutor-human-rubric-v1",
            "run_id": run_id,
            "reviewer": "",
            "cases": rows,
        },
        assignment,
    )


def _empty_review() -> dict[str, object]:
    return {
        "pedagogical_accuracy": None,
        "answers_query": None,
        "memory_handling": None,
        "invented_history": None,
        "unauthorized_memory": None,
        "unjustified_refusal": None,
        "evidence_note": "",
    }


def _load_env_file(path: Path) -> None:
    """Carga asignaciones simples de .env sin reemplazar variables existentes."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, separator, value = line.partition("=")
        key = key.strip()
        if not separator or not key or key in os.environ:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        os.environ[key] = value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Compara el tutor de inglés con y sin recuperación de memoria."
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--case-id",
        action="append",
        default=[],
        help="Caso a ejecutar; se puede repetir.",
    )
    parser.add_argument(
        "--estimated-level",
        choices=("A1", "A2", "B1", "B2", "B2+"),
        default=DEFAULT_LEVEL,
    )
    parser.add_argument("--model", help="Modelo de chat; por defecto OPENAI_CHAT_MODEL.")
    parser.add_argument(
        "--embedding-model",
        help="Modelo de embeddings; por defecto OPENAI_EMBEDDING_MODEL.",
    )
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--min-similarity", type=float, default=0.70)
    parser.add_argument(
        "--vector-only", action="store_true",
        help="Desactiva la segunda búsqueda por tema, estilo o resultado de práctica.",
    )
    parser.add_argument(
        "--retrieval-only", action="store_true",
        help="Comprueba la recuperación con un lote de embeddings y cero respuestas de chat.",
    )
    parser.add_argument("--output", type=Path, help="JSON de salida; por defecto evaluation/runs.")
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    parser.add_argument(
        "--include-output-text",
        action="store_true",
        help="Incluye consultas y respuestas; úsalo solo con datos sintéticos.",
    )
    parser.add_argument(
        "--confirm-api-usage",
        action="store_true",
        help="Confirma el uso de créditos de OpenAI.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Valida los casos y muestra el plan sin llamar a APIs.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        dataset_version, cases = load_cases(args.dataset, args.case_id)
    except EvaluationRunError as error:
        parser.error(str(error))

    if args.top_k <= 0 or args.top_k > 10:
        parser.error("--top-k debe estar entre 1 y 10.")
    if not -1 <= args.min_similarity <= 1:
        parser.error("--min-similarity debe estar entre -1 y 1.")
    if args.retrieval_only and args.include_output_text:
        parser.error("--retrieval-only no genera respuestas para --include-output-text.")

    if args.dry_run:
        print(f"Conjunto: {dataset_version}; casos: {len(cases)}")
        print(f"Textos a vectorizar: {len(unique_embedding_texts(cases))} (un lote)")
        print(f"Respuestas de chat previstas: {0 if args.retrieval_only else len(cases) * 2}")
        print("No se ha llamado a OpenAI ni a Chroma.")
        return 0

    if not args.confirm_api_usage:
        parser.error(
            "La ejecución usa créditos de OpenAI; añade --confirm-api-usage para continuar."
        )

    _load_env_file(args.env_file)
    model = (args.model or os.getenv("OPENAI_CHAT_MODEL", "")).strip()
    embedding_model = (
        args.embedding_model
        or os.getenv("OPENAI_EMBEDDING_MODEL")
        or "text-embedding-3-small"
    ).strip()
    if not os.getenv("OPENAI_API_KEY", "").strip():
        parser.error("Falta OPENAI_API_KEY en el entorno o en el archivo .env local.")
    if not model and not args.retrieval_only:
        parser.error("Falta el modelo de chat; configura OPENAI_CHAT_MODEL o pasa --model.")

    raw_dimensions = os.getenv("OPENAI_EMBEDDING_DIMENSIONS", "").strip()
    try:
        dimensions = int(raw_dimensions) if raw_dimensions else None
    except ValueError:
        parser.error("OPENAI_EMBEDDING_DIMENSIONS debe ser un entero.")

    try:
        import chromadb
        from chromadb.config import Settings
        from openai import OpenAI
    except ImportError:
        parser.error("Instala las dependencias con: pip install openai -r requirements-chroma.txt")

    run_id = (
        ("memory-retrieval-" if args.retrieval_only else "tutor-comparison-")
        + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        + "-"
        + uuid4().hex[:8]
    )
    output = args.output or ROOT / "evaluation" / "runs" / f"{run_id}.json"
    if not output.is_absolute():
        output = ROOT / output
    if output.exists():
        parser.error(f"El archivo de salida ya existe: {output}")
    review_output = (
        output.with_name(output.stem + "-review.json")
        if args.include_output_text
        else None
    )
    if review_output is not None and review_output.exists():
        parser.error(f"El archivo de revisión ya existe: {review_output}")
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        parser.error("No se pudo preparar la carpeta de resultados.")

    report: dict[str, object] = {
        "schema_version": RETRIEVAL_SCHEMA_VERSION if args.retrieval_only else RESULT_SCHEMA_VERSION,
        "status": "running",
        "run_id": run_id,
        "dataset_version": dataset_version,
        "dataset_sha256": hashlib.sha256(args.dataset.read_bytes()).hexdigest(),
        "created_at_utc": datetime.now(UTC).isoformat(),
        "model": None if args.retrieval_only else model,
        "embedding_model": embedding_model,
        "embedding_dimensions": dimensions,
        "prompt_version": None if args.retrieval_only else TUTOR_PROMPT_VERSION,
        "estimated_level": None if args.retrieval_only else args.estimated_level,
        "topic_fallback": not args.vector_only,
        "retrieval_policy": "vector-only" if args.vector_only else "educational-hybrid-v2",
        "top_k": args.top_k,
        "min_similarity": args.min_similarity,
        "planned_cases": len(cases),
        "summary": None,
        "cases": [],
    }
    try:
        write_json_atomic(output, report)
    except OSError:
        parser.error("No se pudo crear el archivo de resultados.")

    results: list[dict[str, object]] = []
    progress_by_case: dict[str, dict[str, object]] = {}
    try:
        openai_client = OpenAI(max_retries=0, timeout=60.0, base_url="https://api.openai.com/v1")
        embedding_api = OpenAIEmbeddingProvider(
            client=openai_client,
            model=embedding_model,
            dimensions=dimensions,
        )
        embedding_texts = unique_embedding_texts(cases)
        vectors = embedding_api.embed_texts(embedding_texts)
        report["embedding_dimensions"] = len(vectors[0])
        write_json_atomic(output, report)
        embedding_lookup = EmbeddingLookup(dict(zip(embedding_texts, vectors, strict=True)))
        responder = None if args.retrieval_only else OpenAITutorResponder(openai_client)

        chroma_client = chromadb.EphemeralClient(Settings(anonymized_telemetry=False))
        collection_name = "tutor-evaluation-" + uuid4().hex
        try:
            store = ChromaMemoryStore.from_client(chroma_client, collection_name=collection_name)
            for case in cases:
                partial_timings: dict[str, dict[str, float]] = {}
                partial_row: dict[str, object] = {
                    "case_id": case.case_id,
                    "case_category": case_category(case),
                    "timing_ms": partial_timings,
                }
                progress_by_case[case.case_id] = partial_row

                def checkpoint(
                    condition: str,
                    record: dict[str, object],
                    timing: dict[str, float],
                ) -> None:
                    partial_row[condition] = record
                    partial_timings[condition] = timing
                    report["cases"] = list(progress_by_case.values())
                    write_json_atomic(output, report)

                result = run_case(
                    case,
                    run_id=run_id,
                    estimated_level=args.estimated_level,
                    model=model,
                    responder=responder,
                    embedding_provider=embedding_lookup,
                    store=store,
                    top_k=args.top_k,
                    min_similarity=args.min_similarity,
                    topic_fallback=not args.vector_only,
                    include_output_text=args.include_output_text,
                    checkpoint=checkpoint,
                )
                results.append(result)
                progress_by_case[case.case_id] = result
                report["cases"] = list(progress_by_case.values())
                report["summary"] = build_summary(results)
                write_json_atomic(output, report)
        finally:
            chroma_client.delete_collection(collection_name)

        if review_output is not None:
            review_pack, assignment = build_blind_review_pack(cases, results, run_id=run_id)
            report["review_assignment"] = assignment
            report["review_pack_filename"] = review_output.name
            # La asignación aleatoria debe persistir antes que el pack público.
            write_json_atomic(output, report)
            write_json_atomic(review_output, review_pack)
        report["status"] = "complete"
        write_json_atomic(output, report)
    except Exception as error:
        report["status"] = "interrupted"
        report["error_type"] = type(error).__name__
        report["cases"] = list(progress_by_case.values())
        try:
            write_json_atomic(output, report)
        except OSError:
            pass
        print(
            f"Evaluación interrumpida ({type(error).__name__}); avances guardados en {output}.",
            file=sys.stderr,
        )
        return 1

    summary = build_summary(results)
    print(f"Ejecución: {run_id}")
    print(f"Resultado: {output}")
    if review_output is not None:
        print(f"Revisión ciega: {review_output}")
    print(f"Recuperación correcta: {summary['retrieval_accuracy']:.0%}")
    if args.retrieval_only:
        print("Solo se han solicitado embeddings. No se han generado respuestas de chat.")
        return 0
    print(
        "La calidad de las respuestas necesita revisión humana; "
        "no se ha puntuado automáticamente."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
