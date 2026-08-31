from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.db.repositories import OrderRepository
from app.tools.base import BaseTool, ToolContext
from app.tools.get_order import serialize_order


class GetCustomerOrdersArgs(BaseModel):
    customer_id: int = Field(ge=1, description="The customer whose orders should be listed")


class GetCustomerOrdersTool(BaseTool):
    name = "get_customer_orders"
    description = "List all orders for a customer. Customers may only list their own orders."
    args_model = GetCustomerOrdersArgs

    def run(self, args: GetCustomerOrdersArgs, ctx: ToolContext) -> dict[str, Any]:  # type: ignore[override]
        self.assert_customer_access(ctx, args.customer_id)
        orders = OrderRepository(ctx.db).list_for_customer(args.customer_id)
        return {"customer_id": args.customer_id, "orders": [serialize_order(o) for o in orders]}
