"""Revisa prácticas de huecos que contrastan un periodo cerrado con otro en curso."""

import re


_PRACTICE = re.compile(
    r"\b(?:practi[cs]e|practicar|pr[aá]ctica|ejercicios?|exercises?|gaps?|huecos?|"
    r"completar|rellenar|fill[- ]in|blanks?)\b"
)
_PROTECTED = re.compile(
    r"\b(?:correct|correction|check|wrong|corr[ií]ge\w*|corregir|correcci[oó]n|"
    r"traduc\w*|translate|solutions?|answers?|respuestas?|solucion\w*|soluci[oó]n|"
    r"multiple[- ]choice|opci[oó]n m[uú]ltiple)\b"
)
_NUMBERED = re.compile(r"^\s*(?:\*\*)?\d{1,2}[.)](?:\*\*)?\s+")
_VERB = re.compile(r"_{2,}\s*\(\s*(?:(?:not|already|never)\s*/\s*)?[a-z]+(?: [a-z]+)?\s*\)")
_PAST = re.compile(
    r"\b(?:yesterday|last (?:night|week|month|year|summer|winter|spring|autumn|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday)|ago|in (?:19|20)\d\d|"
    r"when (?:i|he|she|we|they) (?:was|were))\b"
)

# Material revisado, sin claves de respuesta. Los dos primeros ítems de cada
# serie ya cubren el contraste, incluso en una práctica de solo dos huecos.
_WORK = (
    "I ___ (join) the design team in 2019.",
    "I ___ (know) my manager since 2020, and we still work together.",
    "We ___ (finish) our first project last Friday.",
    "I ___ (be) the team leader since 2023, and I still hold that position.",
    "Our team ___ (win) a design award last year.",
    "I ___ (give) a presentation to our clients yesterday.",
)
_HOBBIES = (
    "I ___ (own) this guitar since 2018, and it is still mine.",
    "My band ___ (play) at a festival last Saturday.",
    "I ___ (take) my first dance class in 2021.",
    "We ___ (be) members of the chess club since 2022, and we still belong to it.",
    "I ___ (paint) a picture of the sea yesterday.",
    "I ___ (know) my art teacher since 2019, and we still meet every week.",
)
_DAILY = (
    "We ___ (move) into this neighbourhood in 2020.",
    "I ___ (know) my neighbours since 2020, and we are still friends.",
    "My sister ___ (buy) a new desk last week.",
    "My brother ___ (have) the same bike since 2021, and he still rides it to work.",
    "I ___ (see) a friend at the market yesterday.",
    "Our street ___ (be) closed since Monday, and it is still closed today.",
)


def _series(query: str) -> tuple[str, ...]:
    if re.search(r"\b(?:work|job|career|office|business|trabajo|laboral\w*|empleo|oficina)\b", query):
        return _WORK
    if re.search(r"\b(?:hobby|hobbies|leisure|free time|afici[oó]n\w*|ocio|pasatiempos?|tiempo libre)\b", query):
        return _HOBBIES
    return _DAILY


def _signal(sentence: str) -> str | None:
    sentence = sentence.casefold().replace("*", "")
    if not _VERB.search(sentence):
        return None
    # «Since» también puede introducir una causa. Solo aceptar un punto de inicio
    # temporal y un estado, o una marca inequívoca de continuidad.
    if re.search(r"\bsince (?:\d{4}|last \w+|yesterday|[a-z]+day|january|february|march|"
                 r"april|may|june|july|august|september|october|november|december)\b", sentence) and (
        re.search(r"\((?:be|have|know|own|belong|love|like|want|need)\)", sentence)
        or re.search(r"\b(?:still|to this day|up to now)\b", sentence)
    ):
        return "ongoing"
    if re.search(r"\bsince\b", sentence):
        return None
    if _PAST.search(sentence):
        return "finished"
    if re.search(r"\bfor\b.*\b(?:still|to this day)\b", sentence):
        return "ongoing"
    return None


def add_tense_instruction(query: str, text: str) -> str:
    """Especificar las dos formas permitidas si solo se entregaron frases sueltas."""
    request = query.casefold()
    if not _PRACTICE.search(request) or re.search(
        r"\b(?:only|just|solo|solamente|sin consigna|no instructions|without instructions|"
        r"corrige\w*|correct|check|translate|traduce|continuous|continuo)\b", request
    ):
        return text
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not 2 <= len(lines) <= 6 or not all(_NUMBERED.match(line) for line in lines):
        return text
    if {_signal(line) for line in lines} != {"finished", "ongoing"}:
        return text
    explicit = (re.search(r"\b(?:simple past|past simple|pasado simple)\b", request)
                and re.search(r"\b(?:present perfect|presente perfecto)\b", request))
    if not explicit and not re.search(r"\b(?:what (?:can|should) i|qué (?:puedo|debería|debo))\b", request):
        return text
    spanish = bool(re.search(r"\b(?:quiero|practicar|frases|huecos|ejercicios|dame|qué|español)\b", request))
    if re.search(r"\bin english\b|\ben inglés\b", request):
        spanish = False
    title = ("Completa con el pasado simple o el presente perfecto del verbo indicado."
             if spanish else "Use the simple past or present perfect of the verb in brackets.")
    return title + "\n" + text


def ensure_clear_tense_practice(query: str, text: str) -> str:
    """Reemplaza solo una lista numerada de 2 a 6 frases, conservando el resto."""
    request = query.casefold()
    protected = re.sub(
        r"\b(?:(?:without|no) (?:answers?|solutions?)|sin (?:respuestas?|soluciones))\b",
        "", request,
    )
    if not _PRACTICE.search(request) or _PROTECTED.search(protected):
        return text
    if not re.search(r"\b(?:past simple|simple past|pasado simple)\b", request):
        return text
    if not re.search(r"\b(?:present perfect|presente perfecto)\b(?! continuous)", request):
        return text

    lines = text.splitlines(keepends=True)
    indices = [
        i for i, line in enumerate(lines)
        if _NUMBERED.match(line) and "__" in line and re.search(r"[a-zA-Z]{2}", line)
    ]
    if not 2 <= len(indices) <= 6:
        return text
    # Una explicación, otra actividad o alternativas intercaladas deben quedar intactas.
    if any(lines[i].strip() and i not in indices for i in range(indices[0], indices[-1])):
        return text
    if any(len(re.findall(r"_{2,}", lines[i])) != 1 for i in indices):
        return text
    if {_signal(lines[i]) for i in indices} == {"finished", "ongoing"}:
        return text

    for number, (i, sentence) in enumerate(zip(indices, _series(request)), start=1):
        ending = lines[i][len(lines[i].rstrip("\r\n")):]
        lines[i] = f"{number}. {sentence}{ending}"
    return "".join(lines)
