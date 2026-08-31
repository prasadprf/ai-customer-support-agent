from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session


class ToolError(Exception):
    def __init__(self, message: str, code: str = "tool_error") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class AuthorizationError(ToolError):
    def __init__(self, message: str = "You are not allowed to access this resource") -> None:
        super().__init__(message, code="unauthorized")


class NotFoundError(ToolError):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(message, code="not_found")


class ConfirmationRequired(ToolError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="confirmation_required")


@dataclass
class ToolContext:
    customer_id: int
    role: str
    request_id: str
    db: Session
    confirmed: bool = False


@dataclass
class ToolResult:
    success: bool
    data: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    code: str | None = None
    pending_confirmation: bool = False

    def to_llm_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"success": self.success}
        if self.data:
            payload.update(self.data)
        if self.error:
            payload["error"] = self.error
        if self.code:
            payload["code"] = self.code
        if self.pending_confirmation:
            payload["pending_confirmation"] = True
        return payload


class BaseTool:
    name: str
    description: str
    args_model: type[BaseModel]
    destructive: bool = False

    def schema(self) -> dict[str, Any]:
        parameters = self.args_model.model_json_schema()
        parameters.pop("title", None)
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": parameters,
            },
        }

    def validate_args(self, arguments: dict[str, Any]) -> BaseModel:
        try:
            return self.args_model.model_validate(arguments)
        except ValidationError as exc:
            raise ToolError(f"Invalid arguments: {exc.errors()}", code="invalid_args") from exc

    def run(self, args: BaseModel, ctx: ToolContext) -> dict[str, Any]:
        raise NotImplementedError

    def assert_customer_access(self, ctx: ToolContext, customer_id: int) -> None:
        if ctx.role == "agent":
            return
        if ctx.customer_id != customer_id:
            raise AuthorizationError("You cannot access another customer's data")
