from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import db_session, get_current_user
from app.core.security import TokenUser, can_access_customer
from app.db.repositories import OrderRepository
from app.schemas.models import OrderOut

router = APIRouter(tags=["orders"])


@router.get("/orders", response_model=list[OrderOut])
def list_orders(
    user: TokenUser = Depends(get_current_user),
    db: Session = Depends(db_session),
) -> list[OrderOut]:
    repo = OrderRepository(db)
    orders = repo.list_all() if user.role == "agent" else repo.list_for_customer(user.customer_id)
    return [OrderOut.model_validate(o) for o in orders]


@router.get("/orders/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int,
    user: TokenUser = Depends(get_current_user),
    db: Session = Depends(db_session),
) -> OrderOut:
    order = OrderRepository(db).get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if not can_access_customer(user, order.customer_id):
        raise HTTPException(status_code=403, detail="Forbidden")
    return OrderOut.model_validate(order)
