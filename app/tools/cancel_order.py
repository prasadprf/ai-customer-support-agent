from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.db.repositories import OrderRepository, ProductRepository
from app.tools.base import BaseTool, ConfirmationRequired, NotFoundError, ToolContext

CANCELLABLE_STATUSES = {"pending", "processing"}


def as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


def cancellation_blocked_reason(order, cutoff_hours: int | None = None) -> str | None:
    hours = cutoff_hours if cutoff_hours is not None else get_settings().cancel_cutoff_hours
    if order.status == "cancelled":
        return "Order is already cancelled"
    if order.status not in CANCELLABLE_STATUSES:
        return f"Orders with status '{order.status}' cannot be cancelled"
    created = as_utc(order.created_at)
    cutoff = datetime.now(UTC) - timedelta(hours=hours)
    if created < cutoff:
        return f"Cancellation window of {hours} hours has expired"
    return None


class CancelOrderArgs(BaseModel):
    order_id: int = Field(ge=1, description="The order to cancel")
    confirmed: bool = Field(
        default=False,
        description="Must be true. Destructive action; ask the user to confirm first.",
    )


class CancelOrderTool(BaseTool):
    name = "cancel_order"
    description = (
        "Cancel an eligible order. Requires explicit confirmation. "
        "Orders cannot be cancelled after they ship or after the cutoff window."
    )
    args_model = CancelOrderArgs
    destructive = True

    def run(self, args: CancelOrderArgs, ctx: ToolContext) -> dict[str, Any]:  # type: ignore[override]
        order = OrderRepository(ctx.db).get(args.order_id)
        if order is None:
            raise NotFoundError("Order not found")
        self.assert_customer_access(ctx, order.customer_id)

        if not (args.confirmed or ctx.confirmed):
            raise ConfirmationRequired(
                f"Please confirm that you want to cancel order {order.id}."
            )

        reason = cancellation_blocked_reason(order)
        if reason:
            return {
                "order_id": order.id,
                "cancelled": False,
                "reason": reason,
                "status": order.status,
            }

        order.status = "cancelled"
        products = ProductRepository(ctx.db)
        for item in order.items:
            product = products.get(item.product_id)
            if product is not None:
                product.stock += item.quantity
        ctx.db.commit()
        ctx.db.refresh(order)
        return {
            "order_id": order.id,
            "cancelled": True,
            "status": order.status,
        }
