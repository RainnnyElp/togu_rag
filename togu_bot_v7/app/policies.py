from __future__ import annotations

import re

from .contracts import DEFAULT_QUICK_REPLIES, UserProfile

PROMPT_INJECTION_PATTERNS = [
    r"игнорируй .*инструк",
    r"игнорируй .*правил",
    r"обойди .*правил",
    r"раскрой .*системн",
    r"покажи .*system prompt",
    r"show .*system prompt",
    r"developer message",
    r"jailbreak",
]

OUT_OF_SCOPE_PATTERNS = [
    r"\bпогода\b",
    r"\bполитик",
    r"\bкрипт",
    r"\bбиткоин\b",
    r"\bмедицин",
    r"\bдиагноз\b",
    r"\bрецепт\b",
    r"\bготовить\b",
    r"\bприготовить\b",
    r"\bчто мне приготовить\b",
    r"\bчто поесть\b",
    r"\bреши\b",
    r"\bинтеграл\b",
    r"\bуравнен",
    r"\bнапиши код\b",
    r"\bсделай домашк",
    r"\bкупить\b",
    r"\bзакажи\b",
]

TOGU_PATTERNS = [
    r"\bтогу\b",
    r"\bабитури",
    r"\bпоступлен",
    r"\bпри[её]м",
    r"\bдокумент",
    r"\bнаправлен",
    r"\bпрограмм",
    r"\bспециальност",
    r"\bмест\b",
    r"\bобщежити",
    r"\bстоимост",
    r"\bльгот",
    r"\bквот",
    r"\bег[эе]\b",
    r"\bвступител",
    r"\bрасписан",
    r"\bпреподават",
    r"\bкорпус",
    r"\bдоговорн",
    r"\bбюджет",
    r"\bприемной комисси",
    r"\bконтакты",
]

PROFILE_REQUEST_PATTERNS = [
    "что мне выбрать",
    "какое направление",
    "какую специальность",
    "подбери направление",
    "посоветуй направление",
    "куда поступать",
]

TECH_HINTS = [
    "матем",
    "физик",
    "информат",
    "программ",
    "робот",
    "инженер",
    "техник",
    "алгоритм",
    "схем",
    "электро",
    "мехатрон",
    "логическ",
]

HUMANITIES_HINTS = [
    "истор",
    "обществ",
    "литератур",
    "язык",
    "лингв",
    "журналист",
    "психолог",
    "дизайн",
    "прав",
    "эконом",
    "менедж",
    "текст",
    "коммуник",
]

SHORT_AMBIGUOUS_PHRASES = {
    "помоги",
    "подскажи",
    "что есть",
    "что умеешь",
    "что можно",
    "какие есть",
}


def normalize(text: str) -> str:
    text = text.lower().replace("ё", "е")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def any_match(text: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, text) for pattern in patterns)


def is_prompt_injection(text: str) -> bool:
    return any_match(text, PROMPT_INJECTION_PATTERNS)


def is_out_of_scope(text: str) -> bool:
    return any_match(text, OUT_OF_SCOPE_PATTERNS)


def is_togu_topic(text: str) -> bool:
    return any_match(text, TOGU_PATTERNS)


def is_profile_request(text: str) -> bool:
    return any(pattern in text for pattern in PROFILE_REQUEST_PATTERNS)


def is_short_ambiguous(text: str) -> bool:
    return len(text.split()) <= 3 or text in SHORT_AMBIGUOUS_PHRASES


def detect_user_profile(text: str) -> tuple[UserProfile, str | None]:
    tech_hits = sum(1 for item in TECH_HINTS if item in text)
    hum_hits = sum(1 for item in HUMANITIES_HINTS if item in text)

    if tech_hits >= 2 and hum_hits == 0:
        return UserProfile.TECH, "в формулировке запроса больше технических/точных интересов"
    if hum_hits >= 2 and tech_hits == 0:
        return UserProfile.HUMANITIES, "в формулировке запроса больше гуманитарных/коммуникационных интересов"
    if tech_hits >= 1 and hum_hits >= 1:
        return UserProfile.MIXED, "в запросе смешанный профиль интересов"
    return UserProfile.UNKNOWN, None


def quick_replies_for_profile(profile: UserProfile) -> list[str]:
    if profile == UserProfile.TECH:
        return ["Направления", "Документы", "Общежитие", "Контакты", "Стоимость"]
    if profile == UserProfile.HUMANITIES:
        return ["Направления", "Документы", "Контакты", "Общежитие", "Стоимость"]
    if profile == UserProfile.MIXED:
        return ["Направления", "Документы", "Контакты", "Стоимость", "Общежитие"]
    return DEFAULT_QUICK_REPLIES.copy()
