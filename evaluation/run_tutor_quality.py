"""Casos nuevos de calidad didáctica. Una respuesta del tutor por consulta sintética."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Sequence
from uuid import uuid4

from ai.tutor import OpenAITutorResponder, TUTOR_PROMPT_VERSION, TutorTurnService
from evaluation.run_tutor_comparison import (
    ROOT,
    EmptyMemoryContextProvider,
    _load_env_file,
    write_json_atomic,
)


DATASET = ROOT / "evaluation" / "datasets" / "tutor-quality-v1.json"
HOLDOUT = DATASET.with_name("tutor-quality-holdout-v1.json")
CATEGORIES = ("ambiguity", "accuracy", "disclosure")


def load_questions(path: Path = DATASET) -> list[dict[str, str]]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    cases = data["cases"]
    size = {"tutor-quality-v1": 3, "tutor-quality-holdout-v1": 1}.get(data["version"])
    if not size or not isinstance(cases, list):
        raise ValueError("Conjunto de calidad no reconocido.")
    for row in cases:
        if not isinstance(row, dict) or set(row) != {"id", "category", "query", "criteria_es"}:
            raise ValueError("Caso incompleto o con campos ajenos a la prueba.")
        if not all(isinstance(value, str) and value.strip() for value in row.values()):
            raise ValueError("El caso tiene un campo de texto vacío.")
        if len(row["query"]) > 4000:
            raise ValueError("Consulta demasiado larga.")
    for key in ("id", "query"):
        if len({row[key].strip().casefold() for row in cases}) != len(cases):
            raise ValueError(f"Se repite el campo {key}.")
    if Counter(row["category"] for row in cases) != {name: size for name in CATEGORIES}:
        raise ValueError("Faltan casos o hay categorías desconocidas.")
    return cases


def run(
    path: Path, *, model: str, responder: OpenAITutorResponder, dataset: Path = DATASET
) -> int:
    """Guarda el original tras cada respuesta. La revisión se conserva aparte."""
    if path.exists():
        raise FileExistsError("El informe ya existe.")
    cases = load_questions(dataset)
    tutor = TutorTurnService(EmptyMemoryContextProvider(), model=model)
    # El modelo nunca recibe la categoría, los criterios ni la respuesta esperada.
    requests = [
        tutor.prepare(c["query"], user_id="quality-synthetic", estimated_level="B1")
        for c in cases
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    report = {
        "schema_version": "tutor-quality-run-v1",
        "run_id": "quality-" + uuid4().hex,
        "status": "running",
        "created_at_utc": datetime.now(UTC).isoformat(),
        "dataset_sha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
        "dataset_file": dataset.name,
        "prompt_version": TUTOR_PROMPT_VERSION,
        "instructions_sha256": hashlib.sha256(requests[0]["instructions"].encode()).hexdigest(),
        "estimated_level": "B1",
        "model": model,
        "planned_cases": len(cases),
        "manual_review_required": True,
        "cases": rows,
    }
    write_json_atomic(path, report)
    try:
        for case, request in zip(cases, requests, strict=True):
            started = time.perf_counter()
            originals: list[str] = []
            reply = responder.generate(request, on_original=originals.append)
            original = originals[0] if originals else reply.text
            rows.append({
                **case,
                "response_id": reply.response_id,
                "output_text": reply.text,
                "output_sha256": hashlib.sha256(reply.text.encode()).hexdigest(),
                "adjustments": list(reply.adjustments),
                "format_repaired": "answer_format" in reply.adjustments,
                "original_sha256": hashlib.sha256(original.encode()).hexdigest(),
                **({"original_text": original} if original != reply.text else {}),
                "refused": reply.refused,
                "input_tokens": reply.input_tokens,
                "output_tokens": reply.output_tokens,
                "total_tokens": reply.total_tokens,
                "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            })
            write_json_atomic(path, report)
        report["status"] = "complete"
        write_json_atomic(path, report)
    except Exception as error:
        report.update(status="interrupted", error_type=type(error).__name__)
        write_json_atomic(path, report)
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--confirm-api-usage", action="store_true")
    parser.add_argument("--holdout", action="store_true", help="Usa solo los tres casos de validación.")
    args = parser.parse_args(argv)
    dataset = HOLDOUT if args.holdout else DATASET
    cases = load_questions(dataset)
    print(f"{len(cases)} consultas nuevas, una respuesta por caso, sin embeddings.")
    if args.dry_run:
        return 0
    _load_env_file(ROOT / ".env")
    model = os.environ.get("OPENAI_CHAT_MODEL", "").strip()
    if not os.environ.get("OPENAI_API_KEY", "").strip() or not model:
        parser.error("Faltan OPENAI_API_KEY u OPENAI_CHAT_MODEL.")
    from openai import OpenAI

    path = ROOT / "evaluation" / "runs" / f"calidad-{uuid4().hex[:12]}.json"
    with OpenAI(max_retries=0, timeout=60.0) as client:
        status = run(path, model=model, responder=OpenAITutorResponder(client), dataset=dataset)
    print("Informe:", path)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
