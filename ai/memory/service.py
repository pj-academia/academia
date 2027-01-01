"""Coordina embeddings y búsqueda para preparar contexto educativo acotado."""

from __future__ import annotations

import json
from dataclasses import dataclass
from math import isfinite
from typing import Callable, Collection, Protocol, Sequence

from ai.credentials import require_educational_text
from ai.memory.chroma_store import MEMORY_TYPES
from ai.memory.intent import fallback_intent, focus_terms
from ai.memory.retrieval import RetrievedMemory


@dataclass(frozen=True)
class RetrievalTrace:
    """Diagnóstico opcional para la evaluación. Se excluye del contexto del tutor."""

    vector_ids: tuple[str, ...]
    fallback: str | None
    hybrid_used: bool = False


class EmbeddingProvider(Protocol):
    def embed_text(self, text: str) -> tuple[float, ...]: ...


class MemoryRetriever(Protocol):
    def retrieve(
        self,
        query_embedding: Sequence[float],
        *,
        user_id: str,
        top_k: int,
        min_similarity: float,
        memory_types: Collection[str] | None,
    ) -> list[RetrievedMemory]: ...


class MemoryContextError(ValueError):
    """El almacén devolvió recuerdos que no cumplen el contrato del contexto."""


@dataclass(frozen=True)
class MemoryContextPolicy:
    top_k: int = 3
    min_similarity: float = 0.70
    max_query_chars: int = 4000
    max_memory_chars: int = 600
    max_context_chars: int = 1800
    topic_fallback: bool = True
    hybrid_progress: bool = True

    def __post_init__(self) -> None:
        if type(self.topic_fallback) is not bool:
            raise ValueError("topic_fallback debe ser un booleano.")
        if type(self.hybrid_progress) is not bool:
            raise ValueError("hybrid_progress debe ser un booleano.")
        limits = (
            self.top_k,
            self.max_query_chars,
            self.max_memory_chars,
            self.max_context_chars,
        )
        if any(type(value) is not int or value <= 0 for value in limits):
            raise ValueError("Los límites del contexto deben ser enteros positivos.")
        if self.top_k > 10:
            raise ValueError("El contexto admite un máximo de 10 memorias.")
        if self.max_context_chars < len(MemoryContext().to_json()):
            raise ValueError("El presupuesto debe permitir al menos el JSON de contexto vacío.")
        if (
            isinstance(self.min_similarity, bool)
            or not isinstance(self.min_similarity, (int, float))
            or not isfinite(self.min_similarity)
            or not -1 <= self.min_similarity <= 1
        ):
            raise ValueError("min_similarity debe ser un número finito entre -1 y 1.")


@dataclass(frozen=True)
class MemoryContextItem:
    memory_id: str
    memory_type: str
    content: str
    similarity: float


@dataclass(frozen=True)
class MemoryContext:
    items: tuple[MemoryContextItem, ...] = ()

    def to_json(self) -> str:
        """Serializa los recuerdos como datos; no es un mensaje de sistema.

        Se excluye la similitud: sirve para búsqueda, no es confianza educativa.
        El constructor del prompt deberá mantener la regla de tratar este JSON
        como referencia no confiable y comprobar la autorización en PostgreSQL.
        """
        return json.dumps(
            {
                "kind": "untrusted_educational_memories",
                "memories": [
                    {
                        "memory_id": item.memory_id,
                        "memory_type": item.memory_type,
                        "content": item.content,
                    }
                    for item in self.items
                ],
            },
            ensure_ascii=False,
        )


class MemoryContextService:
    """Una consulta de texto entra; un contexto sin vectores sale."""

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        store: MemoryRetriever,
        *,
        policy: MemoryContextPolicy | None = None,
        on_retrieval: Callable[[RetrievalTrace], None] | None = None,
    ):
        self.embedding_provider = embedding_provider
        self.store = store
        self.policy = policy if policy is not None else MemoryContextPolicy()
        self.on_retrieval = on_retrieval

    def recall(
        self,
        query: str,
        *,
        user_id: str,
        memory_types: Collection[str] | None = None,
    ) -> MemoryContext:
        """Obtiene el contexto de una consulta sin guardar ni cachear recuerdos.

        El backend debe proporcionar el propietario de la sesión autenticada.
        Los errores del proveedor/almacén se propagan: un error no se confunde
        con una búsqueda correcta sin resultados.
        """
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("user_id es obligatorio.")
        if not isinstance(query, str) or not query.strip():
            raise ValueError("La consulta no puede estar vacía.")
        if len(query) > self.policy.max_query_chars:
            raise ValueError("La consulta supera la longitud máxima permitida.")

        require_educational_text(query)
        selected_types = None
        if memory_types is not None:
            if isinstance(memory_types, (str, bytes)):
                raise ValueError("memory_types debe ser una colección de tipos.")
            if any(not isinstance(item, str) or item not in MEMORY_TYPES for item in memory_types):
                raise ValueError("El filtro contiene un tipo de memoria no válido.")
            selected_types = tuple(sorted(set(memory_types)))
            if not selected_types:
                return MemoryContext()

        vector = self.embedding_provider.embed_text(query.strip())
        matches = self._checked_matches(
            vector,
            user_id=user_id,
            top_k=self.policy.top_k,
            min_similarity=self.policy.min_similarity,
            memory_types=selected_types,
        )
        vector_ids = tuple(hit.memory.memory_id for hit in matches)
        intent = None
        hybrid_used = False
        if not matches and self.policy.topic_fallback and self.policy.min_similarity > 0:
            intent = fallback_intent(query, selected_types)
            if self.policy.hybrid_progress and (intent is None or intent.method == "preference") and (
                selected_types is None or "progress" in selected_types
            ):
                matches = self._hybrid_progress(query, vector, user_id)
                hybrid_used = bool(matches)
        if intent is not None and not hybrid_used:
            # Reutilizar el vector y comprobar también tipo, propietario y estado.
            candidates = self._checked_matches(
                vector,
                user_id=user_id,
                top_k=12,
                min_similarity=0.0,
                memory_types=(intent.memory_type,),
            )
            matches = [
                candidate for candidate in candidates
                if candidate.similarity > 0
                and len(candidate.memory.content) <= self.policy.max_memory_chars
                and intent.matches(candidate.memory.content)
            ]

        items: list[MemoryContextItem] = []
        for match in matches:
            memory = match.memory
            # Omitir resúmenes demasiado largos; no cortar frases ni alterar hechos.
            if len(memory.content) > self.policy.max_memory_chars:
                continue
            item = MemoryContextItem(
                memory_id=memory.memory_id,
                memory_type=memory.memory_type,
                content=memory.content,
                similarity=match.similarity,
            )
            candidate = MemoryContext(items=(*items, item))
            # Contar también metadatos y escapes JSON, no solo los resúmenes.
            if len(candidate.to_json()) <= self.policy.max_context_chars:
                items.append(item)
                if intent is not None:
                    break
        if self.on_retrieval is not None:
            self.on_retrieval(RetrievalTrace(
                vector_ids, intent.method if intent and not hybrid_used else None, hybrid_used
            ))
        return MemoryContext(items=tuple(items))

    def _hybrid_progress(
        self, query: str, vector: Sequence[float], user_id: str
    ) -> list[RetrievedMemory]:
        """Exige dos términos compartidos y separación entre candidatos del alumno."""
        terms = focus_terms(query)
        if len(terms) < 2 or self.policy.min_similarity <= 0.36:
            return []
        candidates = self._checked_matches(
            vector, user_id=user_id, top_k=12, min_similarity=0.36,
            memory_types=("progress",),
        )
        ranked = []
        for hit in candidates:
            if len(hit.memory.content) > self.policy.max_memory_chars:
                continue
            overlap = terms & focus_terms(hit.memory.content)
            if len(overlap) >= 2:
                ranked.append((0.75 * hit.similarity + 0.25 * len(overlap) / len(terms), hit))
        ranked.sort(key=lambda pair: pair[0], reverse=True)
        if not ranked or (len(ranked) > 1 and ranked[0][0] - ranked[1][0] < 0.05):
            return []
        return [ranked[0][1]]

    def _checked_matches(
        self,
        vector: Sequence[float],
        *,
        user_id: str,
        top_k: int,
        min_similarity: float,
        memory_types: Collection[str] | None,
    ) -> list[RetrievedMemory]:
        matches = self.store.retrieve(
            vector,
            user_id=user_id,
            top_k=top_k,
            min_similarity=min_similarity,
            memory_types=memory_types,
        )
        if len(matches) > top_k:
            raise MemoryContextError("El almacén devolvió más recuerdos de los permitidos.")

        seen_ids: set[str] = set()
        for match in matches:
            memory = match.memory
            if memory.user_id != user_id or memory.status != "active":
                raise MemoryContextError("El almacén devolvió una memoria no autorizada.")
            if (
                memory.memory_type not in MEMORY_TYPES
                or memory_types is not None and memory.memory_type not in memory_types
                or not isinstance(memory.memory_id, str)
                or not memory.memory_id.strip()
                or memory.memory_id in seen_ids
                or not isinstance(memory.content, str)
                or not memory.content.strip()
                or isinstance(match.similarity, bool)
                or not isinstance(match.similarity, (int, float))
                or not isfinite(match.similarity)
                or match.similarity < min_similarity
            ):
                raise MemoryContextError("El almacén devolvió una memoria inválida.")
            seen_ids.add(memory.memory_id)
        return matches
