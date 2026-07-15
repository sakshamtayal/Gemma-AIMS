from typing import Dict, Any
from packages.domain import Case
from packages.workflow.tools.base import BaseTool
from packages.workflow.tool_registry import ToolResult
from packages.rag.interfaces import RetrievalEngine, RAGQuery


class SearchJudgmentsTool(BaseTool):
    name = "search_judgments"
    description = "Search the legal corpus for relevant judicial precedents and court judgments."
    parameters = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "The search query or precedent description"},
            "jurisdiction": {"type": "string", "description": "The expected jurisdiction", "default": "IN"},
            "max_results": {"type": "integer", "description": "Max results to return", "default": 5}
        },
        "required": ["query"]
    }
    requires_shieldai = False
    is_readonly = True
    timeout_s = 30.0

    def __init__(self, retrieval_engine: RetrievalEngine):
        self._retrieval_engine = retrieval_engine

    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        try:
            query_str = params["query"]
            jurisdiction = params.get("jurisdiction", case.jurisdiction.value if hasattr(case.jurisdiction, "value") else str(case.jurisdiction))
            max_results = params.get("max_results", 5)

            rag_query = RAGQuery(
                text=query_str,
                jurisdiction=jurisdiction,
                max_results=max_results
            )

            chunks = await self._retrieval_engine.retrieve_relevant_contexts(rag_query)
            if not chunks:
                return ToolResult(tool_name=self.name, success=True, output="No judicial precedents found matching the query.")
            
            output_parts = []
            for chunk in chunks:
                ref = chunk.metadata.get("hierarchy", "") or chunk.title
                output_parts.append(f"[{chunk.chunk_id}] {ref}\nContent: {chunk.content}")
            
            return ToolResult(
                tool_name=self.name,
                success=True,
                output="\n\n".join(output_parts)
            )
        except Exception as e:
            return ToolResult(
                tool_name=self.name,
                success=False,
                output="",
                error_message=f"Search failed: {type(e).__name__}: {str(e)}"
            )
