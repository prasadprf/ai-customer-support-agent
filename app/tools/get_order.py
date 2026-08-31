from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.db.repositories import OrderRepository
from app.tools.base import BaseTool, NotFoundError, ToolContext


class GetOrderArgs(BaseModel):
    order_id: int = Field(ge=1, description="The order id to look up")


def serialize_order(order) -> dict[str, Any]:
    return {
        "id": order.id,
        "customer_id": order.customer_id,
        "status": order.status,
        "total": str(order.total),
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "items": [
            {"product_id": item.product_id, "quantity": item.quantity} for item in order.items
        ],
    }


class GetOrderTool(BaseTool):
    name = "get_order"
    description = (
        "Look up a single order by id, including status, total, and line items. "
        "Customers may only view their own orders."
    )
    args_model = GetOrderArgs

    def run(self, args: GetOrderArgs, ctx: ToolContext) -> dict[str, Any]:  # type: ignore[override]
        order = OrderRepository(ctx.db).get(args.order_id)
        if order is None:
            raise NotFoundError("Order not found")
        self.assert_customer_access(ctx, order.customer_id)
        return serialize_order(order)
