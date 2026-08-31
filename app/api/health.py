from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.core.config import get_settings
from app.memory.store import RedisConversationStore, get_conversation_store

router = APIRouter(tags=["health"])


@router.get("/health")
def health(db: Session = Depends(db_session)) -> dict:
    settings = get_settings()
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    store = get_conversation_store()
    redis_mode = "redis" if isinstance(store, RedisConversationStore) else "memory"

    return {
        "status": "ok" if db_ok else "degraded",
        "db": "ok" if db_ok else "error",
        "redis": redis_mode,
        "llm": settings.llm_mode,
    }
