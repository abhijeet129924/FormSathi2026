"""Controlled MCP tools for local FormSathi agent integrations.

Run locally with:

    uv run python -m app.mcp_server

The server uses stdio and exposes only bounded application-scoped tools. It does
not expose arbitrary SQL, filesystem access, or raw credentials.
"""

from mcp.server.mcpserver import MCPServer

from app.db.database import SessionLocal
from app.db.models import ChecklistItem, Document
from app.rag.vector_store import search_documents


mcp = MCPServer(
    "formsathi",
    description="Controlled tools for the FormSathi application assistant",
)


@mcp.tool()
def retrieve_application_documents(
    application_id: int,
    query: str,
    top_k: int = 5,
) -> dict:
    """Retrieve relevant indexed document chunks for one application."""

    if application_id <= 0 or len(query.strip()) < 3:
        raise ValueError("application_id must be positive and query must have 3 characters")
    results = search_documents(query=query, application_id=application_id, top_k=min(top_k, 10))
    return {
        "documents": results.get("documents", [[]])[0],
        "metadatas": results.get("metadatas", [[]])[0],
        "distances": results.get("distances", [[]])[0],
    }


@mcp.tool()
def get_application_checklist(application_id: int) -> list[dict]:
    """Read checklist status for one application."""

    if application_id <= 0:
        raise ValueError("application_id must be positive")
    with SessionLocal() as db:
        items = (
            db.query(ChecklistItem)
            .filter(ChecklistItem.application_id == application_id)
            .order_by(ChecklistItem.id.asc())
            .all()
        )
        return [
            {
                "id": item.id,
                "document_name": item.document_name,
                "required": item.required,
                "is_available": item.is_available,
            }
            for item in items
        ]


@mcp.tool()
def list_application_documents(application_id: int) -> list[dict]:
    """List document metadata without returning local file paths."""

    if application_id <= 0:
        raise ValueError("application_id must be positive")
    with SessionLocal() as db:
        documents = (
            db.query(Document)
            .filter(Document.application_id == application_id)
            .order_by(Document.created_at.asc())
            .all()
        )
        return [
            {
                "id": document.id,
                "filename": document.filename,
                "document_type": document.document_type,
                "extraction_status": document.extraction_status,
            }
            for document in documents
        ]


if __name__ == "__main__":
    mcp.run(transport="stdio")
