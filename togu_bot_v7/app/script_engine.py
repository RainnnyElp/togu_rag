from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_FACTS_PATH = PROJECT_ROOT / "build" / "script_facts.json"


def _load_script_facts() -> dict:
    if not SCRIPT_FACTS_PATH.exists():
        return {}
    try:
        return json.loads(SCRIPT_FACTS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _source_card(url: str, title: str, snippet: str) -> dict:
    return {
        "title": title,
        "url": url,
        "score": 1.0,
        "source_type": "script",
        "snippet": snippet,
        "doc_id": None,
        "version_label": None,
    }


def _ready(answer: str, sources: list[dict] | None = None) -> dict:
    return {
        "status": "ready",
        "answer": answer,
        "sources": sources or [],
        "matches": [],
    }


def _fallback_to_rag(answer: str) -> dict:
    return {
        "status": "fallback_to_rag",
        "answer": answer,
        "sources": [],
        "matches": [],
    }


def _render_contacts(data: list[dict]) -> dict:
    rows = [row for row in data if (row.get("status") or "active") == "active"]
    if not rows:
        return _fallback_to_rag("В структурированном справочнике пока нет подтверждённых контактов. Ищу в базе знаний ТОГУ.")

    lines: list[str] = ["Вот контакты из подтверждённого справочника:"]
    sources: list[dict] = []
    for row in rows[:5]:
        unit = (row.get("unit") or "Подразделение").strip()
        role = (row.get("role") or "").strip()
        phone = (row.get("phone") or "").strip()
        email = (row.get("email") or "").strip()
        hours = (row.get("hours") or "").strip()
        address = (row.get("address") or "").strip()
        src = (row.get("source_url") or "").strip()

        parts = [unit]
        if role:
            parts.append(role)
        if phone:
            parts.append(f"тел.: {phone}")
        if email:
            parts.append(f"email: {email}")
        if hours:
            parts.append(f"часы: {hours}")
        if address:
            parts.append(f"адрес: {address}")
        lines.append("- " + "; ".join(parts))

        if src:
            sources.append(_source_card(src, unit, "Официальный источник для контактов."))

    return _ready("\n".join(lines), sources)


def _render_dorm_faq(data: list[dict]) -> dict:
    rows = [row for row in data if (row.get("status") or "active") == "active"]
    if not rows:
        return _fallback_to_rag("В структурированном FAQ пока нет подтверждённой информации по общежитию. Ищу в базе знаний ТОГУ.")

    top = rows[:3]
    lines = ["Вот краткая подтверждённая выжимка по общежитию:"]
    sources = []
    for item in top:
        q = (item.get("question") or "").strip()
        a = (item.get("answer") or "").strip()
        src = (item.get("source_url") or "").strip()
        if q and a:
            lines.append(f"- {q}: {a}")
        elif a:
            lines.append(f"- {a}")
        if src:
            sources.append(_source_card(src, "Общежитие ТОГУ", "Официальный источник по общежитию."))
    return _ready("\n".join(lines), sources)


def run_script(intent: str) -> dict:
    facts = _load_script_facts()

    if intent == "help":
        return _ready(
            "Я помогаю по вопросам ТОГУ: документы, направления, стоимость, общежитие и контакты. "
            "Показываю только подтверждённые данные из базы знаний и официальных источников."
        )

    if intent == "contacts":
        return _render_contacts(facts.get("contacts", []))

    if intent == "dorm":
        return _render_dorm_faq(facts.get("dorm_faq", []))

    if intent == "buildings":
        return _fallback_to_rag("Ищу официальный источник по корпусам ТОГУ.")

    if intent == "schedule":
        return _ready("Расписание пока не подключено как отдельная интеграция. Нужен официальный источник или сервис расписания.")

    if intent == "teachers":
        return _ready("Поиск преподавателей пока не подключён как отдельный справочник. Нужен официальный источник или интеграция.")

    return _ready("Команда распознана, но обработчик для неё пока не реализован.")
