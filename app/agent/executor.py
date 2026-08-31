from __future__ import annotations

import json
import time
from typing import Any

from app.agent.tool_registry import ToolRegistry
from app.core.logging import get_logger
from app.tools.base import ConfirmationRequired, ToolContext, ToolError, ToolResult

logger = get_logger(__name__)

DESTRUCTIVE = {"cancel_order", "escalate_to_human"}


class ToolExecutor:
    def __init__(self, registry: ToolRegistry) -> None:
        self.registry = registry

    def execute(self, name: str, arguments: dict[str, Any], ctx: ToolContext) -> ToolResult:
        started = time.perf_counter()
        extra_base = {
            "request_id": ctx.request_id,
            "user_id": ctx.customer_id,
            "tool": name,
        }
        tool = self.registry.get(name)
        if tool is None:
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.info(
                "tool_execution",
                extra={**extra_base, "latency_ms": latency_ms, "success": False},
            )
            return ToolResult(success=False, error=f"Unknown tool: {name}", code="unknown_tool")

        args = dict(arguments)
        if name in DESTRUCTIVE and ctx.confirmed:
            args.setdefault("confirmed", True)

        try:
            validated = tool.validate_args(args)
            data = tool.run(validated, ctx)
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.info(
                "tool_execution",
                extra={**extra_base, "latency_ms": latency_ms, "success": True},
            )
            return ToolResult(success=True, data=data)
        except ConfirmationRequired as exc:
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.info(
                "tool_execution",
                extra={**extra_base, "latency_ms": latency_ms, "success": True},
            )
            return ToolResult(
                success=False,
                error=exc.message,
                code=exc.code,
                pending_confirmation=True,
            )
        except ToolError as exc:
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.info(
                "tool_execution",
                extra={**extra_base, "latency_ms": latency_ms, "success": False},
            )
            return ToolResult(success=False, error=exc.message, code=exc.code)
        except Exception:
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.info(
                "tool_execution",
                extra={**extra_base, "latency_ms": latency_ms, "success": False},
            )
            return ToolResult(
                success=False,
                error="The tool failed unexpectedly. Please try again.",
                code="internal_error",
            )


def dumps_result(result: ToolResult) -> str:
    return json.dumps(result.to_llm_payload(), default=str)
