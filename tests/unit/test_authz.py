from __future__ import annotations

import pytest

from app.tools.base import AuthorizationError, ToolContext
from app.tools.get_customer import GetCustomerArgs, GetCustomerTool
from app.tools.get_customer_orders import GetCustomerOrdersArgs, GetCustomerOrdersTool
from app.tools.get_order import GetOrderArgs, GetOrderTool


def _ctx(db, customer_id: int, role: str = "customer") -> ToolContext:
    return ToolContext(customer_id=customer_id, role=role, request_id="test", db=db)


def test_customer_cannot_read_another_customers_order(db):
    tool = GetOrderTool()
    with pytest.raises(AuthorizationError):
        tool.run(GetOrderArgs(order_id=3), _ctx(db, customer_id=1))


def test_customer_can_read_own_order(db):
    data = GetOrderTool().run(GetOrderArgs(order_id=1), _ctx(db, customer_id=1))
    assert data["id"] == 1
    assert data["customer_id"] == 1
    assert data["status"] == "pending"


def test_agent_can_read_any_order(db):
    data = GetOrderTool().run(GetOrderArgs(order_id=3), _ctx(db, customer_id=1, role="agent"))
    assert data["customer_id"] == 2


def test_cannot_list_another_customers_orders(db):
    with pytest.raises(AuthorizationError):
        GetCustomerOrdersTool().run(
            GetCustomerOrdersArgs(customer_id=2), _ctx(db, customer_id=1)
        )


def test_cannot_lookup_another_customer_profile(db):
    with pytest.raises(AuthorizationError):
        GetCustomerTool().run(GetCustomerArgs(customer_id=2), _ctx(db, customer_id=1))
