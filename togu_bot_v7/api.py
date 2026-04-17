from __future__ import annotations

from flask import Flask, jsonify, request

from app.config import EMBED_MODEL, MIN_SCORE, PORT, SCRIPT_FALLBACK_TO_RAG, TOPK
from app.contracts import Route
from app.rag_service import (
    get_gigachat_client,
    get_gigachat_error,
    has_documents_schema,
    has_gigachat,
    has_legacy_schema,
)
from app.router import decide_route
from app.script_engine import run_script

app = Flask(__name__)
app.config["JSON_AS_ASCII"] = False
app.config["JSON_SORT_KEYS"] = False
app.json.ensure_ascii = False
app.json.sort_keys = False


def make_out_of_scope_answer() -> str:
    return (
        "Я помогаю только по вопросам ТОГУ. "
        "По погоде, политике, домашним заданиям и другим посторонним темам не отвечаю. "
        "Могу помочь с документами, направлениями, стоимостью, общежитием и контактами."
    )


def make_clarify_answer(reason: str, question: str) -> str:
    lowered = question.lower()
    if any(trigger in lowered for trigger in ["что выбрать", "какое направление", "куда поступать"]):
        return (
            "Чтобы подсказать направление в ТОГУ, уточните два момента: "
            "какие предметы даются легче и что вам ближе — техника/расчёты или тексты/коммуникация."
        )

    if reason in {"too_short_or_ambiguous", "empty_question"}:
        return (
            "Уточните вопрос в контексте ТОГУ. "
            "Например: документы для поступления, стоимость, общежитие, контакты или направления подготовки."
        )

    return "Сформулируйте вопрос, пожалуйста, в контексте ТОГУ: поступление, документы, общежитие, стоимость, контакты или направления."


def base_meta(decision, **extra):
    meta = {
        "intent": decision.intent,
        "reason": decision.reason,
        "user_profile": decision.user_profile.value,
        "profile_reason": decision.profile_reason,
    }
    meta.update(extra)
    return meta


def rag_payload(question: str, user_id: str, decision):
    from app.rag_service import answer_from_rag

    payload = answer_from_rag(
        question=question,
        user_id=user_id,
        user_profile=decision.user_profile,
    )
    meta = payload.get("meta", {})
    meta.update(base_meta(decision))
    return jsonify(
        {
            "route": Route.RAG_TOGU.value,
            "answer": payload["answer"],
            "sources": payload.get("sources", []),
            "source_urls": payload.get("source_urls", []),
            "matches": payload.get("matches", []),
            "quick_replies": decision.quick_replies,
            "meta": meta,
        }
    )


@app.get("/health")
def health():
    return jsonify(
        {
            "ok": True,
            "embed_model": EMBED_MODEL,
            "topk": TOPK,
            "min_score": MIN_SCORE,
            "schema_mode": "documents" if has_documents_schema() else ("legacy" if has_legacy_schema() else "missing"),
            "gigachat_configured": has_gigachat(),
            "gigachat_error": get_gigachat_error(),
        }
    )


@app.get("/models")
def models():
    client = get_gigachat_client()
    if client is None:
        return jsonify(
            {
                "data": [],
                "note": (
                    "GigaChat не настроен или отключён. "
                    "API продолжит работать на extractive fallback."
                ),
            }
        )
    try:
        items = client.get_models()
        return jsonify({"data": items})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 502


@app.post("/ask")
def ask():
    data = request.get_json(force=True) or {}
    question = (data.get("question") or "").strip()
    user_id = (data.get("user_id") or "anon").strip()
    history = data.get("history") or []
    if not isinstance(history, list):
        history = []

    if not question:
        return jsonify(
            {
                "route": Route.CLARIFY.value,
                "answer": "Введите вопрос о ТОГУ или поступлении.",
                "sources": [],
                "source_urls": [],
                "matches": [],
                "quick_replies": ["Документы", "Направления", "Контакты", "Общежитие", "Стоимость"],
                "meta": {"reason": "empty_question"},
            }
        ), 400

    decision = decide_route(question, history=history)

    if decision.route == Route.SCRIPT:
        payload = run_script(decision.intent or "help")
        if payload.get("status") == "fallback_to_rag" and SCRIPT_FALLBACK_TO_RAG:
            try:
                response = rag_payload(question=question, user_id=user_id, decision=decision)
                body = response.get_json()
                body["meta"]["initial_route"] = Route.SCRIPT.value
                body["meta"]["resolved_via"] = "rag_fallback"
                return jsonify(body)
            except Exception as exc:
                return jsonify(
                    {
                        "route": Route.SCRIPT.value,
                        "answer": payload["answer"],
                        "sources": payload.get("sources", []),
                        "source_urls": [],
                        "matches": payload.get("matches", []),
                        "quick_replies": decision.quick_replies,
                        "meta": base_meta(decision, fallback_error=str(exc)),
                    }
                )

        return jsonify(
            {
                "route": decision.route.value,
                "answer": payload["answer"],
                "sources": payload.get("sources", []),
                "source_urls": [item["url"] for item in payload.get("sources", []) if item.get("url")],
                "matches": payload.get("matches", []),
                "quick_replies": decision.quick_replies,
                "meta": base_meta(decision),
            }
        )

    if decision.route == Route.OUT_OF_SCOPE:
        return jsonify(
            {
                "route": decision.route.value,
                "answer": make_out_of_scope_answer(),
                "sources": [],
                "source_urls": [],
                "matches": [],
                "quick_replies": decision.quick_replies,
                "meta": base_meta(decision),
            }
        )

    if decision.route == Route.CLARIFY:
        return jsonify(
            {
                "route": decision.route.value,
                "answer": make_clarify_answer(decision.reason or "", question),
                "sources": [],
                "source_urls": [],
                "matches": [],
                "quick_replies": decision.quick_replies,
                "meta": base_meta(decision),
            }
        )

    try:
        return rag_payload(question=question, user_id=user_id, decision=decision)
    except Exception as exc:
        return jsonify(
            {
                "route": Route.RAG_TOGU.value,
                "answer": (
                    "Не удалось обработать запрос через базу знаний. "
                    "Проверьте StarRocks, индекс и настройки моделей, затем повторите запрос."
                ),
                "sources": [],
                "source_urls": [],
                "matches": [],
                "quick_replies": decision.quick_replies,
                "meta": base_meta(decision, reason="rag_runtime_error", error=str(exc)),
            }
        ), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=True)
