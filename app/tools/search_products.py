from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.db.repositories import ProductRepository
from app.tools.base import BaseTool, ToolContext


class SearchProductsArgs(BaseModel):
    query: str = Field(min_length=1, max_length=100, description="Product name search text")


class SearchProductsTool(BaseTool):
    name = "search_products"
    description = "Search the product catalog by name. Returns matching products and stock."
    args_model = SearchProductsArgs

    def run(self, args: SearchProductsArgs, ctx: ToolContext) -> dict[str, Any]:  # type: ignore[override]
        products = ProductRepository(ctx.db).search(args.query)
        return {
            "query": args.query,
            "products": [
                {
                    "id": p.id,
                    "name": p.name,
                    "price": str(p.price),
                    "stock": p.stock,
                    "available": p.stock > 0,
                }
                for p in products
            ],
        }
