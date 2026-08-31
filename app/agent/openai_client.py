from __future__ import annotations

import json
import time
from typing import Any

import httpx

from app.agent.llm_client import LLMClient, LLMResponse, ToolCall
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class OpenAICompatibleClient(LLMClient):
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        settings = get_settings()
        self.api_key = api_key if api_key is not None else settings.openai_api_key
        self.base_url = (base_url or settings.openai_base_url).rstrip("/")
        self.model = model or settings.llm_model
        self.timeout = timeout

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        payload = {
            "model": self.model,
            "messages": messages,
            "tools": tools,
            "tool_choice": "auto",
        }
        started = time.perf_counter()
        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPError:
            logger.info(
                "llm_request_failed",
                extra={
                    "success": False,
                    "llm_latency_ms": round((time.perf_counter() - started) * 1000, 2),
                },
            )
            return LLMResponse(
                content=(
                    "I'm having trouble reaching the language model right now. Please try again."
                )
            )
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.info("llm_complete", extra={"success": True, "llm_latency_ms": latency_ms})
        return self._parse(data)

    def _parse(self, data: dict[str, Any]) -> LLMResponse:
        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        tool_calls: list[ToolCall] = []
        for raw in message.get("tool_calls") or []:
            fn = raw.get("function") or {}
            arguments = fn.get("arguments") or "{}"
            if isinstance(arguments, str):
                try:
                    parsed = json.loads(arguments)
                except json.JSONDecodeError:
                    parsed = {}
            else:
                parsed = arguments
            if not isinstance(parsed, dict):
                parsed = {}
            tool_calls.append(
                ToolCall(
                    id=str(raw.get("id") or ""),
                    name=str(fn.get("name") or ""),
                    arguments=parsed,
                )
            )
        return LLMResponse(
            content=message.get("content"),
            tool_calls=tool_calls,
            raw=data,
        )


def get_llm_client() -> LLMClient:
    settings = get_settings()
    if settings.openai_api_key:
        return OpenAICompatibleClient()
    return __import__("app.agent.fake_llm", fromlist=["ToolCallingFakeLLM"]).ToolCallingFakeLLM()
