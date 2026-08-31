from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.db.repositories import FAQRepository
from app.tools.base import BaseTool, ToolContext


class SearchFAQArgs(BaseModel):
    query: str = Field(min_length=1, max_length=200, description="FAQ search text")


class SearchFAQTool(BaseTool):
    name = "search_faq"
    description = (
        "Search the FAQ knowledge base for shipping, returns, cancellation, and warranty."
    )
    args_model = SearchFAQArgs

    def run(self, args: SearchFAQArgs, ctx: ToolContext) -> dict[str, Any]:  # type: ignore[override]
        faqs = FAQRepository(ctx.db).search(args.query)
        return {
            "query": args.query,
            "results": [
                {"id": f.id, "question": f.question, "answer": f.answer, "category": f.category}
                for f in faqs
            ],
        }
