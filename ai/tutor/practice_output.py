"""Impide que un ejemplo de formato adelante respuestas de la práctica."""

import re


_OPTION = re.compile(r"(?:^|\s)\*{0,2}([A-Da-d])[.)]\*{0,2}\s+\S")
_FORMAT = re.compile(
    r"\b(?:format(?:o)?|plantilla|template|"
    r"(?:reply|respond|answer|send your answers)\b.{0,60}?(?:like(?: this)?|with|as follows)|"
    r"(?:responde|contesta|responder|contestar|envía tus respuestas)\b.{0,45}?(?:as[ií]|con|como))"
    r"\b",
    re.IGNORECASE,
)
_KEY = re.compile(
    r"\b(?:solutions?|answer key|correct answers?|correction|soluci[oó]n(?:es)?|"
    r"respuestas? correctas?|correcci[oó]n|clave)\b",
    re.IGNORECASE,
)
# El valor es solo una palabra. Se mantienen los números, el Markdown y los saltos.
_ENTRY = re.compile(
    r"(?<!\w)\d{1,2}[*`]*(?:\s*[.):=-]\s*|\s+|(?P<compact>(?=[A-Da-d]\b)))[*`]*"
    r"(?P<value>[^\W\d_]{1,18}|_{2,}|[Øø—–-])"
)
_SEPARATORS = " \t\r\n,;:.|/…`*>-"


_NO_KEY = re.compile(
    r"\b(?:without|no|sin|don't|don’t|do not|omit|omite|oculta|hide|avoid)\b"
    r"[^.!?;\n]{0,40}\b(?:answers?|solutions?|key|respuestas?|soluci[oó]n(?:es)?|clave)\b", re.I,
)
_CORRECTION = re.compile(
    r"\b(?:correct|check|mark|grade|solve|corr[ií]ge\w*|revisa|resuelve|"
    r"my answers|mis respuestas|solutions?|answers?|answer key|soluci[oó]n(?:es)?|"
    r"respuestas?|clave)\b", re.I,
)
_PRACTICE = re.compile(
    r"\b(?:exercises?|practi[cs]e|gaps?|blanks?|quiz|ejercicios?|pr[aá]ctica[rs]?|huecos?)\b", re.I,
)
_KEY_HEADER = re.compile(
    r"(?:^|(?<=[.!?])\s+)[ \t#>*_-]*(?:answer key|correct answers?|answers?|solutions?|"
    r"soluci[oó]n(?:es)?|respuestas?(?: correctas?)?|clave(?: de respuestas)?)"
    r"[\t *_]*(?::|$|(?=\d+[.)]))", re.I | re.M,
)


def remove_premature_key(query: str, text: str) -> str:
    """Separa una clave final de la práctica inicial, respetando las correcciones."""
    if not _NO_KEY.search(query) and (not _PRACTICE.search(query) or _CORRECTION.search(query)):
        return text
    header = _KEY_HEADER.search(text)
    if not header:
        return text
    exercise = text[:header.start()].rstrip()
    if exercise and (re.search(r"_{2,}", exercise) or _OPTION.search(exercise)
                     or re.search(r"(?m)^\s*1[.)]\s", exercise)):
        return exercise
    # Una clave sin un ejercicio separable no puede mostrarse como práctica.
    return ""


def _blank_entries(line: str, choices: set[str]) -> str | None:
    """Solo acepta una lista completa. No recorta una frase que empieza por un número."""
    entries = list(_ENTRY.finditer(line))
    if not entries or _ENTRY.sub("", line).strip(_SEPARATORS):
        return None
    result = []
    start = 0
    for entry in entries:
        left, right = entry.span("value")
        result.append(line[start:left])
        value = entry["value"]
        # En «1a» la letra debe corresponder a una opción real de la práctica.
        # No interpretar unidades, ordinales ni referencias como «3D» por defecto.
        if entry["compact"] is not None and value.casefold() not in choices:
            return None
        if entry["compact"] is not None:
            result.append(". ")
        result.append(value if value.startswith("_") else "___")
        start = right
    return "".join(result) + line[start:]


def hide_solved_formats(text: str) -> str:
    """Vacía plantillas numeradas al enseñar cómo responder, sin tocar las opciones.

    Se exige además una señal de práctica en el texto. Una lista de correcciones
    o una clave explícita se mantiene para su revisión por el alumno.
    """
    lines = text.splitlines(keepends=True)
    choices = {letter.casefold() for line in lines for letter in _OPTION.findall(line)}
    if len(choices) < 2 and not any("__" in line and re.search(r"[^\W\d_]{2}", line) for line in lines):
        return text

    in_format = False
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        first = re.search(r"\d", line)
        prefix = line[:first.start()] if first else line
        if _KEY.search(prefix):
            in_format = False
            continue
        if _FORMAT.search(prefix):
            in_format = True
            if not first:
                continue
        elif not in_format:
            continue
        else:
            prefix = ""
        if first and len(choices) >= 2:
            # «1. go» puede ser el enunciado de una pregunta justo después
            # de la plantilla. Conservarlo cuando siguen sus opciones.
            following = next(
                (lines[i] for i in range(index + 1, len(lines)) if lines[i].strip()), ""
            )
            if _OPTION.match(following.lstrip()):
                in_format = False
                continue
        replacement = _blank_entries(line[len(prefix):], choices)
        if replacement is None:
            in_format = False
        else:
            lines[index] = prefix + replacement
    return "".join(lines)
