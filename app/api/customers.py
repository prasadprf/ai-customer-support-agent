from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import db_session, get_current_user
from app.core.security import TokenUser, can_access_customer, create_access_token
from app.db.repositories import CustomerRepository
from app.schemas.models import CustomerOut, TokenRequest, TokenResponse

router = APIRouter(tags=["customers"])


@router.post("/auth/token", response_model=TokenResponse)
def issue_token(body: TokenRequest, db: Session = Depends(db_session)) -> TokenResponse:
    """Demo login: issue a JWT for a seeded customer. Not a production identity provider."""
    repo = CustomerRepository(db)
    customer = None
    if body.customer_id is not None:
        customer = repo.get(body.customer_id)
    elif body.email:
        customer = repo.get_by_email(body.email)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    token = create_access_token(customer.id, role=body.role)
    return TokenResponse(access_token=token, customer_id=customer.id, role=body.role)


@router.get("/customers", response_model=list[CustomerOut])
def list_customers(
    user: TokenUser = Depends(get_current_user),
    db: Session = Depends(db_session),
) -> list[CustomerOut]:
    if user.role != "agent":
        customer = CustomerRepository(db).get(user.customer_id)
        if customer is None:
            raise HTTPException(status_code=404, detail="Customer not found")
        return [CustomerOut.model_validate(customer)]
    return [CustomerOut.model_validate(c) for c in CustomerRepository(db).list()]


@router.get("/customers/{customer_id}", response_model=CustomerOut)
def get_customer(
    customer_id: int,
    user: TokenUser = Depends(get_current_user),
    db: Session = Depends(db_session),
) -> CustomerOut:
    if not can_access_customer(user, customer_id):
        raise HTTPException(status_code=403, detail="Forbidden")
    customer = CustomerRepository(db).get(customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return CustomerOut.model_validate(customer)
