from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import db_session, get_current_user
from app.core.security import TokenUser, can_access_customer
from app.db.repositories import TicketRepository
from app.schemas.models import TicketCreate, TicketOut

router = APIRouter(tags=["tickets"])


@router.get("/tickets", response_model=list[TicketOut])
def list_tickets(
    user: TokenUser = Depends(get_current_user),
    db: Session = Depends(db_session),
) -> list[TicketOut]:
    repo = TicketRepository(db)
    tickets = repo.list_all() if user.role == "agent" else repo.list_for_customer(user.customer_id)
    return [TicketOut.model_validate(t) for t in tickets]


@router.get("/tickets/{ticket_id}", response_model=TicketOut)
def get_ticket(
    ticket_id: int,
    user: TokenUser = Depends(get_current_user),
    db: Session = Depends(db_session),
) -> TicketOut:
    ticket = TicketRepository(db).get(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    if not can_access_customer(user, ticket.customer_id):
        raise HTTPException(status_code=403, detail="Forbidden")
    return TicketOut.model_validate(ticket)


@router.post("/tickets", response_model=TicketOut, status_code=201)
def create_ticket(
    body: TicketCreate,
    user: TokenUser = Depends(get_current_user),
    db: Session = Depends(db_session),
) -> TicketOut:
    ticket = TicketRepository(db).create(
        customer_id=user.customer_id,
        subject=body.subject,
        description=body.description,
        priority=body.priority,
    )
    return TicketOut.model_validate(ticket)
