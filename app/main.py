from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.api.chat import router as chat_router
from app.api.customers import router as customers_router
from app.api.health import router as health_router
from app.api.orders import router as orders_router
from app.api.products import router as products_router
from app.api.tickets import router as tickets_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.db.seed import seed_if_empty
from app.db.session import get_session_factory, init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    init_db()
    if settings.seed_on_startup:
        db = get_session_factory()()
        try:
            seed_if_empty(db)
        finally:
            db.close()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI Customer Support Agent",
        description="Support agent with real LLM tool/function calling.",
        version=__version__,
        lifespan=lifespan,
    )
    app.add_middleware(RequestContextMiddleware)
    app.include_router(health_router)
    app.include_router(customers_router)
    app.include_router(chat_router)
    app.include_router(orders_router)
    app.include_router(tickets_router)
    app.include_router(products_router)
    return app


app = create_app()
