"""Reconoce declaraciones explícitas de credenciales en texto educativo."""

import re
import unicodedata


_CREDENTIAL = re.compile(
    r"(?<![\w-])sk-(?:proj-|svcacct-)?[a-z0-9_-]{20,}"
    r"|\b(?:openai[_ -])?(?:api[_ -]?key|clave (?:de (?:la )?)?api|"
    r"contrase[ñn]a|password|passphrase|access[_ -]token)\b"
    r"(?:\s*[:=]\s*|\s+(?:es|is)\s*[:=]?\s+)\S+",
    re.I,
)


def contains_credential(text: str) -> bool:
    """Heurística conservadora. La excepción o el registro nunca incluyen el valor."""
    return bool(_CREDENTIAL.search(unicodedata.normalize("NFKC", text)))


def require_educational_text(text: str) -> None:
    if contains_credential(text):
        raise ValueError("Retira la posible credencial antes de continuar.")
