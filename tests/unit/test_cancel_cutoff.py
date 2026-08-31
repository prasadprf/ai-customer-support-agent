from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.db.models import Order
from app.tools.base import ToolContext
from app.tools.cancel_order import CancelOrderArgs, CancelOrderTool, cancellation_blocked_reason


def _ctx(db, confirmed: bool = True) -> ToolContext:
    return ToolContext(
        customer_id=1, role="customer", request_id="test", db=db, confirmed=confirmed
    )


def test_shipped_order_cannot_be_cancelled(db):
    tool = CancelOrderTool()
    result = tool.run(CancelOrderArgs(order_id=2, confirmed=True), _ctx(db))
    assert result["cancelled"] is False
    assert "status" in result["reason"].lower() or "shipped" in result["reason"].lower()


def test_pending_order_past_cutoff_cannot_be_cancelled(db):
    old = Order(
        customer_id=1,
        status="pending",
        total=Decimal("10.00"),
        created_at=datetime.now(UTC) - timedelta(hours=48),
    )
    db.add(old)
    db.commit()
    db.refresh(old)
    result = CancelOrderTool().run(CancelOrderArgs(order_id=old.id, confirmed=True), _ctx(db))
    assert result["cancelled"] is False
    assert "window" in result["reason"].lower() or "expired" in result["reason"].lower()


def test_recent_pending_order_is_cancellable(db):
    result = CancelOrderTool().run(CancelOrderArgs(order_id=1, confirmed=True), _ctx(db))
    assert result["cancelled"] is True
    assert result["status"] == "cancelled"


def test_cutoff_helper_uses_status_and_age():
    class _Order:
        status = "pending"
        created_at = datetime.now(UTC) - timedelta(hours=2)

    assert cancellation_blocked_reason(_Order(), cutoff_hours=24) is None

    _Order.status = "shipped"
    assert cancellation_blocked_reason(_Order(), cutoff_hours=24) is not None
