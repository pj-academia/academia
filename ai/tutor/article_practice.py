"""Revisión conservadora de ejercicios básicos de artículos sin contexto."""

import re


_REQUEST = re.compile(
    r"\b(?:practi[cs]e|exercise|blanks?|gaps?|practicar|práctica|ejercicio|huecos?)\b"
)
_KEEP = re.compile(
    r"\b(?:answers?|solutions?|explain|correct\w*|respuestas?|solucion\w*|solución|"
    r"explica\w*|corrige|corrígeme|translate|traduce|zero|cero|multiple|opciones|"
    r"about|sobre|theme|tema|story|historia|include|incluye|using|usando|"
    r"english|spanish|inglés|español|travel|viaje\w*|deporte\w*|sports?|school|colegio)\b"
)
_LINE = re.compile(r"^\s*(?:\*\*)?\d+[.)](?:\*\*)?\s+(.+)$")
_COUNTS = {"two": 2, "three": 3, "four": 4, "dos": 2, "tres": 3, "cuatro": 4}


def clarify_article_practice(query: str, text: str) -> str:
    """Solo sustituye listas genéricas de 2–4 huecos aislados por una escena revisada."""
    q = query.casefold()
    if not _REQUEST.search(q) or not re.search(r"\b(?:articles|artículos)\b", q):
        return text
    clean = re.sub(r"\b(?:(?:without|no) (?:answers|solutions)|sin (?:respuestas|soluciones))\b", "", q)
    if _KEEP.search(clean) or not re.search(r"\ba\W+an\W+(?:(?:or|and|y|o)\W+)?the\b", q):
        return text
    if re.search(r"\b(?:no article|sin artículo|zero article)\b|[Øø]", text, re.I):
        return text
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return text
    counts = re.findall(r"\b(?:\d+|one|two|three|four|five|six|un[oa]|dos|tres|cuatro|cinco|seis)\b", q)
    explicit = re.search(r"\b(\w+)\s+(?:gaps?|blanks?|huecos?)\b", q)
    if explicit and counts == [explicit[1]]:
        requested = str(_COUNTS.get(explicit[1], explicit[1]))
        if requested not in {"2", "3", "4"}:
            return text
        if len(re.findall(r"_{2,}", text)) != int(requested):
            return _scene(q, int(requested))
    if len(lines) > 5:
        return text
    numbered = [_LINE.fullmatch(line) for line in lines]
    if numbered[0] is None:
        if "__" in lines[0] or len(lines[0].split()) > 18:
            return text
        numbered.pop(0)
    if not numbered or any(row is None for row in numbered):
        return text
    # Una línea puede contener varios huecos. Contarlos antes de aceptar repeticiones.
    gaps = [re.findall(r"_{2,}", row[1]) for row in numbered]
    if not all(gaps):
        return text
    n = len(numbered)
    if n not in (2, 3, 4):
        return text
    if counts and (len(counts) != 1 or _COUNTS.get(counts[0], counts[0]) not in (n, str(n))):
        return text
    # Repetir un sustantivo no demuestra que sea el mismo objeto. Para una
    # práctica de referencia sin contexto inicial, hacer explícita la relación.
    if len(lines) == n and re.search(
        r"\b(?:first mention|reference back|same object|primera mención|"
        r"menciona\w* de nuevo|mismo objeto|vuelve a mencionar)\b", q
    ) and not all(re.search(r"\b(?:same|only|previously|mentioned|just|identical)\b",
                            row[1], re.I) for row in numbered):
        return _scene(q, n)
    # Sin consigna ni referente previo, «___ chair is on the left» admite a y the.
    if len(lines) == n and re.match(r"_{2,} [a-z]+ (?:is|was) (?:on|in|by|near) ", numbered[0][1], re.I):
        return _scene(q, n)
    # Un lugar cerca de casa no es necesariamente único, incluso si se retoma
    # otro objeto en la lista. No sustituir un lugar ya identificado.
    previous = set()
    for row in numbered:
        sentence = row[1].casefold()
        place = re.search(
            r"_{2,}\s+([a-z]+) (?:near|next to|opposite|beside|across from) "
            r"(?:my|our|your|their|the) [a-z]+[.!?]?$", sentence,
        )
        if place and place[1] not in previous and not re.search(r"[.!?].+\w|[,;:]", sentence):
            return _scene(q, n)
        previous.update(re.findall(r"[a-z]+", sentence))
    seen = set()
    for row in numbered:
        sentence = row[1].casefold()
        noun = re.search(r"_{2,}\s+([a-z]+)", sentence)
        if not noun or noun[1] in seen or len(re.findall(r"_{2,}", sentence)) != 1:
            return text
        if re.search(r"[.!?].+\w|[,;:]|\b(?:same|only|first|again|mentioned|previously)\b", sentence):
            return text
        seen.add(noun[1])
    return _scene(q, n)


def _scene(q: str, n: int) -> str:
    spanish = bool(re.search(r"\bartículos\b", q))
    instructions = (
        "Completa con a, an o the. Son objetos desconocidos hasta su primera mención."
        if spanish else
        "Fill in a, an or the. Each object is new to the listener when first mentioned."
    )
    pairs = (
        "I picked ___ apple from a basket of identical apples.",
        "I washed ___ apple I had just picked.",
        "I chose ___ pear at random from a box of identical pears.",
        "I put ___ pear I had just chosen in my bag.",
    )
    return instructions + "\n" + "\n".join(f"{i}. {item}" for i, item in enumerate(pairs[:n], 1))
