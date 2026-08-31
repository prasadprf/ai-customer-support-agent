from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.db.repositories import CustomerRepository
from app.tools.base import BaseTool, NotFoundError, ToolContext


class GetCustomerArgs(BaseModel):
    customer_id: int = Field(ge=1, description="The customer id to look up")


class GetCustomerTool(BaseTool):
    name = "get_customer"
    description = "Look up a customer's profile by id. Customers may only view their own profile."
    args_model = GetCustomerArgs

    def run(self, args: GetCustomerArgs, ctx: ToolContext) -> dict[str, Any]:  # type: ignore[override]
        self.assert_customer_access(ctx, args.customer_id)
        customer = CustomerRepository(ctx.db).get(args.customer_id)
        if customer is None:
            raise NotFoundError("Customer not found")
        return {
            "id": customer.id,
            "name": customer.name,
            "email": customer.email,
        }
