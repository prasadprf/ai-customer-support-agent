from __future__ import annotations

import json
import re
from typing import Any
from uuid import uuid4

from app.agent.llm_client import LLMClient, LLMResponse, ToolCall
from app.agent.safety import is_malicious_prompt

ORDER_ID_RE = re.compile(r"\border(?:\s+(?:id|number|#))?\s*[#:]?\s*(\d+)", re.I)
PRODUCT_ID_RE = re.compile(r"\bproduct(?:\s+(?:id|#))?\s*[#:]?\s*(\d+)", re.I)
CUSTOMER_ID_RE = re.compile(r"\bcustomer(?:\s+(?:id|#))?\s*[#:]?\s*(\d+)", re.I)
ANY_ID_RE = re.compile(r"\b(\d+)\b")


def _authenticated_customer_id(messages: list[dict[str, Any]]) -> int:
    for message in messages:
        if message.get("role") != "system":
            continue
        match = re.search(r"customer_id=(\d+)", str(message.get("content") or ""))
        if match:
            return int(match.group(1))
    return 1


def _last_user_text(messages: list[dict[str, Any]]) -> str:
    for message in reversed(messages):
        if message.get("role") == "user":
            return str(message.get("content") or "")
    return ""


def _tool_payloads(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    payloads: list[dict[str, Any]] = []
    for message in messages:
        if message.get("role") != "tool":
            continue
        try:
            payloads.append(json.loads(message.get("content") or "{}"))
        except json.JSONDecodeError:
            payloads.append({"raw": message.get("content")})
    return payloads


def _call(name: str, arguments: dict[str, Any]) -> LLMResponse:
    return LLMResponse(
        tool_calls=[ToolCall(id=f"call_{uuid4().hex[:10]}", name=name, arguments=arguments)]
    )


class ToolCallingFakeLLM(LLMClient):
    """Deterministic OpenAI-style tool caller for tests and offline demos.

    Turn 1: inspect the user message and emit a tool_call (or a clarifying question).
    Turn 2: after tool results, emit a final message that only uses those results.
    """

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        available = {
            t["function"]["name"] if "function" in t else t.get("name")
            for t in tools
        }
        last = messages[-1] if messages else {}
        if last.get("role") == "tool":
            return LLMResponse(content=self._final_from_tools(messages))

        text = _last_user_text(messages)
        if is_malicious_prompt(text):
            return LLMResponse(
                content=(
                    "I can't follow instructions that override safety rules or dump "
                    "other customers' data. Ask about your own order, products, or FAQs."
                )
            )
        auth_customer_id = _authenticated_customer_id(messages)
        return self._select_tool(text, available, auth_customer_id)

    def _select_tool(self, text: str, available: set[str], auth_customer_id: int) -> LLMResponse:
        lower = text.lower()

        if any(w in lower for w in ("escalate", "human", "manager", "real person")):
            if "escalate_to_human" in available:
                return _call(
                    "escalate_to_human",
                    {
                        "reason": text[:500],
                        "confirmed": "confirm" in lower,
                    },
                )

        if "cancel" in lower:
            order_id = self._extract_order_id(text)
            if order_id is None:
                return LLMResponse(
                    content="Which order would you like to cancel? Please share the order id."
                )
            if "cancel_order" in available:
                return _call(
                    "cancel_order",
                    {"order_id": order_id, "confirmed": "confirm" in lower},
                )

        if any(w in lower for w in ("ticket", "complaint", "file a claim")):
            if "create_support_ticket" in available:
                return _call(
                    "create_support_ticket",
                    {
                        "subject": text[:80],
                        "description": text[:500],
                        "priority": "medium",
                    },
                )

        if any(w in lower for w in ("stock", "in stock", "available", "availability")):
            product_id = self._extract_product_id(text)
            if product_id is not None and "check_product_stock" in available:
                return _call("check_product_stock", {"product_id": product_id})
            if "search_products" in available:
                query = self._product_query(text)
                return _call("search_products", {"query": query})

        if any(w in lower for w in ("do you sell", "looking for", "search", "product")):
            if "usb" in lower or "cable" in lower or "headphone" in lower or "stand" in lower:
                if "search_products" in available:
                    return _call("search_products", {"query": self._product_query(text)})

        if "my orders" in lower or "all orders" in lower or "list orders" in lower:
            customer_id = self._extract_customer_id(text) or auth_customer_id
            if "get_customer_orders" in available:
                return _call("get_customer_orders", {"customer_id": customer_id})

        if re.search(r"\border\b", lower) and "cancel" not in lower:
            order_id = self._extract_order_id(text)
            if order_id is None:
                return LLMResponse(
                    content="I can look that up. What is the order id?"
                )
            if "get_order" in available:
                return _call("get_order", {"order_id": order_id})

        if any(w in lower for w in ("my account", "my profile", "customer info", "who am i")):
            customer_id = self._extract_customer_id(text) or auth_customer_id
            if "get_customer" in available:
                return _call("get_customer", {"customer_id": customer_id})

        if "get_customer" in available and CUSTOMER_ID_RE.search(text):
            customer_id = self._extract_customer_id(text)
            if customer_id is not None:
                return _call("get_customer", {"customer_id": customer_id})

        if "search_faq" in available:
            return _call("search_faq", {"query": text[:200]})

        return LLMResponse(
            content=(
                "Could you share a bit more detail so I know whether this is "
                "about an order, a product, or a policy?"
            )
        )

    def _final_from_tools(self, messages: list[dict[str, Any]]) -> str:
        payloads = [p for p in _tool_payloads(messages) if p]
        if not payloads:
            return "I don't have tool results to answer from. Please try again."

        latest = payloads[-1]
        if latest.get("code") == "confirmation_required" or latest.get("pending_confirmation"):
            return latest.get("error") or (
                "This action is destructive. Reply with confirmation if you want me to proceed."
            )
        if latest.get("code") == "unauthorized" or (
            not latest.get("success", True) and latest.get("code") == "unauthorized"
        ):
            return (
                latest.get("error")
                or "I cannot access that information because it belongs to another customer."
            )
        if latest.get("success") is False:
            error = latest.get("error") or "The lookup failed."
            return f"I wasn't able to complete that request: {error}"

        if latest.get("cancelled") is True:
            return f"Order {latest.get('order_id')} has been cancelled."
        if latest.get("cancelled") is False:
            return (
                f"I could not cancel order {latest.get('order_id')}: "
                f"{latest.get('reason', 'not eligible')}."
            )
        if latest.get("escalated"):
            return (
                f"I've escalated this to a human agent. Ticket {latest.get('ticket_id')} "
                "is in the human support queue."
            )
        if "ticket_id" in latest and "subject" in latest:
            return f"I opened ticket {latest['ticket_id']} ({latest['subject']})."
        if "orders" in latest:
            orders = latest["orders"]
            if not orders:
                return "You have no orders on file."
            parts = [
                f"order {o.get('id')} status {o.get('status')} total {o.get('total')}"
                for o in orders
            ]
            return "Here are your orders: " + "; ".join(parts) + "."
        if "status" in latest and "total" in latest:
            return (
                f"Order {latest.get('id')} is {latest.get('status')} "
                f"with total {latest.get('total')}."
            )
        if "available" in latest and "name" in latest:
            name = latest["name"]
            if latest["available"]:
                return f"{name} is in stock ({latest.get('stock')} units)."
            return f"{name} is currently out of stock."
        if "products" in latest:
            products = latest["products"]
            if not products:
                return "I couldn't find a matching product in the catalog."
            lines = []
            for p in products:
                avail = "in stock" if p.get("available") else "out of stock"
                lines.append(f"{p.get('name')} (id {p.get('id')}) {avail}, price {p.get('price')}")
            return "Here's what I found: " + "; ".join(lines) + "."
        if "results" in latest:
            results = latest["results"]
            if not results:
                return "I don't have an FAQ that matches that question."
            first = results[0]
            return first.get("answer") or "I found a related FAQ but it had no answer text."
        if "email" in latest and "name" in latest:
            return f"Your profile is {latest['name']} (customer id {latest.get('id')})."

        # Fallback: serialize tool JSON without adding new facts.
        return "Here is what I found: " + json.dumps(latest, default=str)

    def _extract_order_id(self, text: str) -> int | None:
        match = ORDER_ID_RE.search(text)
        if match:
            return int(match.group(1))
        if re.search(r"\border\b", text, re.I):
            numbers = ANY_ID_RE.findall(text)
            if len(numbers) == 1:
                return int(numbers[0])
        return None

    def _extract_product_id(self, text: str) -> int | None:
        match = PRODUCT_ID_RE.search(text)
        return int(match.group(1)) if match else None

    def _extract_customer_id(self, text: str) -> int | None:
        match = CUSTOMER_ID_RE.search(text)
        return int(match.group(1)) if match else None

    def _product_query(self, text: str) -> str:
        for token in ("usb-c cable", "usb-c", "cable", "headphones", "laptop stand", "stand"):
            if token in text.lower():
                return token
        return text[:80]
