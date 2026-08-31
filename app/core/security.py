from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from jwt import InvalidTokenError

from app.core.config import get_settings


class AuthError(Exception):
    pass


@dataclass(frozen=True)
class TokenUser:
    customer_id: int
    role: str = "customer"


def create_access_token(customer_id: int, role: str = "customer") -> str:
    settings = get_settings()
    expire = datetime.now(UTC) + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {"sub": str(customer_id), "role": role, "exp": expire}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> TokenUser:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except InvalidTokenError as exc:
        raise AuthError("Invalid or expired token") from exc
    sub = payload.get("sub")
    if sub is None:
        raise AuthError("Token missing subject")
    try:
        customer_id = int(sub)
    except (TypeError, ValueError) as exc:
        raise AuthError("Token subject is not a customer id") from exc
    role = str(payload.get("role") or "customer")
    return TokenUser(customer_id=customer_id, role=role)


def can_access_customer(user: TokenUser, customer_id: int) -> bool:
    """Support agents may act across customers; customers only see themselves."""
    if user.role == "agent":
        return True
    return user.customer_id == customer_id
