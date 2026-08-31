from __future__ import annotations

import json
import time
from uuid import uuid4

from sqlalchemy.orm import Session

from app.agent.executor import ToolExecutor, dumps_result
from app.agent.llm_client import LLMClient
from app.agent.openai_client import get_llm_client
from app.agent.prompts import build_system_prompt
from app.agent.safety import MALICIOUS_REFUSAL, is_malicious_prompt
from app.agent.tool_registry import ToolRegistry
from app.core.config import get_settings
from app.core.logging import get_logger
from app.memory.store import ConversationStore, get_conversation_store
from app.tools.base import ToolContext

logger = get_logger(__name__)


class ConversationManager:
    def __init__(
        self,
        db: Session,
        llm: LLMClient | None = None,
        registry: ToolRegistry | None = None,
        store: ConversationStore | None = None,
    ) -> None:
        self.db = db
        self.llm = llm or get_llm_client()
        self.registry = registry or ToolRegistry()
        self.executor = ToolExecutor(self.registry)
        self.store = store or get_conversation_store()
        self.settings = get_settings()

    def handle(
        self,
        *,
        customer_id: int,
        role: str,
        message: str,
        request_id: str,
        conversation_id: str | None = None,
        confirmed: bool = False,
    ) -> dict:
        conversation_id = conversation_id or str(uuid4())
        messages = self.store.get_messages(conversation_id)
        if not messages:
            messages.append({"role": "system", "content": build_system_prompt(customer_id)})

        if is_malicious_prompt(message):
            reply = MALICIOUS_REFUSAL
            messages.append({"role": "user", "content": message})
            messages.append({"role": "assistant", "content": reply})
            self.store.set_messages(conversation_id, messages)
            return {
                "conversation_id": conversation_id,
                "reply": reply,
                "tools_used": [],
                "pending_confirmation": False,
            }

        user_content = message
        if confirmed:
            user_content = f"{message}\n\n[The user confirmed the pending destructive action.]"
        messages.append({"role": "user", "content": user_content})

        ctx = ToolContext(
            customer_id=customer_id,
            role=role,
            request_id=request_id,
            db=self.db,
            confirmed=confirmed,
        )
        tools_used: list[str] = []
        pending_confirmation = False
        openai_tools = self.registry.openai_tools()
        max_iters = self.settings.max_tool_iterations
        reply = "I'm sorry, I couldn't complete that request."

        for iteration in range(max_iters):
            started = time.perf_counter()
            response = self.llm.complete(messages, openai_tools)
            llm_latency_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.info(
                "llm_turn",
                extra={
                    "request_id": request_id,
                    "user_id": customer_id,
                    "llm_latency_ms": llm_latency_ms,
                    "success": True,
                    "iterations": iteration + 1,
                },
            )
            if response.tool_calls:
                assistant_msg: dict = {
                    "role": "assistant",
                    "content": response.content or None,
                    "tool_calls": [
                        {
                            "id": call.id,
                            "type": "function",
                            "function": {
                                "name": call.name,
                                "arguments": json.dumps(call.arguments),
                            },
                        }
                        for call in response.tool_calls
                    ],
                }
                messages.append(assistant_msg)
                for call in response.tool_calls:
                    tools_used.append(call.name)
                    result = self.executor.execute(call.name, call.arguments, ctx)
                    if result.pending_confirmation:
                        pending_confirmation = True
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.id,
                            "name": call.name,
                            "content": dumps_result(result),
                        }
                    )
                continue

            reply = (response.content or "").strip() or reply
            messages.append({"role": "assistant", "content": reply})
            break
        else:
            reply = (
                "I reached the tool-call limit before finishing. "
                "Please retry with a simpler question."
            )
            messages.append({"role": "assistant", "content": reply})

        self.store.set_messages(conversation_id, messages)
        return {
            "conversation_id": conversation_id,
            "reply": reply,
            "tools_used": tools_used,
            "pending_confirmation": pending_confirmation,
        }
