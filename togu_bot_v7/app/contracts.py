from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


DEFAULT_QUICK_REPLIES = [
    "Документы",
    "Направления",
    "Контакты",
    "Общежитие",
    "Стоимость",
]


class Route(str, Enum):
    SCRIPT = "SCRIPT"
    RAG_TOGU = "RAG_TOGU"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    CLARIFY = "CLARIFY"


class UserProfile(str, Enum):
    TECH = "tech"
    HUMANITIES = "humanities"
    MIXED = "mixed"
    UNKNOWN = "unknown"


@dataclass
class RouteDecision:
    route: Route
    intent: str | None = None
    reason: str | None = None
    user_profile: UserProfile = UserProfile.UNKNOWN
    profile_reason: str | None = None
    quick_replies: list[str] = field(default_factory=lambda: DEFAULT_QUICK_REPLIES.copy())


@dataclass
class RetrievedChunk:
    doc_id: str | None
    url: str
    title: str | None
    content: str
    score: float
    source_type: str
    section_path: str | None = None
    page_start: int | None = None
    page_end: int | None = None
    version_label: str | None = None
    status: str | None = None
    review_state: str | None = None
    chunk_hash: str | None = None


@dataclass
class SourceCard:
    source_id: int
    url: str
    title: str | None
    snippet: str
    score: float
    source_type: str
    doc_id: str | None = None
    version_label: str | None = None
