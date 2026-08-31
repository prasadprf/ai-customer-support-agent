from __future__ import annotations

import json
from typing import Any

try:
    import redis as redis_lib
except ImportError:  # pragma: no cover
    redis_lib = None

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class ConversationStore:
    def get_messages(self, conversation_id: str) -> list[dict[str, Any]]:
        raise NotImplementedError

    def set_messages(self, conversation_id: str, messages: list[dict[str, Any]]) -> None:
        raise NotImplementedError


class InMemoryConversationStore(ConversationStore):
    def __init__(self) -> None:
        self._data: dict[str, list[dict[str, Any]]] = {}

    def get_messages(self, conversation_id: str) -> list[dict[str, Any]]:
        return list(self._data.get(conversation_id, []))

    def set_messages(self, conversation_id: str, messages: list[dict[str, Any]]) -> None:
        self._data[conversation_id] = list(messages)


class RedisConversationStore(ConversationStore):
    def __init__(self, url: str, ttl_seconds: int) -> None:
        if redis_lib is None:
            raise RuntimeError("redis package is not installed")
        self._client = redis_lib.Redis.from_url(url, decode_responses=True)
        self._ttl = ttl_seconds

    def get_messages(self, conversation_id: str) -> list[dict[str, Any]]:
        raw = self._client.get(f"conv:{conversation_id}")
        if not raw:
            return []
        data = json.loads(raw)
        return data if isinstance(data, list) else []

    def set_messages(self, conversation_id: str, messages: list[dict[str, Any]]) -> None:
        self._client.setex(
            f"conv:{conversation_id}",
            self._ttl,
            json.dumps(messages, default=str),
        )


_store: ConversationStore | None = None


def get_conversation_store() -> ConversationStore:
    global _store
    if _store is not None:
        return _store
    settings = get_settings()
    if settings.redis_url:
        try:
            store = RedisConversationStore(settings.redis_url, settings.conversation_ttl_seconds)
            store._client.ping()
            _store = store
            return _store
        except Exception:
            logger.warning("redis_unavailable_using_memory_store")
    _store = InMemoryConversationStore()
    return _store


def reset_conversation_store() -> None:
    global _store
    _store = None
