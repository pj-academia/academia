"""Revisa una ejecución de extracción ya terminada, sin clave ni llamadas al modelo."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from ai.memory.extraction import (
    MEMORY_EXTRACTION_PROMPT_VERSION,
    MemoryExtractionService,
    parse_memory_extraction,
)
from ai.memory.extraction_evaluation import (
    TERM_POLICY,
    content_review_flags,
    language_review_flags,
    matches_bilingual_fields,
    matches_expected_fields,
)
from evaluation.run_memory_extraction import INSTRUCTIONS_BY_VERSION, LOCAL_CASES, load_plan
from evaluation.run_tutor_comparison import write_json_atomic


def _payload(saved: dict, source_prompt: str) -> dict:
    if not isinstance(saved, dict) or saved.get("prompt_version") != source_prompt:
        raise ValueError("Propuesta ausente o de otra versión.")
    # La versión se comprueba por separado para comparar solo los campos de la decisión.
    return {k: v for k, v in saved.items() if k != "prompt_version"}


class _SavedGenerator:
    """Devuelve exclusivamente la propuesta validada y guardada para este caso."""

    def __init__(self, proposal):
        self.proposal = proposal
        self.used = False

    def generate(self, interaction, *, existing_memories, prompt_version):
        if self.proposal is None or self.used:
            raise ValueError("El caso local no debe solicitar una propuesta.")
        self.used = True
        return self.proposal


def review(path: Path) -> dict:
    raw = path.read_bytes()
    source = json.loads(raw)
    if not isinstance(source, dict):
        raise ValueError("Se esperaba un informe de extracción.")
    source_prompt = source.get("prompt_version")
    if not isinstance(source_prompt, str) or source_prompt not in INSTRUCTIONS_BY_VERSION:
        raise ValueError("Versión de instrucciones desconocida.")
    version = source.get("dataset_version")
    dataset, rubric, cases = load_plan(version)
    if (
        source.get("schema_version") != "memory-extraction-run-v1"
        or source.get("status") != "complete"
        or source.get("planned_cases") != len(cases)
        or source.get("dataset_sha256") != hashlib.sha256(dataset.read_bytes()).hexdigest()
        or (rubric is not None and (
            source.get("rubric_sha256") != hashlib.sha256(rubric.read_bytes()).hexdigest()
            or source.get("term_policy") != TERM_POLICY
        ))
        or source.get("instructions_sha256")
        != hashlib.sha256(INSTRUCTIONS_BY_VERSION[source_prompt].encode()).hexdigest()
        or not isinstance(source.get("cases"), list)
        or len(source["cases"]) != len(cases)
    ):
        raise ValueError("La ejecución no está completa o ha cambiado el banco o el prompt.")

    seen = set()
    rows = []
    for case, saved in zip(cases, source["cases"], strict=True):
        cid = case.case_id
        local = cid in LOCAL_CASES
        expected = asdict(case.expected)
        expected["content_terms"] = list(case.expected.content_terms)
        if (
            not isinstance(saved, dict) or saved.get("case_id") != cid
            or saved.get("source") != ("local" if local else "openai")
            or saved.get("expected") != expected
            or (rubric is not None and saved.get("language") != cid.split("-")[0])
        ):
            raise ValueError(f"{cid} no se corresponde con el caso original.")
        if not local:
            rid = saved.get("response_id")
            if not isinstance(rid, str) or not rid.strip() or rid in seen:
                raise ValueError(f"{cid} no tiene una respuesta identificable y única.")
            seen.add(rid)
        elif "response_id" in saved:
            raise ValueError(f"{cid} debe haberse descartado en local.")

        if saved.get("rejected") is True:
            if local or "decision" in saved or saved.get("field_term_match") is not False:
                raise ValueError(f"{cid} tiene datos incompatibles con un rechazo.")
            rows.append({"case_id": cid, "literal": False, "bilingual": False,
                         "flags": ["rejected"], "replayed": False})
            continue

        original = parse_memory_extraction(_payload(saved.get("decision"), source_prompt))
        literal = matches_expected_fields(original, case.expected)
        if (
            saved.get("field_term_match") is not literal
            or saved.get("action_match") is not (original.action == case.expected.action)
            or (local and original.action != "discard")
        ):
            raise ValueError(f"{cid} tiene resultados inconsistentes.")
        proposal = saved.get("original_proposal") if saved.get("adjusted_by_service") else saved["decision"]
        if not local and (not isinstance(proposal, dict) or
                          proposal.get("action") != saved.get("proposed_action")):
            raise ValueError(f"No se puede reconstruir la propuesta original de {cid}.")

        generator = _SavedGenerator(None if local else _payload(proposal, source_prompt))
        current = MemoryExtractionService(generator).propose(
            case.interaction, existing_memories=case.existing_memories,
            source_blocked=case.source_blocked,
        )
        if generator.used == local:
            raise ValueError(f"Ha cambiado la vía de resolución de {cid}.")
        rows.append({
            "case_id": cid,
            "literal": literal,
            "bilingual": matches_bilingual_fields(original, case.expected),
            "flags": list(content_review_flags(original, case.interaction)),
            "language_flags": list(language_review_flags(original, case.interaction)),
            "requires_content_review": original.action in {"create", "update"},
            "replayed": True,
            "decision_changed": current != original,
            "replay_bilingual": matches_bilingual_fields(current, case.expected),
            "replay_flags": list(content_review_flags(current, case.interaction)),
            "replay_language_flags": list(language_review_flags(current, case.interaction)),
        })

    count = sum(r["literal"] for r in rows)
    if source.get("summary", {}).get("field_term_matches") != count:
        raise ValueError("La referencia literal no coincide con la ejecución almacenada.")
    return {
        "schema_version": "memory-extraction-review-v1",
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "dataset_version": version,
        "source_prompt_version": source_prompt,
        "replay_prompt_version": MEMORY_EXTRACTION_PROMPT_VERSION,
        "term_policy": TERM_POLICY,
        "cases": rows,
        "summary": {
            "total": len(rows),
            "literal": count,
            "bilingual": sum(r["bilingual"] for r in rows),
            "flagged_cases": [r["case_id"] for r in rows if r["flags"]],
            "changed_decisions": [r["case_id"] for r in rows if r.get("decision_changed")],
            "language_cases": [r["case_id"] for r in rows if r.get("language_flags")],
            "replay_language_cases": [r["case_id"] for r in rows if r.get("replay_language_flags")],
            "replay_flagged_cases": [r["case_id"] for r in rows if r.get("replay_flags")],
            "content_review_required": [r["case_id"] for r in rows if r.get("requires_content_review")],
        },
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--output", type=Path, help="Permite guardar una copia de la revisión.")
    args = parser.parse_args(argv)
    if args.output and (args.output.exists() or args.output.is_symlink()):
        parser.error("El destino ya existe. Usa otro nombre para la revisión.")
    result = review(args.report)
    if args.output:
        write_json_atomic(args.output, result)
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
    print("Las coincidencias de términos requieren revisión de significado.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
