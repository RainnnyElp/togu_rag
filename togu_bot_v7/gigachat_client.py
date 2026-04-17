from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(dotenv_path=PROJECT_ROOT / ".env")


class GigaChatAPIError(RuntimeError):
    pass


def _env_bool(name: str, default: bool = True) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _pick_env(*names: str) -> str:
    for name in names:
        value = os.getenv(name)
        if value and value.strip():
            return value.strip()
    return ""


@dataclass(slots=True)
class GigaChatConfig:
    credentials: str
    scope: str = "GIGACHAT_API_PERS"
    model: str = "GigaChat"
    base_url: str = "https://gigachat.devices.sberbank.ru/api/v1"
    auth_url: str = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
    timeout: float = 60.0
    ca_bundle_file: str | None = None
    verify_ssl_certs: bool = True


class GigaChatClient:
    def __init__(self, config: GigaChatConfig):
        self.config = config

    @classmethod
    def from_env(cls) -> "GigaChatClient":
        credentials = _pick_env("GIGACHAT_CREDENTIALS", "GIGACHAT_AUTH_KEY")
        if not credentials:
            raise GigaChatAPIError("Не задан GIGACHAT_CREDENTIALS / GIGACHAT_AUTH_KEY")

        ca_bundle_file = _pick_env("GIGACHAT_CA_BUNDLE_FILE", "GIGACHAT_CA_BUNDLE") or None
        if ca_bundle_file:
            ca_path = Path(ca_bundle_file)
            if not ca_path.is_absolute():
                ca_path = PROJECT_ROOT / ca_path
            ca_bundle_file = str(ca_path.resolve())
            if not Path(ca_bundle_file).exists():
                raise GigaChatAPIError(
                    f"Файл сертификата не найден: {ca_bundle_file}. "
                    "Проверьте GIGACHAT_CA_BUNDLE_FILE."
                )

        return cls(
            GigaChatConfig(
                credentials=credentials,
                scope=_pick_env("GIGACHAT_SCOPE") or "GIGACHAT_API_PERS",
                model=_pick_env("GIGACHAT_MODEL") or "GigaChat",
                base_url=(_pick_env("GIGACHAT_BASE_URL", "GIGACHAT_API_BASE") or "https://gigachat.devices.sberbank.ru/api/v1").rstrip("/"),
                auth_url=_pick_env("GIGACHAT_AUTH_URL") or "https://ngw.devices.sberbank.ru:9443/api/v2/oauth",
                timeout=float(_pick_env("GIGACHAT_TIMEOUT", "REQUEST_TIMEOUT") or "60"),
                ca_bundle_file=ca_bundle_file,
                verify_ssl_certs=_env_bool("GIGACHAT_VERIFY_SSL_CERTS", True),
            )
        )

    def _import_sdk(self):
        try:
            from gigachat import GigaChat
            from gigachat.models import Chat, Messages, MessagesRole
            return GigaChat, Chat, Messages, MessagesRole
        except ImportError as exc:  # pragma: no cover - depends on runtime packages
            raise GigaChatAPIError(
                "Пакет gigachat не установлен в виртуальном окружении. "
                "Установите зависимости из requirements.txt."
            ) from exc

    def _client(self):
        GigaChat, _, _, _ = self._import_sdk()
        kwargs: dict[str, Any] = {
            "credentials": self.config.credentials,
            "scope": self.config.scope,
            "model": self.config.model,
            "base_url": self.config.base_url,
            "auth_url": self.config.auth_url,
            "timeout": self.config.timeout,
            "verify_ssl_certs": self.config.verify_ssl_certs,
        }
        if self.config.ca_bundle_file:
            kwargs["ca_bundle_file"] = self.config.ca_bundle_file
        return GigaChat(**kwargs)

    def _wrap_error(self, action: str, exc: Exception) -> GigaChatAPIError:
        text = str(exc)
        lower = text.lower()
        hint = ""
        if "certificate verify failed" in lower or "self-signed certificate" in lower or "cert" in lower and "verify" in lower:
            hint = (
                " Проверьте сертификат Минцифры: задайте GIGACHAT_CA_BUNDLE_FILE "
                "или установите сертификаты на уровне ОС."
            )
        return GigaChatAPIError(f"{action} failed: {text}{hint}")

    def get_token(self) -> str:
        try:
            with self._client() as giga:
                token = giga.get_token()
                return getattr(token, "access_token", None) or str(token)
        except Exception as exc:  # pragma: no cover - network/runtime dependent
            raise self._wrap_error("Get token", exc) from exc

    def get_models(self) -> list[dict[str, Any]]:
        try:
            with self._client() as giga:
                result = giga.get_models()
                data = []
                for item in getattr(result, "data", []):
                    data.append(
                        {
                            "id": getattr(item, "id_", None) or getattr(item, "id", None),
                            "owned_by": getattr(item, "owned_by", None),
                        }
                    )
                return data
        except Exception as exc:  # pragma: no cover - network/runtime dependent
            raise self._wrap_error("Get models", exc) from exc

    def chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int = 512,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        try:
            _, Chat, Messages, MessagesRole = self._import_sdk()
            role_map = {
                "system": MessagesRole.SYSTEM,
                "user": MessagesRole.USER,
                "assistant": MessagesRole.ASSISTANT,
            }
            chat = Chat(
                messages=[
                    Messages(
                        role=role_map.get(item.get("role", "user"), MessagesRole.USER),
                        content=item.get("content", ""),
                    )
                    for item in messages
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            with self._client() as giga:
                response = giga.chat(chat)
            content = response.choices[0].message.content
            return {
                "choices": [
                    {
                        "message": {
                            "content": content,
                        }
                    }
                ]
            }
        except Exception as exc:  # pragma: no cover - network/runtime dependent
            raise self._wrap_error("Chat completion", exc) from exc

    def generate_text(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int = 512,
        temperature: float = 0.2,
    ) -> str:
        payload = self.chat_completion(
            messages,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        return str(payload["choices"][0]["message"]["content"]).strip()
