from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.db.repositories import CustomerRepository, TicketRepository
from app.tools.base import BaseTool, NotFoundError, ToolContext


class CreateSupportTicketArgs(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=5000)
    priority: Literal["low", "medium", "high", "urgent"] = "medium"
    customer_id: int | None = Field(
        default=None, description="Defaults to the authenticated customer"
    )


class CreateSupportTicketTool(BaseTool):
    name = "create_support_ticket"
    description = "Open a support ticket for the authenticated customer."
    args_model = CreateSupportTicketArgs

    def run(self, args: CreateSupportTicketArgs, ctx: ToolContext) -> dict[str, Any]:  # type: ignore[override]
        customer_id = args.customer_id or ctx.customer_id
        self.assert_customer_access(ctx, customer_id)
        if CustomerRepository(ctx.db).get(customer_id) is None:
            raise NotFoundError("Customer not found")
        ticket = TicketRepository(ctx.db).create(
            customer_id=customer_id,
            subject=args.subject,
            description=args.description,
            priority=args.priority,
        )
        return {
            "ticket_id": ticket.id,
            "status": ticket.status,
            "priority": ticket.priority,
            "subject": ticket.subject,
        }
