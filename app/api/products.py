from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import db_session, get_current_user
from app.core.security import TokenUser
from app.db.repositories import ProductRepository
from app.schemas.models import ProductOut

router = APIRouter(tags=["products"])


@router.get("/products", response_model=list[ProductOut])
def list_products(
    _user: TokenUser = Depends(get_current_user),
    db: Session = Depends(db_session),
) -> list[ProductOut]:
    return [ProductOut.model_validate(p) for p in ProductRepository(db).list()]
