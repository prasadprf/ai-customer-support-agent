from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas.models import ChatRequest, TicketCreate, TokenRequest
from app.tools.cancel_order import CancelOrderArgs
from app.tools.create_support_ticket import CreateSupportTicketArgs
from app.tools.search_faq import SearchFAQArgs
from app.tools.search_products import SearchProductsArgs


def test_chat_request_rejects_empty_message():
    with pytest.raises(ValidationError):
        ChatRequest(message="")


def test_chat_request_accepts_confirmation_flag():
    body = ChatRequest(message="cancel order 1", confirmed=True)
    assert body.confirmed is True
    assert body.conversation_id is None


def test_ticket_create_validates_priority_and_length():
    with pytest.raises(ValidationError):
        TicketCreate(subject="hi", description="too")
    with pytest.raises(ValidationError):
        TicketCreate(
            subject="Need help with order",
            description="My headphones broke",
            priority="critical",
        )
    ok = TicketCreate(subject="Need help with order", description="My headphones broke")
    assert ok.priority == "medium"


def test_token_request_rejects_unknown_role():
    with pytest.raises(ValidationError):
        TokenRequest(customer_id=1, role="superadmin")


def test_tool_arg_schemas():
    CancelOrderArgs(order_id=1, confirmed=False)
    with pytest.raises(ValidationError):
        CancelOrderArgs(order_id=0)
    CreateSupportTicketArgs(subject="Issue", description="Something went wrong")
    with pytest.raises(ValidationError):
        SearchFAQArgs(query="")
    SearchProductsArgs(query="cable")
