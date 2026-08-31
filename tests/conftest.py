from __future__ import annotations

import os

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("REDIS_URL", "")
os.environ.setdefault("OPENAI_API_KEY", "")
os.environ.setdefault("JWT_SECRET", "test-secret-key-for-unit-tests-only")
os.environ.setdefault("SEED_ON_STARTUP", "true")
os.environ["RATE_LIMIT_REQUESTS"] = "10000"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_access_token
from app.db.session import get_session_factory, reset_engine
from app.memory.store import reset_conversation_store

get_settings.cache_clear()


@pytest.fixture
def db() -> Session:
    get_settings.cache_clear()
    reset_engine()
    reset_conversation_store()
    from app.db.seed import seed_if_empty
    from app.db.session import init_db

    init_db()
    session = get_session_factory()()
    seed_if_empty(session)
    try:
        yield session
    finally:
        session.close()
        reset_engine()
        reset_conversation_store()


@pytest.fixture
def client() -> TestClient:
    get_settings.cache_clear()
    reset_engine()
    reset_conversation_store()
    from app.main import create_app

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
    reset_engine()
    reset_conversation_store()


@pytest.fixture
def alice_headers() -> dict[str, str]:
    token = create_access_token(customer_id=1, role="customer")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def bob_headers() -> dict[str, str]:
    token = create_access_token(customer_id=2, role="customer")
    return {"Authorization": f"Bearer {token}"}
