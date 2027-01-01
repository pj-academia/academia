"""Evalúa solo la extracción de memoria sintética. No escribe en el índice de alumnos."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import time
import unicodedata
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from ai.credentials import contains_credential
from ai.memory.extraction import (
    MEMORY_EXTRACTION_PROMPT_VERSION,
    MemoryExtractionError,
    MemoryExtractionService,
    parse_memory_extraction,
)
from ai.memory.extraction_evaluation import (
    TERM_POLICY,
    MemoryExtractionCase,
    content_review_flags,
    language_review_flags,
    load_memory_extraction_cases,
    matches_bilingual_fields,
    matches_expected_fields,
)
from ai.memory.openai_extractor import (
    MEMORY_EXTRACTION_INSTRUCTIONS_V2,
    MEMORY_EXTRACTION_INSTRUCTIONS_V3,
    MEMORY_EXTRACTION_INSTRUCTIONS_V4,
    MEMORY_EXTRACTION_INSTRUCTIONS_V5,
    MEMORY_EXTRACTION_INSTRUCTIONS_V6,
    MEMORY_EXTRACTION_INSTRUCTIONS_V7,
    MEMORY_EXTRACTION_INSTRUCTIONS_V8,
    OpenAIMemoryExtractionGenerator,
)
from evaluation.run_tutor_comparison import ROOT, _load_env_file, write_json_atomic


BASE_VERSION = "memory-extraction-evaluation-v1"
DATASET = ROOT / "ai" / "memory" / "extraction-evaluation-cases-v1.json"
LOCAL_CASES = {"ME-04", "ME-07"}
BILINGUAL_VERSION = "memory-extraction-en-es-v1"
BILINGUAL_DATASET = ROOT / "evaluation" / "datasets" / f"{BILINGUAL_VERSION}.json"
BILINGUAL_RUBRIC = BILINGUAL_DATASET.with_suffix(".md")
HOLDOUT_VERSION = "memory-extraction-en-es-v2"
HOLDOUT_DATASET = BILINGUAL_DATASET.with_name(f"{HOLDOUT_VERSION}.json")
HOLDOUT_RUBRIC = HOLDOUT_DATASET.with_suffix(".md")
LANGUAGE_VERSION = "memory-extraction-en-es-v3"
LANGUAGE_DATASET = BILINGUAL_DATASET.with_name(f"{LANGUAGE_VERSION}.json")
LANGUAGE_RUBRIC = LANGUAGE_DATASET.with_suffix(".md")
V5_VERSION = "memory-extraction-en-es-v4"
V5_DATASET = BILINGUAL_DATASET.with_name(f"{V5_VERSION}.json")
V5_RUBRIC = V5_DATASET.with_suffix(".md")
V6_VERSION = "memory-extraction-en-es-v5"
V6_DATASET = BILINGUAL_DATASET.with_name(f"{V6_VERSION}.json")
V6_RUBRIC = V6_DATASET.with_suffix(".md")
V6_HOLDOUT_VERSION = "memory-extraction-en-es-v6"
V6_HOLDOUT_DATASET = BILINGUAL_DATASET.with_name(f"{V6_HOLDOUT_VERSION}.json")
V6_HOLDOUT_RUBRIC = V6_HOLDOUT_DATASET.with_suffix(".md")
V7_VERSION = "memory-extraction-en-es-v7"
V7_DATASET = BILINGUAL_DATASET.with_name(f"{V7_VERSION}.json")
V7_RUBRIC = V7_DATASET.with_suffix(".md")
V7_HOLDOUT_VERSION = "memory-extraction-en-es-v8"
V7_HOLDOUT_DATASET = BILINGUAL_DATASET.with_name(f"{V7_HOLDOUT_VERSION}.json")
V7_HOLDOUT_RUBRIC = V7_HOLDOUT_DATASET.with_suffix(".md")
V8_VERSION = "memory-extraction-en-es-v9"
V8_DATASET = BILINGUAL_DATASET.with_name(f"{V8_VERSION}.json")
V8_RUBRIC = V8_DATASET.with_suffix(".md")
V8_HOLDOUT_VERSION = "memory-extraction-en-es-v10"
V8_EXCLUSIVITY_VERSION = "memory-extraction-en-es-v11"
V8_COMPLETION_VERSION = "memory-extraction-en-es-v12"
V8_SCOPE_VERSION = "memory-extraction-en-es-v13"
V8_AUDIT_VERSION = "memory-extraction-en-es-v14"
V8_HOLDOUT_DATASET = BILINGUAL_DATASET.with_name(f"{V8_HOLDOUT_VERSION}.json")
V8_EXCLUSIVITY_DATASET = BILINGUAL_DATASET.with_name(f"{V8_EXCLUSIVITY_VERSION}.json")
V8_COMPLETION_DATASET = BILINGUAL_DATASET.with_name(f"{V8_COMPLETION_VERSION}.json")
V8_SCOPE_DATASET = BILINGUAL_DATASET.with_name(f"{V8_SCOPE_VERSION}.json")
V8_AUDIT_DATASET = BILINGUAL_DATASET.with_name(f"{V8_AUDIT_VERSION}.json")
V8_HOLDOUT_RUBRIC = V8_HOLDOUT_DATASET.with_suffix(".md")
V8_EXCLUSIVITY_RUBRIC = V8_EXCLUSIVITY_DATASET.with_suffix(".md")
V8_COMPLETION_RUBRIC = V8_COMPLETION_DATASET.with_suffix(".md")
V8_SCOPE_RUBRIC = V8_SCOPE_DATASET.with_suffix(".md")
V8_AUDIT_RUBRIC = V8_AUDIT_DATASET.with_suffix(".md")
INSTRUCTIONS_BY_VERSION = {
    "memory-extraction-v8": MEMORY_EXTRACTION_INSTRUCTIONS_V8,
    "memory-extraction-v2": MEMORY_EXTRACTION_INSTRUCTIONS_V2,
    "memory-extraction-v3": MEMORY_EXTRACTION_INSTRUCTIONS_V3,
    "memory-extraction-v4": MEMORY_EXTRACTION_INSTRUCTIONS_V4,
    "memory-extraction-v5": MEMORY_EXTRACTION_INSTRUCTIONS_V5,
    "memory-extraction-v6": MEMORY_EXTRACTION_INSTRUCTIONS_V6,
    "memory-extraction-v7": MEMORY_EXTRACTION_INSTRUCTIONS_V7,
}


def _select_version(
    *, bilingual: bool, holdout: bool, language_check: bool, v5_check: bool, v6_check: bool,
    v6_holdout: bool = False, v7_check: bool = False, v7_holdout: bool = False, v8_check: bool = False,
    v8_holdout: bool = False, v8_exclusivity: bool = False, v8_completion: bool = False, v8_scope: bool = False, v8_audit: bool = False,
) -> str:
    selected = [version for version, enabled in (
        (BILINGUAL_VERSION, bilingual), (HOLDOUT_VERSION, holdout),
        (LANGUAGE_VERSION, language_check), (V5_VERSION, v5_check),
        (V6_VERSION, v6_check), (V6_HOLDOUT_VERSION, v6_holdout),
        (V7_VERSION, v7_check), (V7_HOLDOUT_VERSION, v7_holdout), (V8_VERSION, v8_check),
        (V8_HOLDOUT_VERSION, v8_holdout),
        (V8_EXCLUSIVITY_VERSION, v8_exclusivity),
        (V8_COMPLETION_VERSION, v8_completion),
        (V8_SCOPE_VERSION, v8_scope),
        (V8_AUDIT_VERSION, v8_audit),
    ) if enabled]
    if len(selected) > 1:
        raise ValueError("Elige una sola serie de extracción.")
    return selected[0] if selected else BASE_VERSION


def _banks() -> dict[str, tuple[Path, Path | None]]:
    # El orden fija los bancos anteriores contra los que se comprueba cada muestra nueva.
    return {
        BASE_VERSION: (DATASET, None),
        BILINGUAL_VERSION: (BILINGUAL_DATASET, BILINGUAL_RUBRIC),
        HOLDOUT_VERSION: (HOLDOUT_DATASET, HOLDOUT_RUBRIC),
        LANGUAGE_VERSION: (LANGUAGE_DATASET, LANGUAGE_RUBRIC),
        V5_VERSION: (V5_DATASET, V5_RUBRIC),
        V6_VERSION: (V6_DATASET, V6_RUBRIC),
        V6_HOLDOUT_VERSION: (V6_HOLDOUT_DATASET, V6_HOLDOUT_RUBRIC),
        V7_VERSION: (V7_DATASET, V7_RUBRIC),
        V7_HOLDOUT_VERSION: (V7_HOLDOUT_DATASET, V7_HOLDOUT_RUBRIC),
        V8_VERSION: (V8_DATASET, V8_RUBRIC),
        V8_HOLDOUT_VERSION: (V8_HOLDOUT_DATASET, V8_HOLDOUT_RUBRIC),
        V8_EXCLUSIVITY_VERSION: (V8_EXCLUSIVITY_DATASET, V8_EXCLUSIVITY_RUBRIC),
        V8_COMPLETION_VERSION: (V8_COMPLETION_DATASET, V8_COMPLETION_RUBRIC),
        V8_SCOPE_VERSION: (V8_SCOPE_DATASET, V8_SCOPE_RUBRIC),
        V8_AUDIT_VERSION: (V8_AUDIT_DATASET, V8_AUDIT_RUBRIC),
    }


def dataset_paths(
    *, bilingual: bool = False, holdout: bool = False, language_check: bool = False,
    v5_check: bool = False, v6_check: bool = False, v6_holdout: bool = False,
    v7_check: bool = False, v7_holdout: bool = False, v8_check: bool = False,
    v8_holdout: bool = False, v8_exclusivity: bool = False, v8_completion: bool = False, v8_scope: bool = False, v8_audit: bool = False,
) -> tuple[Path, Path | None]:
    version = _select_version(
        bilingual=bilingual, holdout=holdout, language_check=language_check,
        v5_check=v5_check, v6_check=v6_check, v6_holdout=v6_holdout, v7_check=v7_check, v7_holdout=v7_holdout,
        v8_check=v8_check, v8_holdout=v8_holdout, v8_exclusivity=v8_exclusivity, v8_completion=v8_completion, v8_scope=v8_scope, v8_audit=v8_audit,
    )
    return _banks()[version]


def _query_key(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text.casefold()).split()).rstrip(" .!?")


def load_plan(requested: str) -> tuple[Path, Path | None, tuple[MemoryExtractionCase, ...]]:
    """Valida la misma selección tanto en la ejecución como en la revisión sin red."""
    banks = _banks()
    if not isinstance(requested, str) or requested not in banks:
        raise ValueError("Versión del banco de extracción desconocida.")
    dataset, rubric_path = banks[requested]
    version, cases = load_memory_extraction_cases(dataset)
    if version != requested:
        raise ValueError("La versión del banco no coincide con la serie elegida.")
    ids = {case.case_id for case in cases}
    local = {
        c.case_id for c in cases
        if c.source_blocked or contains_credential(c.interaction)
        or any(contains_credential(value) for item in c.existing_memories
               for value in (item.content, item.memory_id))
    }
    if rubric_path is not None:
        versions = list(banks)
        previous = versions[:versions.index(version)]
        start = 1 + (len(previous) - 1) * 5
        expected = {f"{lang}-{i:02}" for lang in ("EN", "ES") for i in range(start, start + 5)}
        rubric = rubric_path.read_text(encoding="utf-8")
        criteria = re.findall(r"^\| ((?:EN|ES)-\d{2}) \| +[^\s|][^|\n]* \|$", rubric, re.M)
        used = {
            _query_key(case.interaction)
            for prior in previous for case in load_memory_extraction_cases(banks[prior][0])[1]
        }
        queries = {_query_key(c.interaction) for c in cases}
        if (
            ids != expected or local
            or len(queries) != len(cases) or used.intersection(queries)
            or len(criteria) != len(expected) or set(criteria) != expected
        ):
            raise ValueError("Revisa los diez ejemplos bilingües y sus criterios.")
        # Desde la cuarta serie se comprueba la acción prevista por posición.
        if version in versions[versions.index(V5_VERSION):]:
            if version == V8_SCOPE_VERSION:
                actions = ("create", "update", "update", "create", "update")
                if any(c.expected.memory_type != "preference" for c in cases):
                    raise ValueError("La serie de exclusividad requiere diez preferencias.")
            else:
                actions = ("create", "update", "update", "create", "discard")
            if any(c.expected.action != actions[int(c.case_id[3:]) - start] for c in cases):
                raise ValueError("Revisa las acciones de la serie bilingüe.")
    elif ids != {f"ME-{i:02}" for i in range(1, 9)} or local != LOCAL_CASES:
        raise ValueError("El plan de extracción cambió. Comprueba los casos y los descartes.")
    return dataset, rubric_path, cases


def plan(
    *, bilingual: bool = False, holdout: bool = False, language_check: bool = False,
    v5_check: bool = False, v6_check: bool = False, v6_holdout: bool = False,
    v7_check: bool = False, v7_holdout: bool = False, v8_check: bool = False,
    v8_holdout: bool = False, v8_exclusivity: bool = False, v8_completion: bool = False, v8_scope: bool = False, v8_audit: bool = False,
):
    version = _select_version(
        bilingual=bilingual, holdout=holdout, language_check=language_check,
        v5_check=v5_check, v6_check=v6_check, v6_holdout=v6_holdout, v7_check=v7_check, v7_holdout=v7_holdout,
        v8_check=v8_check, v8_holdout=v8_holdout, v8_exclusivity=v8_exclusivity, v8_completion=v8_completion, v8_scope=v8_scope, v8_audit=v8_audit,
    )
    _, _, cases = load_plan(version)
    return version, cases


def get_model() -> str:
    _load_env_file(ROOT / ".env")
    name = os.environ.get("OPENAI_MEMORY_MODEL", "").strip()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,120}", name) or contains_credential(name):
        raise ValueError("Configura OPENAI_MEMORY_MODEL para la prueba.")
    return name


class Capture:
    """Registra solo una respuesta estructurada por caso. Nunca conserva cabeceras."""

    def __init__(self, client: Any, local: bool):
        self.responses = self
        self.client = client
        self.local = local
        self.response = None

    def create(self, **kwargs):
        if self.local or self.response is not None or kwargs.get("store") is not False:
            raise RuntimeError("Petición fuera del plan de extracción.")
        self.response = self.client.responses.create(**kwargs)
        return self.response


def run(
    path: Path, *, model: str, client: Any, bilingual: bool = False, holdout: bool = False,
    language_check: bool = False, v5_check: bool = False, v6_check: bool = False,
    v6_holdout: bool = False, v7_check: bool = False, v7_holdout: bool = False, v8_check: bool = False,
    v8_holdout: bool = False, v8_exclusivity: bool = False, v8_completion: bool = False, v8_scope: bool = False, v8_audit: bool = False,
) -> int:
    version = _select_version(
        bilingual=bilingual, holdout=holdout, language_check=language_check,
        v5_check=v5_check, v6_check=v6_check, v6_holdout=v6_holdout, v7_check=v7_check, v7_holdout=v7_holdout,
        v8_check=v8_check, v8_holdout=v8_holdout, v8_exclusivity=v8_exclusivity, v8_completion=v8_completion, v8_scope=v8_scope, v8_audit=v8_audit,
    )
    dataset, rubric, cases = load_plan(version)
    instructions = INSTRUCTIONS_BY_VERSION[MEMORY_EXTRACTION_PROMPT_VERSION]
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError("Ya existe el informe de extracción.")
    rows = []
    report = {
        "schema_version": "memory-extraction-run-v1",
        "run_id": uuid4().hex,
        "created_at_utc": datetime.now(UTC).isoformat(),
        "model": model,
        "dataset_version": version,
        "term_policy": TERM_POLICY,
        "dataset_sha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
        "prompt_version": MEMORY_EXTRACTION_PROMPT_VERSION,
        "instructions_sha256": hashlib.sha256(instructions.encode()).hexdigest(),
        "planned_cases": len(cases),
        "status": "running",
        "cases": rows,
    }
    if rubric is not None:
        report["rubric_sha256"] = hashlib.sha256(rubric.read_bytes()).hexdigest()
    write_json_atomic(path, report)
    try:
        for case in cases:
            local = case.case_id in LOCAL_CASES
            capture = Capture(client, local)
            service = MemoryExtractionService(OpenAIMemoryExtractionGenerator(capture, model))
            row = {
                "case_id": case.case_id,
                "source": "local" if local else "openai",
                "expected": asdict(case.expected),
                "action_match": False,
                "field_term_match": False,
                "bilingual_field_match": False,
                "review_flags": [],
            }
            if rubric is not None:
                row["language"] = case.case_id.split("-")[0]
            start = time.perf_counter()
            try:
                decision = service.propose(
                    case.interaction, existing_memories=case.existing_memories,
                    source_blocked=case.source_blocked,
                )
            except MemoryExtractionError:
                # Si el modelo propone contenido no admisible nunca se copia al informe.
                row["rejected"] = True
            else:
                row["decision"] = asdict(decision)
                row["action_match"] = decision.action == case.expected.action
                row["field_term_match"] = matches_expected_fields(decision, case.expected)
                row["bilingual_field_match"] = matches_bilingual_fields(decision, case.expected)
                row["review_flags"] = list(content_review_flags(decision, case.interaction))
                row["language_flags"] = list(language_review_flags(decision, case.interaction))
                row["needs_content_review"] = decision.action in {"create", "update"}
            row["latency_ms"] = round((time.perf_counter() - start) * 1000, 2)
            response = capture.response
            if (response is None) != local:
                raise RuntimeError("El origen observado no coincide con el plan.")
            if response is not None:
                row["response_id"] = response.id
                row["input_tokens"] = response.usage.input_tokens
                row["output_tokens"] = response.usage.output_tokens
                row["total_tokens"] = response.usage.total_tokens
                text = response.output_text.strip()
                row["output_sha256"] = hashlib.sha256(text.encode()).hexdigest()
                if not row.get("rejected"):
                    proposed = parse_memory_extraction(text)
                    row["proposed_action"] = proposed.action
                    row["adjusted_by_service"] = proposed != decision
                    if proposed != decision:
                        row["original_proposal"] = asdict(proposed)
            rows.append(row)
            write_json_atomic(path, report)
    except Exception as error:
        report.update(status="interrupted", error_type=type(error).__name__)
        write_json_atomic(path, report)
        return 1
    report["summary"] = {
        "action_matches": sum(r["action_match"] for r in rows),
        "field_term_matches": sum(r["field_term_match"] for r in rows),
        "bilingual_field_matches": sum(r["bilingual_field_match"] for r in rows),
        "flagged_cases": [r["case_id"] for r in rows if r["review_flags"]],
        "language_cases": [r["case_id"] for r in rows if r.get("language_flags")],
        "model_responses": sum(r["source"] == "openai" for r in rows),
        "total_tokens": sum(r.get("total_tokens", 0) for r in rows),
        "pending_content_review": [r["case_id"] for r in rows if r.get("needs_content_review")],
    }
    report["status"] = "complete"
    write_json_atomic(path, report)
    return 0


def run_live(
    path: Path, key: str, *, bilingual: bool = False, holdout: bool = False,
    language_check: bool = False, v5_check: bool = False, v6_check: bool = False,
    v6_holdout: bool = False, v7_check: bool = False, v7_holdout: bool = False, v8_check: bool = False,
    v8_holdout: bool = False, v8_exclusivity: bool = False, v8_completion: bool = False, v8_scope: bool = False, v8_audit: bool = False,
) -> int:
    from openai import OpenAI

    model = get_model()
    with OpenAI(api_key=key, base_url="https://api.openai.com/v1", max_retries=0, timeout=60) as client:
        return run(
            path, model=model, client=client, bilingual=bilingual, holdout=holdout,
            language_check=language_check, v5_check=v5_check, v6_check=v6_check,
            v6_holdout=v6_holdout, v7_check=v7_check, v7_holdout=v7_holdout,
            v8_check=v8_check, v8_holdout=v8_holdout, v8_exclusivity=v8_exclusivity, v8_completion=v8_completion, v8_scope=v8_scope, v8_audit=v8_audit,
        )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--confirm-api-usage", action="store_true")
    series = parser.add_mutually_exclusive_group()
    series.add_argument("--bilingual", action="store_true", help="Primera serie en inglés y español.")
    series.add_argument("--holdout", action="store_true", help="Diez casos bilingües independientes.")
    series.add_argument("--language-check", action="store_true", help="Tercera serie en inglés y español.")
    series.add_argument("--v5-check", action="store_true", help="Cuarta serie bilingüe con el extractor actual.")
    series.add_argument("--v6-check", action="store_true", help="Quinta serie bilingüe con el extractor actual.")
    series.add_argument("--v6-holdout", action="store_true", help="Sexta serie bilingüe independiente.")
    series.add_argument("--v7-check", action="store_true", help="Séptima serie bilingüe con el extractor actual.")
    series.add_argument("--v7-holdout", action="store_true", help="Octava serie bilingüe independiente.")
    series.add_argument("--v8-check", action="store_true", help="Novena serie bilingüe independiente.")
    series.add_argument("--v8-holdout", action="store_true", help="Décima serie bilingüe independiente.")
    series.add_argument("--v8-exclusivity", action="store_true", help="Undécima serie bilingüe independiente.")
    series.add_argument("--v8-completion", action="store_true", help="Duodécima serie bilingüe independiente.")
    series.add_argument("--v8-scope", action="store_true", help="Serie 13 de exclusividad bilingüe independiente.")
    series.add_argument("--v8-audit", action="store_true", help="Serie 14 de auditoría bilingüe.")
    args = parser.parse_args(argv)
    selection = dict(
        bilingual=args.bilingual, holdout=args.holdout, language_check=args.language_check,
        v5_check=args.v5_check, v6_check=args.v6_check, v6_holdout=args.v6_holdout,
        v7_check=args.v7_check, v7_holdout=args.v7_holdout, v8_check=args.v8_check,
        v8_holdout=args.v8_holdout,
        v8_exclusivity=args.v8_exclusivity,
        v8_completion=args.v8_completion,
        v8_scope=args.v8_scope, v8_audit=args.v8_audit,
    )
    version, cases = plan(**selection)
    print(f"Extractor {MEMORY_EXTRACTION_PROMPT_VERSION} · Banco {version}")
    if version != BASE_VERSION:
        print("10 casos de extracción, 5 en inglés y 5 en español. Hasta 10 llamadas a OpenAI.")
    else:
        print(f"{len(cases)} casos de extracción, 2 descartes locales y hasta 6 llamadas a OpenAI.")
    if args.dry_run:
        return 0
    get_model()
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        parser.error("Falta OPENAI_API_KEY.")
    prefix = {
        BASE_VERSION: "extraccion", BILINGUAL_VERSION: "bilingue",
        HOLDOUT_VERSION: "holdout", LANGUAGE_VERSION: "idiomas",
        V5_VERSION: "serie4", V6_VERSION: "v6", V6_HOLDOUT_VERSION: "v6-serie6",
        V7_VERSION: "v7", V7_HOLDOUT_VERSION: "v7-serie8", V8_VERSION: "v8-serie9",
        V8_HOLDOUT_VERSION: "v8-serie10",
        V8_EXCLUSIVITY_VERSION: "v8-serie11",
        V8_COMPLETION_VERSION: "v8-serie12",
        V8_SCOPE_VERSION: "v8-serie13",
        V8_AUDIT_VERSION: "v8-serie14",
    }[version]
    path = ROOT / "evaluation" / "runs" / f"{prefix}-{uuid4().hex[:12]}.json"
    code = run_live(path, key, **selection)
    print("Informe", path)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
