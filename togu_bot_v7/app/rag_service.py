from __future__ import annotations

import html
import json
import re
from datetime import datetime
from typing import Iterable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import pymysql
import requests

from gigachat_client import GigaChatAPIError, GigaChatClient
from .config import (
    ANSWER_MAX_CHARS,
    CONTEXT_SOURCE_LIMIT,
    EFSEARCH,
    EMBED_MODEL,
    LLM_ENABLED,
    MAX_CONTEXT_CHARS,
    MIN_SCORE,
    OLLAMA_BASE,
    REQUEST_TIMEOUT,
    SNIPPET_MAX_CHARS,
    SR_DB,
    SR_HOST,
    SR_PASS,
    SR_PORT,
    SR_USER,
    TOPK,
)
from .contracts import RetrievedChunk, SourceCard, UserProfile

_CURRENT_YEAR = datetime.utcnow().year
_ANN_CANDIDATES = max(TOPK * 6, 32)

_STOPWORDS = {
    "и", "в", "во", "на", "с", "со", "по", "для", "что", "как", "какие", "какой",
    "какая", "какое", "нужны", "нужно", "про", "от", "до", "из", "у", "к", "о",
    "об", "это", "ли", "или", "а", "но", "мне", "я", "вы", "мы", "где", "когда",
    "можно", "есть", "если", "при", "под", "над", "то", "тогу", "подскажите",
    "скажите", "нужен", "нужна", "нужен", "хочу", "хотел", "хотела", "пожалуйста",
}

_MENU_PHRASES = {
    "сведения об образовательной организации",
    "общие сведения",
    "сведения о доходах",
    "структура",
    "институты",
    "наука в университете",
    "международное сотрудничество",
    "публикации",
    "библиотека",
    "политика тогу в отношении обработки персональных данных",
    "расписание занятий",
    "абитуриенту",
    "студенту",
    "выпускнику",
    "кабинет сотрудника",
    "пресс центр",
    "музей тогу",
    "архив",
    "автогородок",
    "бассейн",
    "спорт",
    "внеучебная работа",
    "профсоюзная организация",
    "видеотрансляции",
    "о портале",
    "карта сайта",
    "версия для слабовидящих",
}

_NOISE_SUBSTRINGS = {
    "версия для слабовидящих",
    "поделиться",
    "наверх",
    "главная",
    "карта сайта",
    "вконтакте",
    "telegram",
    "rutube",
    "youtube",
    "подписаться",
    "меню",
    "cookies",
    "cookie",
}

_DOCUMENT_HINTS = {
    "документ", "документы", "заявление", "паспорт", "снилс", "аттестат", "диплом",
    "согласие", "фото", "фотография", "перечень", "поступление", "прием", "приемная",
}

_CONTACT_HINTS = {
    "контакт", "контакты", "телефон", "номер", "почта", "email", "e mail", "приемная",
    "комиссия", "комиссии", "приемная комиссия", "обратиться", "кабинет", "аудитория",
}

_COST_HINTS = {"стоимость", "платно", "цена", "обучение", "договор", "оплата"}
_DORM_HINTS = {"общежит", "засел", "проживание", "комната"}
_PROGRAM_HINTS = {"направлен", "программа", "специальност", "бакалавриат", "магистратура"}
_DEADLINE_HINTS = {"срок", "дата", "когда", "до какого", "прием документов", "окончание приема"}

_gigachat_client: GigaChatClient | None = None
_gigachat_init_error: str | None = None


def sr_conn():
    return pymysql.connect(
        host=SR_HOST,
        port=SR_PORT,
        user=SR_USER,
        password=SR_PASS,
        database=SR_DB,
        autocommit=True,
        charset="utf8mb4",
    )


def get_gigachat_client() -> GigaChatClient | None:
    global _gigachat_client, _gigachat_init_error

    if not LLM_ENABLED:
        return None
    if _gigachat_client is not None:
        return _gigachat_client
    if _gigachat_init_error is not None:
        return None

    try:
        _gigachat_client = GigaChatClient.from_env()
        return _gigachat_client
    except Exception as exc:  # pragma: no cover - configuration dependent
        _gigachat_init_error = str(exc)
        return None


def has_gigachat() -> bool:
    return get_gigachat_client() is not None


def get_gigachat_error() -> str | None:
    get_gigachat_client()
    return _gigachat_init_error


def get_embedding(text: str) -> list[float]:
    response = requests.post(
        f"{OLLAMA_BASE}/api/embed",
        json={"model": EMBED_MODEL, "input": text},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    return payload["embeddings"][0]


def clean_text(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _normalize_text(text: str) -> str:
    text = clean_text(text).lower().replace("ё", "е")
    text = text.replace("коммис", "комис")
    text = text.replace("приём", "прием")
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"[^a-zа-я0-9@+.:\-\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _stem(token: str) -> str:
    if len(token) <= 4:
        return token
    for suffix in [
        "иями", "ями", "ами", "иями", "ения", "ение", "ового", "евого", "ского", "скому",
        "овому", "евому", "иями", "иях", "ями", "ами", "ого", "его", "ому", "ему",
        "ыми", "ими", "ыми", "ией", "ией", "иях", "иях", "иям", "ия", "ья", "ье",
        "ий", "ый", "ой", "ая", "яя", "ое", "ее", "ые", "ие", "ам", "ям", "ах", "ях",
        "ов", "ев", "ом", "ем", "ую", "юю", "ть", "ти", "ия", "ии", "иям", "ием",
        "ка", "ки", "ке", "ку", "ой", "ый", "ий", "ых", "их",
    ]:
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            return token[: -len(suffix)]
    return token


def tokenize_keywords(question: str) -> list[str]:
    tokens = re.findall(r"[а-яa-z0-9]{3,}", _normalize_text(question))
    result: list[str] = []
    for token in tokens:
        if token in _STOPWORDS:
            continue
        stem = _stem(token)
        if stem and stem not in _STOPWORDS:
            result.append(stem)
    return result


def dedupe_preserve_order(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item and item not in seen:
            result.append(item)
            seen.add(item)
    return result


def table_exists(table_name: str) -> bool:
    conn = sr_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(f"SHOW TABLES LIKE '{table_name}'")
            return cur.fetchone() is not None
    finally:
        conn.close()


def get_table_columns(table_name: str) -> set[str]:
    if not table_exists(table_name):
        return set()
    conn = sr_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(f"SHOW COLUMNS FROM {table_name}")
            rows = cur.fetchall()
            return {str(row[0]) for row in rows}
    finally:
        conn.close()


def has_documents_schema() -> bool:
    return table_exists("togu_document") and table_exists("togu_chunk")


def has_legacy_schema() -> bool:
    return table_exists("togu_knowledge")


def _query_vector_literal(query_embedding: list[float]) -> str:
    return "[" + ",".join(f"{float(x)}" for x in query_embedding) + "]"


def _canonicalize_url_for_display(url: str) -> str:
    if not url:
        return url
    parts = urlsplit(url)
    filtered_qs = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        if key.lower().startswith("utm_"):
            continue
        if key.lower() in {"special", "print", "mode"}:
            continue
        filtered_qs.append((key, value))
    query = urlencode(filtered_qs, doseq=True)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


def search_knowledge(query_embedding: list[float], topk: int, efsearch: int = EFSEARCH) -> list[RetrievedChunk]:
    qv = _query_vector_literal(query_embedding)

    if not has_documents_schema() and not has_legacy_schema():
        return []

    if has_documents_schema():
        sql = f"""
        SELECT /*+ SET_VAR(ann_params='{{efsearch={efsearch}}}') */
               c.doc_id,
               COALESCE(c.url, d.source_url, '') AS url,
               COALESCE(c.title, d.title, '') AS title,
               c.content,
               c.source_type,
               c.section_path,
               c.page_start,
               c.page_end,
               d.version_label,
               d.status,
               d.review_state,
               c.chunk_hash,
               approx_cosine_similarity(c.embedding, {qv}) AS score
        FROM togu_chunk c
        LEFT JOIN togu_document d ON d.doc_id = c.doc_id
        WHERE (d.status = 'active' OR d.status IS NULL)
          AND (d.review_state IN ('reviewed', 'approved') OR d.review_state IS NULL)
        ORDER BY approx_cosine_similarity(c.embedding, {qv}) DESC
        LIMIT {topk}
        """
        conn = sr_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql)
                rows = cur.fetchall()
        finally:
            conn.close()

        result: list[RetrievedChunk] = []
        for row in rows:
            (
                doc_id,
                url,
                title,
                content,
                source_type,
                section_path,
                page_start,
                page_end,
                version_label,
                status,
                review_state,
                chunk_hash,
                score,
            ) = row
            result.append(
                RetrievedChunk(
                    doc_id=doc_id,
                    url=_canonicalize_url_for_display(url or ""),
                    title=title or None,
                    content=content or "",
                    score=float(score or 0.0),
                    source_type=source_type or "html",
                    section_path=section_path or None,
                    page_start=page_start,
                    page_end=page_end,
                    version_label=version_label or None,
                    status=status or None,
                    review_state=review_state or None,
                    chunk_hash=chunk_hash or None,
                )
            )
        return result

    sql = f"""
    SELECT /*+ SET_VAR(ann_params='{{efsearch={efsearch}}}') */
           NULL AS doc_id,
           url,
           title,
           content,
           source_type,
           NULL AS section_path,
           NULL AS page_start,
           NULL AS page_end,
           NULL AS version_label,
           'active' AS status,
           'reviewed' AS review_state,
           chunk_hash,
           approx_cosine_similarity(embedding, {qv}) AS score
    FROM togu_knowledge
    ORDER BY approx_cosine_similarity(embedding, {qv}) DESC
    LIMIT {topk}
    """

    conn = sr_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
    finally:
        conn.close()

    result: list[RetrievedChunk] = []
    for row in rows:
        (
            doc_id,
            url,
            title,
            content,
            source_type,
            section_path,
            page_start,
            page_end,
            version_label,
            status,
            review_state,
            chunk_hash,
            score,
        ) = row
        result.append(
            RetrievedChunk(
                doc_id=doc_id,
                url=_canonicalize_url_for_display(url or ""),
                title=title or None,
                content=content or "",
                score=float(score or 0.0),
                source_type=source_type or "html",
                section_path=section_path or None,
                page_start=page_start,
                page_end=page_end,
                version_label=version_label or None,
                status=status or None,
                review_state=review_state or None,
                chunk_hash=chunk_hash or None,
            )
        )
    return result


def _intent_flags(question: str) -> dict[str, bool]:
    q = _normalize_text(question)
    flags = {
        "contacts": any(hint in q for hint in ["контакт", "телефон", "номер", "почт", "email", "e mail", "приемная комис", "комисси"]),
        "documents": any(hint in q for hint in ["документ", "перечень", "заявлен", "паспорт", "снилс", "аттест", "диплом", "поступлен"]),
        "cost": any(hint in q for hint in ["стоимост", "цена", "платн", "оплат", "договор"]),
        "dorm": any(hint in q for hint in ["общежит", "засел", "проживан"]),
        "programs": any(hint in q for hint in ["направлен", "программ", "специальност", "бакалавриат", "магистратур"]),
        "deadlines": any(hint in q for hint in ["срок", "дата", "когда", "до какого", "прием документов"]),
    }
    flags["current_sensitive"] = any(flags[key] for key in ["contacts", "documents", "cost", "deadlines"])
    return flags


def _text_token_set(text: str) -> set[str]:
    return set(tokenize_keywords(text))


def _keyword_hit_ratio(question_tokens: list[str], text: str) -> float:
    if not question_tokens:
        return 0.0
    text_tokens = _text_token_set(text)
    if not text_tokens:
        return 0.0
    hits = 0.0
    for token in question_tokens:
        if token in text_tokens:
            hits += 1.0
            continue
        if any(token in text_token or text_token in token for text_token in text_tokens):
            hits += 0.5
    return hits / max(len(question_tokens), 1)


def _count_menu_hits(text: str) -> int:
    norm = _normalize_text(text)
    return sum(1 for phrase in _MENU_PHRASES if phrase in norm)


def _looks_menu_like(text: str) -> bool:
    norm = _normalize_text(text)
    if not norm:
        return True
    if _count_menu_hits(norm) >= 3:
        return True
    if any(piece in norm for piece in [
        "сведения об образовательной организации общие сведения структура институты",
        "абитуриенту студенту выпускнику",
        "музей тогу архив автогородок бассейн спорт",
    ]):
        return True
    words = re.findall(r"[а-яa-z0-9]{2,}", norm)
    if len(words) > 12 and len(set(words)) / max(len(words), 1) < 0.35 and "." not in text and ":" not in text:
        return True
    return False


def _is_low_quality_chunk(text: str, title: str | None = None) -> bool:
    merged = clean_text(f"{title or ''} {text or ''}")
    if not merged or len(merged) < 80:
        return True
    if _looks_menu_like(merged):
        return True
    norm = _normalize_text(merged)
    if sum(1 for item in _NOISE_SUBSTRINGS if item in norm) >= 3:
        return True
    tokens = re.findall(r"[а-яa-z0-9]{2,}", norm)
    if len(tokens) >= 16 and len(set(tokens)) / len(tokens) < 0.28:
        return True
    return False


def _extract_years(text: str) -> list[int]:
    years = []
    for match in re.findall(r"(?:19|20)\d{2}", text or ""):
        try:
            years.append(int(match))
        except ValueError:
            continue
    return years


def _freshness_adjustment(question: str, row: RetrievedChunk) -> float:
    if not _intent_flags(question)["current_sensitive"]:
        return 0.0

    years = _extract_years(f"{row.title or ''} {row.url or ''}")
    if not years:
        return 0.02

    latest_year = max(years)
    if latest_year >= _CURRENT_YEAR:
        return 0.12
    if latest_year == _CURRENT_YEAR - 1:
        return 0.03
    if latest_year <= _CURRENT_YEAR - 2:
        return -0.28
    return 0.0


def _has_phone(text: str) -> bool:
    return bool(re.search(r"(?:\+7|8)\s*\(?\d{3,4}\)?[\s\-]*\d{2,3}[\s\-]*\d{2}[\s\-]*\d{2}", text))


def _has_email(text: str) -> bool:
    return bool(re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text))


def _has_contact_evidence(text: str) -> bool:
    norm = _normalize_text(text)
    return _has_phone(text) or _has_email(text) or any(hint in norm for hint in _CONTACT_HINTS)


def _has_document_evidence(text: str) -> bool:
    norm = _normalize_text(text)
    return sum(1 for hint in _DOCUMENT_HINTS if hint in norm) >= 2


def _has_cost_evidence(text: str) -> bool:
    norm = _normalize_text(text)
    return sum(1 for hint in _COST_HINTS if hint in norm) >= 1


def _has_dorm_evidence(text: str) -> bool:
    norm = _normalize_text(text)
    return sum(1 for hint in _DORM_HINTS if hint in norm) >= 1


def _has_program_evidence(text: str) -> bool:
    norm = _normalize_text(text)
    return sum(1 for hint in _PROGRAM_HINTS if hint in norm) >= 1


def rerank_rows(question: str, rows: list[RetrievedChunk]) -> list[RetrievedChunk]:
    question_tokens = tokenize_keywords(question)
    intents = _intent_flags(question)

    rescored: list[tuple[float, RetrievedChunk]] = []
    for row in rows:
        if row.score < MIN_SCORE or not row.content:
            continue

        title = row.title or ""
        content = clean_text(row.content)
        if not content:
            continue

        low_quality = _is_low_quality_chunk(content, title)
        evidence_text = f"{title} {content[:2000]}"
        title_overlap = _keyword_hit_ratio(question_tokens, title)
        body_overlap = _keyword_hit_ratio(question_tokens, content[:2500])

        score = float(row.score)
        score += 0.28 * title_overlap
        score += 0.18 * body_overlap
        score += _freshness_adjustment(question, row)

        if "special=" in (row.url or ""):
            score -= 0.12

        if low_quality:
            score -= 0.35

        if intents["contacts"]:
            score += 0.24 if _has_contact_evidence(evidence_text) else -0.15
        if intents["documents"]:
            score += 0.20 if _has_document_evidence(evidence_text) else -0.10
        if intents["cost"]:
            score += 0.16 if _has_cost_evidence(evidence_text) else -0.08
        if intents["dorm"]:
            score += 0.14 if _has_dorm_evidence(evidence_text) else -0.06
        if intents["programs"]:
            score += 0.14 if _has_program_evidence(evidence_text) else -0.06
        if intents["deadlines"]:
            score += 0.10 if any(word in _normalize_text(evidence_text) for word in ["срок", "дата", "заверш", "прием"]) else -0.05

        rescored.append((score, row))

    rescored.sort(key=lambda item: item[0], reverse=True)

    unique: list[RetrievedChunk] = []
    seen_keys: set[str] = set()
    for final_score, row in rescored:
        key = row.doc_id or row.url or row.chunk_hash or str(id(row))
        if key in seen_keys:
            continue
        seen_keys.add(key)
        if final_score < MIN_SCORE - 0.05:
            continue
        unique.append(row)
        if len(unique) >= max(TOPK, CONTEXT_SOURCE_LIMIT, 6):
            break
    return unique


def split_sentences(text: str) -> list[str]:
    text = clean_text(text)
    if not text:
        return []
    text = re.sub(r"\s*([;•\n])\s*", ". ", text)
    parts = re.split(r"(?<=[\.!?])\s+", text)
    return [part.strip(" -•") for part in parts if part.strip(" -•")]


def _is_noise_sentence(sentence: str) -> bool:
    raw = clean_text(sentence)
    low = _normalize_text(sentence)
    if len(low) < 18:
        return True
    first_token = raw.split(" ", 1)[0] if raw else ""
    if len(first_token) == 1 and len(raw) > 40:
        return True
    if _count_menu_hits(low) >= 2:
        return True
    if any(piece in low for piece in _NOISE_SUBSTRINGS):
        return True
    return False


def _sentence_score(sentence: str, question: str) -> int:
    keywords = tokenize_keywords(question)
    low = _normalize_text(sentence)
    if _is_noise_sentence(sentence):
        return -10
    hits = 0
    for key in keywords:
        if key in low:
            hits += 2
    score = hits
    intents = _intent_flags(question)
    if intents["contacts"] and (_has_phone(sentence) or _has_email(sentence)):
        score += 6
    if intents["contacts"] and any(h in low for h in ["приемная комиссия", "телефон", "контакты", "почта"]):
        score += 4
    if intents["documents"] and sum(1 for h in ["документ", "заявление", "паспорт", "снилс", "аттест", "диплом"] if h in low) >= 2:
        score += 5
    if intents["cost"] and any(h in low for h in ["стоимост", "руб", "оплат", "договор"]):
        score += 4
    if intents["dorm"] and any(h in low for h in ["общежит", "засел", "проживан"]):
        score += 4
    if intents["deadlines"] and any(h in low for h in ["срок", "дата", "до", "по", "заверш", "прием"]):
        score += 6
    if any(ch.isdigit() for ch in sentence):
        score += 1
    return score


def extract_relevant_snippet(text: str, question: str, max_chars: int = SNIPPET_MAX_CHARS) -> str:
    sentences = split_sentences(text)
    if not sentences:
        return ""

    scored = [(_sentence_score(sentence, question), idx, sentence) for idx, sentence in enumerate(sentences)]
    scored.sort(key=lambda item: (-item[0], item[1]))

    selected: list[str] = []
    total = 0
    for score, _, sentence in scored:
        if score <= 0:
            continue
        if sentence in selected:
            continue
        if total + len(sentence) + 1 > max_chars and selected:
            continue
        selected.append(sentence)
        total += len(sentence) + 1
        if len(selected) >= 2:
            break

    if not selected:
        return ""

    snippet = clean_text(" ".join(selected))
    return snippet[:max_chars].strip()


def choose_distinct_chunks(rows: list[RetrievedChunk], limit: int = CONTEXT_SOURCE_LIMIT) -> list[RetrievedChunk]:
    chosen: list[RetrievedChunk] = []
    seen_keys: set[str] = set()
    for row in rows:
        key = row.doc_id or row.url or row.chunk_hash or str(id(row))
        if key in seen_keys:
            continue
        chosen.append(row)
        seen_keys.add(key)
        if len(chosen) >= limit:
            break
    return chosen


def build_source_cards(question: str, rows: list[RetrievedChunk]) -> list[SourceCard]:
    cards: list[SourceCard] = []
    total_context = 0
    for source_id, row in enumerate(choose_distinct_chunks(rows), start=1):
        snippet = extract_relevant_snippet(row.content, question)
        if not snippet:
            continue
        if total_context + len(snippet) > MAX_CONTEXT_CHARS and cards:
            break
        cards.append(
            SourceCard(
                source_id=source_id,
                url=row.url,
                title=row.title,
                snippet=snippet,
                score=row.score,
                source_type=row.source_type,
                doc_id=row.doc_id,
                version_label=row.version_label,
            )
        )
        total_context += len(snippet)
    return cards


def _context_for_llm(cards: list[SourceCard]) -> str:
    blocks: list[str] = []
    for card in cards:
        blocks.append(
            "\n".join(
                [
                    f"[{card.source_id}]",
                    f"Заголовок: {card.title or '-'}",
                    f"Источник: {card.url or '-'}",
                    f"Фрагмент: {card.snippet}",
                ]
            )
        )
    return "\n\n".join(blocks)


def build_messages(question: str, cards: list[SourceCard], user_profile: UserProfile) -> list[dict[str, str]]:
    profile_hint = {
        UserProfile.TECH: "Профиль пользователя предварительно ближе к техническому.",
        UserProfile.HUMANITIES: "Профиль пользователя предварительно ближе к гуманитарному.",
        UserProfile.MIXED: "Профиль пользователя предварительно смешанный.",
        UserProfile.UNKNOWN: "Профиль пользователя пока не ясен.",
    }[user_profile]

    system_prompt = (
        "Ты — помощник для абитуриентов ТОГУ.\n"
        "Отвечай только по переданным фрагментам из официальных источников.\n"
        "Нельзя придумывать факты, сроки, контакты, стоимость, баллы, правила или URL.\n"
        "Если во фрагментах нет прямого ответа, скажи: \"Нужно уточнить по официальной странице ТОГУ\".\n"
        "Тон ответа: простой, короткий, человеческий.\n"
        "Верни строго JSON-объект без markdown и без пояснений вокруг:\n"
        "{"
        '"answer": "1-3 коротких предложения без URL и без слов про базу знаний", '
        '"used_source_ids": [1,2], '
        '"needs_clarification": false, '
        '"clarifying_question": null'
        "}"
    )

    user_prompt = (
        f"Вопрос пользователя: {question}\n"
        f"Контекст профиля: {profile_hint}\n\n"
        f"Фрагменты источников:\n{_context_for_llm(cards)}"
    )

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def _extract_json_object(text: str) -> dict | None:
    text = clean_text(text)
    if not text:
        return None
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        return None
    raw = match.group(0)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        raw = raw.replace("\n", " ")
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None


def _answer_looks_safe(answer: str) -> bool:
    if not answer:
        return False
    lower = answer.lower()
    forbidden = [
        "http://",
        "https://",
        "score:",
        "[1]",
        "[2]",
        "developer",
        "system prompt",
        "фрагменты источников",
        "на основе источника",
        "база знаний",
    ]
    return not any(item in lower for item in forbidden)


def _postprocess_answer(answer: str) -> str:
    answer = clean_text(answer)
    answer = re.sub(r"\[[0-9,\s]+\]", "", answer)
    answer = re.sub(r"https?://\S+", "", answer)
    answer = re.sub(r"\b(согласно источникам|по данным источников|в базе знаний|по базе знаний)\b[:,]?\s*", "", answer, flags=re.IGNORECASE)
    sentences = [s for s in split_sentences(answer) if not _is_noise_sentence(s)]
    if sentences:
        answer = " ".join(sentences[:3])
    answer = clean_text(answer)
    if len(answer) > ANSWER_MAX_CHARS:
        answer = answer[:ANSWER_MAX_CHARS].rsplit(" ", 1)[0].rstrip(",;:-") + "…"
    return answer


def _unsupported_answer(question: str) -> dict:
    intents = _intent_flags(question)
    if intents["contacts"]:
        answer = (
            "Я не нашел в текущей базе знаний надежный официальный фрагмент именно с контактами приемной комиссии ТОГУ. "
            "Лучше добавить ссылку на официальную страницу с контактами или уточнить ее URL."
        )
        clarify = "Пришлите официальный URL страницы с контактами приемной комиссии ТОГУ, и я смогу отвечать точно."
    elif intents["documents"]:
        answer = (
            "Я не нашел в текущей базе знаний надежный официальный фрагмент именно про перечень документов для поступления в ТОГУ. "
            "Нужно уточнить по официальной странице правил приема или загрузить этот документ в базу знаний."
        )
        clarify = "Пришлите официальный URL или PDF с правилами приема/перечнем документов ТОГУ."
    else:
        answer = (
            "По этому вопросу в текущей базе знаний не нашлось достаточно надежного официального фрагмента. "
            "Нужно уточнить по официальной странице ТОГУ или добавить источник в базу знаний."
        )
        clarify = "Уточните тему или пришлите официальный URL/документ ТОГУ."
    return {
        "answer": answer,
        "used_source_ids": [],
        "needs_clarification": True,
        "clarifying_question": clarify,
        "used_fallback": True,
    }


def _cards_support_question(question: str, cards: list[SourceCard]) -> bool:
    if not cards:
        return False
    intents = _intent_flags(question)
    merged = "\n".join(f"{card.title or ''}\n{card.snippet}" for card in cards)
    if intents["contacts"]:
        return _has_contact_evidence(merged)
    if intents["documents"]:
        return _has_document_evidence(merged)
    if intents["cost"]:
        return _has_cost_evidence(merged)
    if intents["dorm"]:
        return _has_dorm_evidence(merged)
    if intents["programs"]:
        return _has_program_evidence(merged)
    return True


def fallback_answer(question: str, cards: list[SourceCard], user_profile: UserProfile) -> dict:
    if not _cards_support_question(question, cards):
        return _unsupported_answer(question)

    sentence_candidates: list[tuple[int, float, str, int]] = []
    for card in cards:
        for sentence in split_sentences(card.snippet):
            rank = _sentence_score(sentence, question)
            if rank <= 0:
                continue
            sentence_candidates.append((rank, card.score, sentence, card.source_id))

    sentence_candidates.sort(key=lambda item: (-item[0], -item[1], len(item[2])))

    selected_sentences: list[str] = []
    used_ids: list[int] = []
    for _, _, sentence, source_id in sentence_candidates:
        if sentence in selected_sentences:
            continue
        candidate = " ".join(selected_sentences + [sentence])
        if len(candidate) > ANSWER_MAX_CHARS and selected_sentences:
            continue
        selected_sentences.append(sentence)
        used_ids.append(source_id)
        if len(selected_sentences) >= 2:
            break

    if not selected_sentences:
        return _unsupported_answer(question)

    answer = _postprocess_answer(" ".join(selected_sentences))
    if not answer:
        return _unsupported_answer(question)

    if any(trigger in question.lower() for trigger in ["что выбрать", "какое направление", "куда поступать"]):
        if user_profile == UserProfile.TECH:
            answer += " Если хотите, дальше помогу подобрать технические направления ТОГУ по официальным страницам."
        elif user_profile == UserProfile.HUMANITIES:
            answer += " Если хотите, дальше помогу подобрать гуманитарные или социально-экономические направления ТОГУ по официальным страницам."
        else:
            answer += " Если хотите подбор направления, напишите, какие предметы вам даются легче."

    answer = "Служба красивой генерации ответа сейчас недоступна (таймаут ответа или блок сети), поэтому вывожу прямые отрывки из найденных документов: \n\n" + answer

    return {
        "answer": answer,
        "used_source_ids": [str(item) for item in dedupe_preserve_order([str(i) for i in used_ids])],
        "needs_clarification": False,
        "clarifying_question": None,
        "used_fallback": True,
    }


def generate_grounded_answer(question: str, cards: list[SourceCard], user_profile: UserProfile) -> dict:
    if not _cards_support_question(question, cards):
        return _unsupported_answer(question)

    client = get_gigachat_client()
    if not client:
        return fallback_answer(question, cards, user_profile)

    try:
        messages = build_messages(question, cards, user_profile)
        raw_text = client.generate_text(messages, temperature=0.1, max_tokens=350)
        print(f"GigaChat RAW: {raw_text}")
        payload = _extract_json_object(raw_text)
        if not payload:
            print("GigaChat failed to return JSON payload")
            return fallback_answer(question, cards, user_profile)

        answer = _postprocess_answer(str(payload.get("answer", "")))
        if not _answer_looks_safe(answer):
            return fallback_answer(question, cards, user_profile)
        if not answer:
            return fallback_answer(question, cards, user_profile)

        used_source_ids = payload.get("used_source_ids") or []
        normalized_ids: list[str] = []
        allowed_ids = {str(card.source_id) for card in cards}
        for item in used_source_ids:
            item_str = str(item)
            if item_str in allowed_ids:
                normalized_ids.append(item_str)

        if not normalized_ids and cards:
            normalized_ids = [str(cards[0].source_id)]

        needs_clarification = bool(payload.get("needs_clarification", False))
        clarifying_question = payload.get("clarifying_question")
        clarifying_question = clean_text(str(clarifying_question)) if clarifying_question else None

        return {
            "answer": answer,
            "used_source_ids": dedupe_preserve_order(normalized_ids),
            "needs_clarification": needs_clarification,
            "clarifying_question": clarifying_question,
            "used_fallback": False,
        }
    except GigaChatAPIError as e:
        print(f"GigaChatAPIError: {e}")
        return fallback_answer(question, cards, user_profile)
    except Exception as e:
        print(f"Exception in GigaChat: {e}")
        return fallback_answer(question, cards, user_profile)


def cards_to_dicts(cards: list[SourceCard], used_source_ids: list[str] | None = None) -> list[dict]:
    used_source_ids = used_source_ids or []
    used_set = {str(item) for item in used_source_ids}
    result: list[dict] = []
    for card in cards:
        result.append(
            {
                "source_id": card.source_id,
                "title": card.title,
                "url": card.url,
                "score": round(card.score, 4),
                "source_type": card.source_type,
                "snippet": card.snippet,
                "doc_id": card.doc_id,
                "version_label": card.version_label,
                "used_in_answer": str(card.source_id) in used_set,
            }
        )
    return result


def log_interaction(user_id: str, route: str, question: str, rows: list[RetrievedChunk], answer: str, meta: dict):
    if not table_exists("togu_rag_log"):
        return

    urls = "\n".join(dedupe_preserve_order([row.url for row in rows if row.url]))
    doc_ids = "\n".join(dedupe_preserve_order([row.doc_id for row in rows if row.doc_id]))
    ctx = "\n\n---\n\n".join([clean_text(row.content)[:1200] for row in rows[:4]])
    columns = get_table_columns("togu_rag_log")

    extended_columns = {"route", "retrieved_doc_ids", "meta_json"}
    use_extended_schema = extended_columns.issubset(columns)

    conn = sr_conn()
    try:
        with conn.cursor() as cur:
            if use_extended_schema:
                sql = """
                INSERT INTO togu_rag_log (
                    user_id, route, question, retrieved_urls, retrieved_doc_ids, retrieved_content, generated_answer, meta_json, ts
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW())
                """
                cur.execute(
                    sql,
                    (
                        user_id,
                        route,
                        question,
                        urls,
                        doc_ids,
                        ctx,
                        answer,
                        json.dumps(meta, ensure_ascii=False),
                    ),
                )
            else:
                sql = """
                INSERT INTO togu_rag_log (
                    user_id, question, retrieved_urls, retrieved_content, generated_answer, ts
                )
                VALUES (%s, %s, %s, %s, %s, NOW())
                """
                cur.execute(sql, (user_id, question, urls, ctx, answer))
    finally:
        conn.close()


def answer_from_rag(question: str, user_id: str, user_profile: UserProfile) -> dict:
    query_embedding = get_embedding(question)
    raw_rows = search_knowledge(query_embedding=query_embedding, topk=_ANN_CANDIDATES, efsearch=EFSEARCH)
    rows = rerank_rows(question, raw_rows)
    source_cards = build_source_cards(question, rows)

    generation = generate_grounded_answer(question, source_cards, user_profile)
    used_source_ids = [str(item) for item in generation.get("used_source_ids", [])]

    source_map = {str(card.source_id): card for card in source_cards}
    sources = []
    for source_id in used_source_ids:
        card = source_map.get(source_id)
        if card:
            sources.append(
                {
                    "title": card.title,
                    "url": card.url,
                    "score": round(card.score, 4),
                    "source_type": card.source_type,
                    "doc_id": card.doc_id,
                    "version_label": card.version_label,
                }
            )

    if not sources:
        for card in source_cards[:2]:
            sources.append(
                {
                    "title": card.title,
                    "url": card.url,
                    "score": round(card.score, 4),
                    "source_type": card.source_type,
                    "doc_id": card.doc_id,
                    "version_label": card.version_label,
                }
            )

    meta = {
        "retrieved_rows": len(raw_rows),
        "passed_threshold": len(rows),
        "used_fallback": generation.get("used_fallback", False),
        "needs_clarification": generation.get("needs_clarification", False),
        "clarifying_question": generation.get("clarifying_question"),
        "gigachat_configured": has_gigachat(),
        "gigachat_error": get_gigachat_error(),
        "schema_mode": "documents" if has_documents_schema() else "legacy",
    }

    answer = generation["answer"]
    try:
        log_interaction(user_id=user_id, route="RAG_TOGU", question=question, rows=rows, answer=answer, meta=meta)
    except Exception as exc:
        meta["log_error"] = str(exc)

    return {
        "answer": answer,
        "sources": sources,
        "source_urls": dedupe_preserve_order([item["url"] for item in sources if item.get("url")]),
        "matches": cards_to_dicts(source_cards, used_source_ids=used_source_ids),
        "meta": meta,
    }
