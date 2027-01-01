"""Criterios acotados de recuperación cuando el tema y el recuerdo usan palabras distintas."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Callable, Collection


def _normalize(text: str) -> str:
    folded = unicodedata.normalize("NFD", text.casefold())
    return " ".join("".join(c for c in folded if not unicodedata.combining(c)).split())


_TOPIC = re.compile(
    r"\b(?:(?:present|past|future) (?:simple|continuous|perfect(?: continuous)?)"
    r"|(?:zero|first|second|third|mixed) conditionals?|conditionals"
    r"|passive voice|reported speech|modal verbs|phrasal verbs"
    r"|(?:travel|work) vocabulary)\b"
)
_EXPLANATION = re.compile(
    r"\b(?:explain|explanation|help me understand|difference between|how (?:do|can|should) "
    r"(?:i|we|you) use|what does .{1,80} mean|explica(?:r|me|rmelo|rme|s)?|"
    r"diferencia entre|como se usa|que significa|ayudame a entender)\b"
)
_LANGUAGE = re.compile(
    r"\b(?:speak|reply|respond|answer|write|habla(?:me)?|responde(?:me)?|contesta(?:me)?|"
    r"escribe(?:me)?)\b.{0,45}\b(?:in|en) (?:english|spanish|ingles|espanol)\b"
)
_NEXT_PRACTICE = re.compile(
    r"\b(?:what (?:should|can|could|do) (?:i|we) (?:practice|practise|study|review|learn|work on)"
    r"|what (?:to|can i) (?:review|study|practi[cs]e) next|my (?:next (?:lesson|exercise)|progress)"
    r"|how (?:am i doing|did i do)|que (?:(?:deberia|puedo|podria|debo) )?"
    r"(?:repasar|estudiar|practicar|practico|repaso|estudio)|mi (?:progreso|siguiente ejercicio)"
    r"|como voy)\b"
)
_STYLE = re.compile(
    r"\b(?:explanations?|examples?|answers?|feedback|corrections?|explicacion(?:es)?|"
    r"ejemplos?|respuestas?|correcciones|comentarios|retroalimentacion)\b"
)
_FORMAT = re.compile(
    r"\b(?:english|spanish|ingles|espanol|short|brief|concise|detailed|simple|visual|"
    r"breves?|cortas?|detalladas?|sencillas?|paso a paso|step[ -]by[ -]step)\b"
)
_SCORE = re.compile(r"(?<![\d.,/-])(\d{1,3})\s*(?:/|out of|de|sobre)\s*(\d{1,3})(?![\d/])")
_ASSESSMENT = re.compile(
    r"\b(?:scored|score|correct|quiz|test|exercise|answers?|obtuvo|acerto|aciertos?|"
    r"correctas?|ejercicio|prueba|examen|puntuacion|nota)\b"
)

# No considerar palabras de la consigna como evidencia del tema estudiado.
_COMMON = frozenset("""
the a an about some any and or my your that this these those here there was are
how can could would you please explain show give help understand difference between
when should which what does mean meaning use using examples example two three
practising practicing correctly perfectly
english spanish practice practise exercise exercises learn learning learner student
with for from have need more again tell short brief sentence sentences choose
el la los las como por para que cual con entre mis tus una unos unas quiero
puedo puedes explicar explicame explica diferencia practicar practica ejercicios
ejercicio ejemplos ejemplo ingles espanol sobre breve dos tres frases usar usa
ayuda ayudame entender elegir dame favor siguiente hoy ahora clase saber
""".split())


def focus_terms(text: str) -> frozenset[str]:
    """Términos para confirmar una coincidencia vectorial en temas sin etiqueta."""
    normalized = _normalize(text)
    terms = set(re.findall(r"[a-z]{3,}", normalized))
    # En contrastes explícitos pueden estudiarse palabras de dos letras.
    for left, right in re.findall(r"\b([a-z]{2,}) (?:and|y|vs\.?|versus) ([a-z]{2,})\b", normalized):
        terms.update((left, right))
    return frozenset(terms) - _COMMON


def _has_style(content: str) -> bool:
    return bool(_STYLE.search(content) and _FORMAT.search(content))


def _has_result(content: str) -> bool:
    if not _ASSESSMENT.search(content):
        return False
    return any(0 <= int(n) <= int(total) and int(total) > 0 for n, total in _SCORE.findall(content))


@dataclass(frozen=True)
class MemoryIntent:
    method: str
    memory_type: str
    criterion: Callable[[str], bool]

    def matches(self, content: str) -> bool:
        return self.criterion(_normalize(content))


def fallback_intent(query: str, allowed: Collection[str] | None) -> MemoryIntent | None:
    """Elige como máximo una segunda consulta. Un tema explícito prima sobre el estilo."""
    text = _normalize(query)
    if allowed is None or "progress" in allowed:
        topics = set(_TOPIC.findall(text))
        if topics:
            return MemoryIntent(
                "topic", "progress", lambda content: not topics.isdisjoint(_TOPIC.findall(content))
            )
        if _NEXT_PRACTICE.search(text):
            return MemoryIntent("progress", "progress", _has_result)
    if allowed is None or "preference" in allowed:
        if _EXPLANATION.search(text) or _LANGUAGE.search(text):
            return MemoryIntent("preference", "preference", _has_style)
    return None
