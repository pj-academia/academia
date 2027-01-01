"""Comprobaciones de construcciones acotadas en consultas de corrección."""

import re


_SPANISH = re.compile(
    r"[¿¡]|\b(?:frase|respuesta|corrige|corriges|elegí|elige|traduce|traduzco|"
    r"escribí|quiero|diferencia|puedo|incorrecta|español|explica|completar)\b", re.I
)
_VERBS = {
    "be": ("was", "been"), "have": ("had", "had"), "know": ("knew", "known"),
    "live": ("lived", "lived"), "own": ("owned", "owned"), "work": ("worked", "worked"),
    "study": ("studied", "studied"), "teach": ("taught", "taught"),
    "play": ("played", "played"), "stay": ("stayed", "stayed"), "run": ("ran", "run"),
}
_DURATION = re.compile(
    r"(?P<subject>I|we|you|they|he|she|it)\s+_{2,}\s*\((?P<verb>[a-z]+)\)"
    r"(?P<detail>(?: [a-z'-]+){0,7}) for (?:\d{1,3}|[a-z-]+) "
    r"(?:days?|weeks?|months?|years?|hours?)\.?", re.I,
)
_TIME_CLUE = re.compile(
    r"\b(?:still|since|ago|until|before|last|yesterday|now|then|today|currently|"
    r"already|when|no longer|ya no|todav[ií]a|a[uú]n|sigo|sigue|dej[eé]|vend[ií]|"
    r"hasta|ayer|actualmente|ahora|desde)\b|\b(?:19|20)\d{2}\b", re.I,
)
_QUOTED = re.compile(r"""[«“‘"']([^»”’"'\n]{1,140})[»”’"']""")
_INDIRECT = re.compile(
    r"(?P<subject>[A-Z][a-z]{0,24}|I|we|they|she|you|he) said "
    r"(?P<recipient>me|us|you|her|him|them) that (?P<clause>[a-zA-Z][a-zA-Z ,'-]{1,90})\.?"
)
_TELL_OBJECT = re.compile(r"\b(?:tell|told) (a story|a joke|a lie|the truth)\b", re.I)
_WRONGLY_REJECTED = re.compile(
    r"^\s*(?:[-•]\s*)?(?:❌|✗|incorrect[oa]?:|wrong:)\s*[«“\"']?"
    r"(?:I|you|he|she|we|they|[A-Z][a-z]+) told (a story|a joke|a lie|the truth)"
    r"[.!]?[»”\"']?\s*$", re.M,
)


def _tell_exceptions(query: str, reply: str, spanish: bool) -> str:
    """Conserva las traducciones correctas y evita censurar expresiones completas."""
    if not re.search(r"\btell\b", query, re.I):
        return reply
    clean = reply.replace("*", "")
    rejected = _WRONGLY_REJECTED.search(clean)
    if rejected and re.search(r"\bsay\b", query, re.I):
        obj = rejected[1]
        spanish = bool(_SPANISH.search(clean)) or spanish
        explanation = (
            "Con **say** se dice algo y se puede indicar a quién con **to**. "
            "Con **tell** el destinatario va sin **to**. En estas expresiones puede omitirse."
            if spanish else
            "With **say**, use **to** before the listener. With **tell**, use the listener "
            "without **to**. In these expressions the listener is optional."
        )
        return (
            f"{explanation}\n\n- She said hello to me.\n- She told me that it was late."
            f"\n- She told {obj}.\n- She told me {obj}."
        )

    match = _TELL_OBJECT.search(clean)
    if not match or not re.search(r"\b(?:tradu\w+|translate\w*)\b", query, re.I):
        return reply
    obj = match[1].lower()
    if not re.search(rf"\btold (?:[a-z]+ ){{1,3}}{obj}\b", clean, re.I):
        return reply
    if re.search(r"\b(?:destinatario|omit\w*|optional|listener|recipient)\b", clean, re.I):
        return reply
    note = (
        f"En **tell {obj}** el destinatario es opcional."
        if spanish else f"In **tell {obj}** the listener is optional."
    )
    return f"{reply}\n\n{note}"


def _duration_feedback(sentence: str, spanish: bool) -> str | None:
    gap = _DURATION.fullmatch(sentence.strip())
    if not gap:
        return None
    subject = gap["subject"].lower()
    verb = gap["verb"].lower()
    if verb not in _VERBS:
        return None
    past, participle = _VERBS[verb]
    if verb == "be" and subject in ("we", "you", "they"):
        past = "were"
    auxiliary = "has" if subject in ("he", "she", "it") else "have"
    perfect = f"{auxiliary} {participle}"
    if spanish:
        return (
            "Ambas formas pueden ser correctas. **For** indica cuánto dura el periodo. "
            "La frase por sí sola no aclara si terminó.\n\n"
            f"- **{past}** (past simple) si el periodo terminó en el pasado.\n"
            f"- **{perfect}** (present perfect) si la situación sigue vigente hoy.\n\n"
            "Para exigir una única respuesta hace falta más contexto."
        )
    return (
        "Both forms are possible. **For** gives the length of the period. "
        "The sentence alone does not say whether it ended.\n\n"
        f"- **{past}** (past simple) for a finished period in the past.\n"
        f"- **{perfect}** (present perfect) if the situation continues today."
    )


def localize_article_reasons(query: str, reply: str) -> str:
    """Conservar las correcciones y explicar en español los sonidos reconocidos."""
    if not re.search(r"\bcorr[ií]ge\w*\b", query, re.I) or re.search(
        r"\b(?:ingl[eé]s|english|tradu\w*|biling[uü]e)\b", query, re.I
    ):
        return reply
    rows = re.split(r"(?m)(?=^\d+[.)] )", reply.strip())[1:]
    if not rows or len(rows) != len(re.findall(r"\b\d+[.)] ", query)):
        return reply
    result = []
    for row in rows:
        sentence, sep, reason = row.replace("*", "").partition("Reason:")
        if not sep or "sound" not in reason or not re.search(r"\b(?:a|an) \w+", sentence):
            return reply
        if "/j/" in reason or "/ju" in reason:
            why = "Usamos «a» porque la palabra siguiente empieza por el sonido consonántico /j/."
        elif "vowel sound" in reason and " an " in sentence:
            why = "Usamos «an» porque la palabra siguiente empieza por un sonido vocálico."
            if "silent" in reason:
                why += " La h inicial no se pronuncia."
        else:
            return reply
        result.append(f"{sentence.strip()} {why}")
    return "\n".join(result)


def check_grammar_feedback(query: str, reply: str) -> str:
    """Interviene solo en correcciones concretas, sin resolver prácticas nuevas."""
    examples = _QUOTED.findall(query)
    instruction = _QUOTED.sub(" ", query)
    spanish = bool(_SPANISH.search(instruction))
    if len(examples) != 1:
        return _tell_exceptions(query, reply, spanish)
    example = examples[0]
    if (
        re.search(r"\b(?:past simple|simple past|pasado simple)\b", instruction, re.I)
        and re.search(r"\b(?:present perfect|presente perfecto)\b", instruction, re.I)
        and not _TIME_CLUE.search(query)
        and re.search(r"\b(?:mal|error|correct\w*|incorrect\w*|wrong|right|chose|elegí|respuesta|answer)\b",
                      instruction, re.I)
    ):
        return _duration_feedback(example, spanish) or reply

    # Cuando se piden las dos construcciones, conservar el destinatario en ambas.
    reported = _INDIRECT.fullmatch(example.strip())
    if not reported or not all(re.search(rf"\b{word}\b", instruction, re.I) for word in ("say", "tell")):
        return reply
    if not re.search(r"\b(?:corrige\w*|correcci[oó]n|correct\w*|rewrite|fix|reescri\w*)\b", instruction, re.I):
        return reply
    subject, person, clause = reported["subject"], reported["recipient"], reported["clause"].strip()
    said = f"{subject} said to {person} that {clause}."
    told = f"{subject} told {person} that {clause}."
    if all(form.casefold() in reply.replace("*", "").casefold() for form in (said, told)):
        return reply
    note = (
        "Para conservar el destinatario, usa **say to someone** o **tell someone**. "
        "En pasado son **said** y **told**."
        if spanish else
        "Keep the listener with **say to someone** or **tell someone**. "
        "The past forms are **said** and **told**."
    )
    return f"{note}\n\n- {said}\n- {told}"
