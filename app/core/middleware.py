from __future__ import annotations

import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

from app.core.logging import get_logger
from app.core.rate_limit import RateLimitExceeded, build_rate_limiter
from app.core.security import AuthError, decode_access_token

logger = get_logger(__name__)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach a request_id and enforce a coarse per-user/IP rate limit."""

    def __init__(self, app) -> None:
        super().__init__(app)
        self._limiter = build_rate_limiter()

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        request.state.request_id = request_id
        request.state.user_id = None

        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            try:
                user = decode_access_token(auth.split(" ", 1)[1])
                request.state.user_id = user.customer_id
            except AuthError:
                pass

        if request.url.path not in {"/health", "/docs", "/openapi.json", "/redoc"}:
            key = (
                f"user:{request.state.user_id}"
                if request.state.user_id is not None
                else f"ip:{request.client.host if request.client else 'unknown'}"
            )
            try:
                self._limiter.check(key)
            except RateLimitExceeded:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded"},
                    headers={"X-Request-ID": request_id},
                )

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response
