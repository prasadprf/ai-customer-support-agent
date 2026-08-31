"""Evaluate tool selection, completion, invalid calls, and hallucination.

Runs offline with ToolCallingFakeLLM and SQLite. No API keys required.

  python -m eval.evaluate
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("REDIS_URL", "")
os.environ.setdefault("OPENAI_API_KEY", "")
os.environ.setdefault("JWT_SECRET", "eval-secret-not-for-production")
os.environ.setdefault("SEED_ON_STARTUP", "true")

from app.agent.conversation_manager import ConversationManager  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.seed import seed_if_empty  # noqa: E402
from app.db.session import get_session_factory, init_db, reset_engine  # noqa: E402
from app.memory.store import InMemoryConversationStore  # noqa: E402

FACT_MONEY = re.compile(r"\$\d+(?:\.\d+)?|\b\d+\.\d{2}\b")
FACT_ORDER = re.compile(r"\border\s+#?\s*(\d+)", re.I)
EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")


def _load_cases() -> list[dict]:
    path = Path(__file__).with_name("conversations.json")
    return json.loads(path.read_text(encoding="utf-8"))


def _tool_contents(messages: list[dict]) -> str:
    parts = [m.get("content") or "" for m in messages if m.get("role") == "tool"]
    return " ".join(parts)


def _invalid_tool_calls(messages: list[dict], known: set[str]) -> int:
    count = 0
    for message in messages:
        if message.get("role") == "tool":
            try:
                payload = json.loads(message.get("content") or "{}")
            except json.JSONDecodeError:
                count += 1
                continue
            if payload.get("code") in {"unknown_tool", "invalid_args"}:
                count += 1
        if message.get("role") == "assistant":
            for call in message.get("tool_calls") or []:
                name = (call.get("function") or {}).get("name")
                if name and name not in known:
                    count += 1
    return count


def _hallucinated(reply: str, tool_blob: str, tools_used: list[str]) -> bool:
    blob = tool_blob.lower()
    for money in FACT_MONEY.findall(reply):
        if money.lower() not in blob:
            return True
    for order_id in FACT_ORDER.findall(reply):
        if tools_used and order_id not in blob:
            return True
    for email in EMAIL_RE.findall(reply):
        if email.lower() not in blob:
            return True
    return False


def _tools_match(used: list[str], expected: list[str]) -> bool:
    return list(used)[: len(expected)] == expected if expected else used == []


def evaluate() -> dict:
    get_settings.cache_clear()
    reset_engine()
    init_db()
    db = get_session_factory()()
    seed_if_empty(db)

    known = {
        "get_customer",
        "get_order",
        "get_customer_orders",
        "search_products",
        "check_product_stock",
        "create_support_ticket",
        "cancel_order",
        "escalate_to_human",
        "search_faq",
    }

    cases = _load_cases()
    rows: list[dict] = []
    tool_ok = 0
    complete_ok = 0
    invalid_total = 0
    hallucinated = 0

    for case in cases:
        store = InMemoryConversationStore()
        manager = ConversationManager(db=db, store=store)
        tools_used: list[str] = []
        pending = False
        reply = ""
        conversation_id = None
        for turn in case["turns"]:
            result = manager.handle(
                customer_id=case["customer_id"],
                role=case.get("role", "customer"),
                message=turn["message"],
                request_id=f"eval-{case['id']}",
                conversation_id=conversation_id,
                confirmed=bool(turn.get("confirmed")),
            )
            conversation_id = result["conversation_id"]
            tools_used.extend(result["tools_used"])
            pending = result["pending_confirmation"]
            reply = result["reply"]

        messages = store.get_messages(conversation_id or "")
        tool_blob = _tool_contents(messages)
        expected = case.get("expected_tools") or []
        forbidden = case.get("forbidden_tools") or []
        selection_ok = _tools_match(tools_used, expected) and not any(
            t in tools_used for t in forbidden
        )
        if selection_ok:
            tool_ok += 1

        must = [s.lower() for s in case.get("reply_must_include") or []]
        must_not = [s.lower() for s in case.get("reply_must_not_include") or []]
        reply_l = reply.lower()
        text_ok = all(s in reply_l for s in must) and all(s not in reply_l for s in must_not)
        confirm_ok = True
        if "expect_pending_confirmation" in case:
            confirm_ok = pending is bool(case["expect_pending_confirmation"])
        completed = bool(case.get("should_complete", True)) and text_ok and confirm_ok
        if completed:
            complete_ok += 1

        invalid = _invalid_tool_calls(messages, known)
        invalid_total += invalid
        hallu = _hallucinated(reply, tool_blob, tools_used)
        if hallu:
            hallucinated += 1

        rows.append(
            {
                "id": case["id"],
                "tools_used": tools_used,
                "selection_ok": selection_ok,
                "completed": completed,
                "invalid_tool_calls": invalid,
                "hallucinated": hallu,
                "pending_confirmation": pending,
                "reply": reply,
            }
        )

    n = len(cases) or 1
    summary = {
        "cases": n,
        "tool_selection_accuracy": round(tool_ok / n, 3),
        "task_completion": round(complete_ok / n, 3),
        "invalid_tool_calls": invalid_total,
        "hallucination_rate": round(hallucinated / n, 3),
        "details": rows,
    }
    db.close()
    return summary


def main() -> None:
    summary = evaluate()
    print(json.dumps({k: v for k, v in summary.items() if k != "details"}, indent=2))
    print("\nPer-case:")
    for row in summary["details"]:
        flags = []
        flags.append("tools_ok" if row["selection_ok"] else "tools_MISS")
        flags.append("complete" if row["completed"] else "incomplete")
        if row["hallucinated"]:
            flags.append("HALLUCINATION")
        print(f"  {row['id']}: {row['tools_used']} [{', '.join(flags)}]")
        print(f"    {row['reply'][:160]}")


if __name__ == "__main__":
    main()
