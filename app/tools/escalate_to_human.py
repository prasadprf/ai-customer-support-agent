from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.db.repositories import TicketRepository
from app.tools.base import BaseTool, ConfirmationRequired, ToolContext


class EscalateToHumanArgs(BaseModel):
    reason: str = Field(min_length=5, max_length=2000, description="Why a human should take over")
    ticket_id: int | None = Field(default=None, description="Existing ticket to escalate")
    confirmed: bool = Field(
        default=False,
        description="Must be true. Ask the user to confirm before escalating.",
    )


class EscalateToHumanTool(BaseTool):
    name = "escalate_to_human"
    description = (
        "Escalate the conversation to a human support agent. Requires confirmation. "
        "Creates or updates a high-priority ticket."
    )
    args_model = EscalateToHumanArgs
    destructive = True

    def run(self, args: EscalateToHumanArgs, ctx: ToolContext) -> dict[str, Any]:  # type: ignore[override]
        if not (args.confirmed or ctx.confirmed):
            raise ConfirmationRequired(
                "Please confirm that you want to escalate this issue to a human agent."
            )

        tickets = TicketRepository(ctx.db)
        if args.ticket_id is not None:
            ticket = tickets.get(args.ticket_id)
            if ticket is None:
                ticket = tickets.create(
                    customer_id=ctx.customer_id,
                    subject="Escalation to human support",
                    description=args.reason,
                    priority="high",
                    status="escalated",
                )
            else:
                self.assert_customer_access(ctx, ticket.customer_id)
                ticket.status = "escalated"
                ticket.priority = "high"
                ticket.description = f"{ticket.description}\n\nEscalation: {args.reason}"
                ctx.db.commit()
                ctx.db.refresh(ticket)
        else:
            ticket = tickets.create(
                customer_id=ctx.customer_id,
                subject="Escalation to human support",
                description=args.reason,
                priority="high",
                status="escalated",
            )
        return {
            "escalated": True,
            "ticket_id": ticket.id,
            "status": ticket.status,
            "queue": "human_support",
        }
