from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.db.repositories import ProductRepository
from app.tools.base import BaseTool, NotFoundError, ToolContext


class CheckProductStockArgs(BaseModel):
    product_id: int = Field(ge=1, description="The product id to check")


class CheckProductStockTool(BaseTool):
    name = "check_product_stock"
    description = "Check whether a product is in stock and how many units remain."
    args_model = CheckProductStockArgs

    def run(self, args: CheckProductStockArgs, ctx: ToolContext) -> dict[str, Any]:  # type: ignore[override]
        product = ProductRepository(ctx.db).get(args.product_id)
        if product is None:
            raise NotFoundError("Product not found")
        return {
            "product_id": product.id,
            "name": product.name,
            "stock": product.stock,
            "available": product.stock > 0,
            "price": str(product.price),
        }
