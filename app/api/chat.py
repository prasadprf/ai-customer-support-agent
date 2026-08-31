from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.agent.conversation_manager import ConversationManager
from app.api.deps import db_session, get_current_user
from app.core.security import TokenUser
from app.schemas.models import ChatRequest, ChatResponse

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(
    body: ChatRequest,
    request: Request,
    user: TokenUser = Depends(get_current_user),
    db: Session = Depends(db_session),
) -> ChatResponse:
    manager = ConversationManager(db=db)
    request_id = getattr(request.state, "request_id", None) or str(uuid4())
    result = manager.handle(
        customer_id=user.customer_id,
        role=user.role,
        message=body.message,
        request_id=request_id,
        conversation_id=body.conversation_id,
        confirmed=body.confirmed,
    )
    return ChatResponse(**result)
