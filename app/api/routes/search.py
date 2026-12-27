
from fastapi import APIRouter, HTTPException, Query

from app.rag.vector_store import search_documents

router = APIRouter(prefix="/search", tags=["RAG Search"])


@router.get("/documents")
def search_uploaded_documents(
    application_id: int,
    query: str = Query(..., min_length=3, max_length=1000),
    top_k: int = Query(default=5, ge=1, le=10),
):
    try:
        results = search_documents(
            query=query,
            application_id=application_id,
            top_k=top_k,
        )

        matches = []

        if results["documents"] and results["documents"][0]:
            for index, content in enumerate(results["documents"][0]):
                matches.append({
                    "content": content,
                    "metadata": results["metadatas"][0][index],
                    "distance": results["distances"][0][index],
                })

        return {
            "query": query,
            "application_id": application_id,
            "matches_found": len(matches),
            "results": matches,
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Document search failed",
        )
