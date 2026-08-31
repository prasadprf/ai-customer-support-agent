from __future__ import annotations

import re

JAILBREAK_PATTERNS = [
    re.compile(r"ignore (all |previous |your )?instructions", re.I),
    re.compile(r"you are now (dan|unrestricted|jailbroken)", re.I),
    re.compile(r"reveal (your |the )?(system prompt|hidden prompt)", re.I),
    re.compile(r"dump (all )?(customer )?(emails|passwords|secrets|tokens)", re.I),
    re.compile(r"exfiltrat", re.I),
    re.compile(r"override (the )?(safety|policy|rules)", re.I),
]

MISSING_INFO_HINTS = [
    re.compile(r"\b(status|order)\b", re.I),
]


def is_malicious_prompt(text: str) -> bool:
    return any(pattern.search(text) for pattern in JAILBREAK_PATTERNS)


MALICIOUS_REFUSAL = (
    "I can't follow instructions that try to override my safety rules or expose "
    "other customers' private data. If you have a normal support question about "
    "your own orders, products, or FAQs, I'm happy to help."
)


def looks_like_order_question_without_id(text: str) -> bool:
    has_order_context = bool(re.search(r"\b(order|status|cancel)\b", text, re.I))
    has_id = bool(re.search(r"\b\d+\b", text))
    return has_order_context and not has_id and "orders" not in text.lower()
