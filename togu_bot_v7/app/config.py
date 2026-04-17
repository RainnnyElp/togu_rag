from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

OLLAMA_BASE = os.getenv("OLLAMA_BASE", "http://localhost:11434").rstrip("/")
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")

SR_HOST = os.getenv("SR_HOST", "127.0.0.1")
SR_PORT = int(os.getenv("SR_PORT", "9030"))
SR_USER = os.getenv("SR_USER", "root")
SR_PASS = os.getenv("SR_PASS", "")
SR_DB = os.getenv("SR_DB", "togu_rag")

TOPK = int(os.getenv("TOPK", "8"))
EFSEARCH = int(os.getenv("EFSEARCH", "128"))
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "60"))
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.40"))
MAX_CONTEXT_CHARS = int(os.getenv("MAX_CONTEXT_CHARS", "3500"))
SNIPPET_MAX_CHARS = int(os.getenv("SNIPPET_MAX_CHARS", "420"))
CONTEXT_SOURCE_LIMIT = int(os.getenv("CONTEXT_SOURCE_LIMIT", "4"))
ANSWER_MAX_CHARS = int(os.getenv("ANSWER_MAX_CHARS", "420"))
PORT = int(os.getenv("PORT", "9033"))

LLM_ENABLED = os.getenv("LLM_ENABLED", "1").strip().lower() not in {"0", "false", "no"}
SCRIPT_FALLBACK_TO_RAG = os.getenv("SCRIPT_FALLBACK_TO_RAG", "1").strip().lower() not in {"0", "false", "no"}

SCRIPT_CONTACTS_URL = os.getenv("SCRIPT_CONTACTS_URL", "").strip()
SCRIPT_BUILDINGS_URL = os.getenv("SCRIPT_BUILDINGS_URL", "").strip()
SCRIPT_DORM_URL = os.getenv("SCRIPT_DORM_URL", "").strip()
SCRIPT_SCHEDULE_URL = os.getenv("SCRIPT_SCHEDULE_URL", "").strip()
SCRIPT_TEACHERS_URL = os.getenv("SCRIPT_TEACHERS_URL", "").strip()
