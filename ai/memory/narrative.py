"""Idioma de la narración y preferencias explícitas de comprensión en dos idiomas."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

_QUOTES = re.compile(r"""«[^»]+»|“[^”]+”|‘[^’]+’|"[^"]+"|(?<!\w)'[^']+'(?!\w)""")
_EN = re.compile(
    r"\b(?:i(?:'m|'ve)?|my|please|the learner|the student|he|she|they|an exercise|"
    r"when writing|wants|explained|confuses|mixes up|this is|the message|the information|"
    r"listening comprehension|reading comprehension|goodbye|bye|thank you|thanks|"
    r"i've|i'd|i'll|even if|from now on|starting on|this (?:records|updates|changes)|"
    r"the interaction|the request|the user|confusion (?:between|in)|word order|in (?:english|spanish)|"
    r"could you|let's|instead of|out of (?:every )?\w+ (?:times|attempts)|catch you later|"
    r"a farewell|no durable learning fact)\b"
)
_ES = re.compile(
    r"\b(?:quiero|confundo|suelo|prefiero|explícame|terminé|me despido|"
    r"la persona|el alumno|la alumna|la propuesta|prefiere|quiere|confunde|"
    r"es una?|es solo|registra|actualiza|describe una|explica|completó|terminó|"
    r"preferencia de|comprensión (?:lectora|auditiva)|errores de|una dificultad|"
    r"información educativa|un saludo|adiós|gracias|buenas noches|hasta luego|"
    r"me (?:cuesta|equivoco|lío|gustaría|confundo)|completé|acabé|hice|practiqué|"
    r"por favor|a partir (?:de|del)|aunque|incluso si|corrígeme|cambia (?:el|al)|"
    r"la interacción|la petición|el mensaje|en (?:inglés|español)|"
    r"aprendí|estudié|repasé|digo|por mi parte|nada más|que (?:te )?vaya bien|"
    r"me (?:pasa|sale|ocurre|despido)|tengo que|en vez de|en lugar de|de cada \w+ veces|"
    r"lo dejamos|un abrazo|nos vemos|hasta pronto|se me va|al indicar|se equivoca)\b"
)
_STUDIED_EN = re.compile(
    r"\b(aprendí a distinguir|estudié|repasé|confundo|practiqué) "
    r"(?:word order|he|she|they|my|please|i)(?: (?:y|con) (?:he|she|they|my|please|i))?\b"
)


def narrative_language(text: str | None) -> str | None:
    """Identifica indicios gramaticales. Las citas o una señal ambigua no deciden."""
    if _ES_FAREWELL.fullmatch(" ".join((text or "").split())) and not _EN.search(text.casefold()):
        return "es"
    prose = _QUOTES.sub(" ", text or "").replace("’", "'").casefold()
    prose = _STUDIED_EN.sub(r"\1", prose)
    en, es = bool(_EN.search(prose)), bool(_ES.search(prose))
    if en == es:
        return None
    return "en" if en else "es"


def neutral_subject(message: str, content: str) -> str:
    """No deducir género de una declaración en primera persona."""
    prose = _QUOTES.sub(" ", message)
    if not re.search(r"\bi\b", prose, re.I) or re.search(r"\b(?:he|she|him|her|his)\b", prose, re.I):
        return content
    return re.sub(
        r"^(?:he|she) (?=(?:(?:now|only|almost|always|usually|sometimes|often) )*"
        r"(?:confuses|mixes up|struggles|prefers|wants|completed|finished|scored)\b)",
        "The learner ", content, count=1, flags=re.I,
    )


def clarify_study_topic(message: str, topic: str) -> str:
    """Delimita términos citados cuando el segundo se repite como preposición."""
    pair = re.fullmatch(r"([a-z]+) and (for|in|on|to|with|by) \2 (.+)", topic, re.I)
    if pair:
        quoted = {s[1:-1].casefold() for s in _QUOTES.findall(message)}
        if {pair[1].casefold(), pair[2].casefold()} <= quoted:
            result = f"“{pair[1]}” and “{pair[2]}” {pair[2]} {pair[3]}"
            if len(result) <= 120:
                return result
    return topic


# La justificación local describe la operación validada. La propuesta original
# conserva la justificación del proveedor en la evaluación de respuestas sintéticas.
_REASONS = {
    "en": {
        "discard": "The message contains no lasting learning information to save.",
        "update": "The information belongs to an existing memory of the same type.",
        "progress": "The learner reports information relevant to tracking their progress.",
        "episodic": "This learning event can guide future practice.",
        "preference": "The learner states a preference for future lessons.",
        "semantic": "The topic can guide future lessons.",
    },
    "es": {
        "discard": "El mensaje no aporta información educativa duradera.",
        "update": "La información corresponde a una memoria existente del mismo tipo.",
        "progress": "La persona aporta información útil para seguir su progreso.",
        "episodic": "Esta actividad permite orientar futuras prácticas.",
        "preference": "La persona expresa una preferencia para las próximas clases.",
        "semantic": "El tema permite orientar futuras clases.",
    },
}


_ES_SUBJECT = re.compile(
    r"\b(?:el (?:aprendiz|alumno|estudiante|usuario)|la (?:aprendiz|alumna|estudiante|usuaria)|él|ella)\b",
    re.I,
)
_ES_REASON_START = re.compile(
    "^" + _ES_SUBJECT.pattern
    + r"(?=\s+(?:cambia|actualiza|prefiere|quiere|pide|solicita|indica|expresa|describe|"
    r"comunica|menciona|informa|señala|aporta|terminó|completó|acabó|confunde|se despide)\b)",
    re.I,
)
_ES_FAREWELL = re.compile(
    r"(?:(?:(?:cierro el chat|me voy|me marcho|te dejo)(?:, que [a-záéíóúüñ ]+)?|"
    r"hasta aquí (?:la charla|la conversación|la sesión)(?: de hoy)?|eso es todo por hoy)[.,!] )?"
    r"¡?(?:hasta (?:otra|la próxima|mañana|luego|pronto)|adiós|nos vemos|"
    r"que (?:tengas|tenga|tengáis) (?:un )?(?:buen día|buena tarde|buena noche|buen fin de semana))[.!]*",
    re.I,
)


def localized_reason(message: str, reason: str, action: str, kind: str | None) -> str:
    source, output = narrative_language(message), narrative_language(reason)
    # Una fórmula de cierre completa solo sirve para localizar un descarte.
    if _ES_FAREWELL.fullmatch(" ".join(message.split())):
        if action != "discard" or source != "es" or _QUOTES.search(reason):
            return reason
        if re.search(r"(?:^|\bis (?:just |only |simply )?)a farewell\b", reason, re.I):
            return "Es una despedida sin información educativa duradera."
        if output == "en":
            return _REASONS["es"]["discard"]
    if source == "es" and re.search(r"\b(?:feedback|learner)\b", _QUOTES.sub("", reason), re.I):
        return _REASONS[source][kind if action == "create" else action]
    if source == "es" and output != "en" and not _ES_SUBJECT.search(_QUOTES.sub(" ", message)):
        # Conservar los detalles y citas del motivo, y cualquier sujeto explícito del mensaje.
        return _ES_REASON_START.sub("La persona", reason, count=1)
    if not source or not output or source == output:
        return reason
    return _REASONS[source][kind if action == "create" else action]


_MONTHS = (
    "january february march april may june july august september october november december".split(),
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(),
)
_REQUESTS = (
    re.compile(
        r"(?:from|starting on) (?P<day>\d{1,2}) (?P<month>[a-z]+) (?P<year>\d{4}),? "
        r"(?:please )?explain my (?P<skill>listening|reading) comprehension (?:mistakes|errors) "
        r"(?:only|exclusively) in (?P<language>english|spanish)"
        r"(?:,? even if i (?:answer|respond) in (?P<other>english|spanish))?[.!]?"
    ),
    re.compile(
        r"(?:desde el|a partir del) (?P<day>\d{1,2}) de (?P<month>[a-z]+) de (?P<year>\d{4}),? "
        r"explícame (?:los|mis) errores de comprensión (?P<skill>auditiva|lectora) "
        r"(?:solo|sólo|únicamente) en (?P<language>inglés|español)"
        r"(?:,? (?:aunque|incluso si) responda en (?P<other>inglés|español))?[.!]?"
    ),
)
# Solo las preferencias simples sobre la misma habilidad son destinos
# intercambiables. Un recuerdo que también limita el ritmo o estilo se conserva.
_PREVIOUS = (
    re.compile(
        r"(?:from \d{1,2} [a-z]+ \d{4}, )?(?:(?:the learner )?(?:wants|prefers) )?"
        r"(?P<skill>listening|reading) comprehension (?:mistakes|errors) explained "
        r"(?:only )?in (?:english|spanish)(?:, even if they answer in (?:english|spanish))?\.?"
    ),
    re.compile(
        r"(?:desde el \d{1,2} de [a-z]+ de \d{4}, )?(?:prefiere|quiere) (?:que )?"
        r"(?:(?:las )?explicaciones de |(?:los |sus ))errores de comprensión "
        r"(?P<skill>auditiva|lectora) (?:(?:se expliquen|sean) )?(?:solo )?en (?:inglés|español)"
        r"(?:, (?:aunque|incluso si) responda en (?:inglés|español))?\.?"
    ),
)
_SKILLS = {"listening": "auditiva", "reading": "lectora"}


@dataclass(frozen=True)
class ExplanationPreference:
    skill: str
    content: str
    topic: str

    def matches(self, previous: str) -> bool:
        normalized = " ".join(previous.casefold().split())
        for pattern in _PREVIOUS:
            found = pattern.fullmatch(normalized)
            if found:
                return found["skill"] in (self.skill, _SKILLS[self.skill])
        return False


def explanation_preference(message: str) -> ExplanationPreference | None:
    """Solo acepta una petición completa, sin cláusulas libres ni fechas inventadas."""
    source = " ".join(message.casefold().split())
    for i, pattern in enumerate(_REQUESTS):
        match = pattern.fullmatch(source)
        if not match:
            continue
        try:
            month = _MONTHS[i].index(match["month"]) + 1
            date(int(match["year"]), month, int(match["day"]))
        except ValueError:
            return None
        skill, language, other = match["skill"], match["language"], match["other"]
        if i == 0:
            when = f"{match['day']} {match['month'].title()} {match['year']}"
            topic = f"Language for {skill} comprehension feedback"
            content = (f"From {when}, the learner wants {skill} comprehension mistakes "
                       f"explained only in {language.title()}")
            if other:
                content += f", even if they answer in {other.title()}"
        else:
            when = f"{match['day']} de {match['month']} de {match['year']}"
            topic = f"Idioma de las explicaciones de comprensión {skill}"
            content = (f"Desde el {when}, quiere que los errores de comprensión {skill} "
                       f"se expliquen solo en {language}")
            if other:
                content += f", aunque responda en {other}"
            skill = "listening" if skill == "auditiva" else "reading"
        return ExplanationPreference(skill, content + ".", topic)
    return None
