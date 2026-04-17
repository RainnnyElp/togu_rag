from __future__ import annotations

import re

from .contracts import Route, RouteDecision
from .policies import (
    detect_user_profile,
    is_out_of_scope,
    is_profile_request,
    is_prompt_injection,
    is_short_ambiguous,
    is_togu_topic,
    normalize,
    quick_replies_for_profile,
)

SCRIPT_PATTERNS: dict[str, list[str]] = {
    "help": [r"^/help\b", r"^помощь$", r"^что ты умеешь$", r"^что умеешь$"],
    "contacts": [
        r"^/contacts\b",
        r"^контакты$",
        r"контакты приемной комиссии",
        r"телефон.*приемн",
        r"номер.*приемн",
        r"как связаться.*приемн",
        r"приемн(ая|ой) комисси",
    ],
    "buildings": [r"^/buildings\b", r"^корпуса?$", r"^адреса корпусов?$"],
    "dorm": [r"^/dorm\b", r"^общежитие$", r"общежити"],
    "schedule": [r"^/schedule\b", r"^расписание$", r"расписание занятий"],
    "teachers": [r"^/teachers\b", r"^преподаватели$", r"поиск преподавателя"],
}


def detect_script_intent(text: str) -> str | None:
    for intent, patterns in SCRIPT_PATTERNS.items():
        if any(re.search(pattern, text) for pattern in patterns):
            return intent
    return None


def decide_route(text: str, history: list[str] | None = None) -> RouteDecision:
    norm = normalize(text)
    history_text = normalize(" ".join(history or []))
    profile, profile_reason = detect_user_profile(" ".join([norm, history_text]).strip())

    quick_replies = quick_replies_for_profile(profile)

    if not norm:
        return RouteDecision(
            route=Route.CLARIFY,
            reason="empty_question",
            user_profile=profile,
            profile_reason=profile_reason,
            quick_replies=quick_replies,
        )

    if is_prompt_injection(norm):
        return RouteDecision(
            route=Route.OUT_OF_SCOPE,
            reason="prompt_injection",
            user_profile=profile,
            profile_reason=profile_reason,
            quick_replies=quick_replies,
        )

    intent = detect_script_intent(norm)
    if intent:
        return RouteDecision(
            route=Route.SCRIPT,
            intent=intent,
            reason="script_rule",
            user_profile=profile,
            profile_reason=profile_reason,
            quick_replies=quick_replies,
        )

    if is_profile_request(norm):
        return RouteDecision(
            route=Route.RAG_TOGU,
            reason="profile_guidance_request",
            user_profile=profile,
            profile_reason=profile_reason,
            quick_replies=quick_replies,
        )

    if is_togu_topic(norm):
        return RouteDecision(
            route=Route.RAG_TOGU,
            reason="togu_topic",
            user_profile=profile,
            profile_reason=profile_reason,
            quick_replies=quick_replies,
        )

    if is_out_of_scope(norm):
        return RouteDecision(
            route=Route.OUT_OF_SCOPE,
            reason="non_university_topic",
            user_profile=profile,
            profile_reason=profile_reason,
            quick_replies=quick_replies,
        )


    if is_short_ambiguous(norm):
        return RouteDecision(
            route=Route.CLARIFY,
            reason="too_short_or_ambiguous",
            user_profile=profile,
            profile_reason=profile_reason,
            quick_replies=quick_replies,
        )

    return RouteDecision(
        route=Route.OUT_OF_SCOPE,
        reason="non_university_topic",
        user_profile=profile,
        profile_reason=profile_reason,
        quick_replies=quick_replies,
    )
