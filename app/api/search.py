from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from google.genai.errors import ServerError
from sqlalchemy.orm import Session

from app.core.embeddings import generate_embedding
from app.core.search_service import search_documents_semantic, search_people_sql
from app.db.database import get_db

router = APIRouter(prefix="/api/search", tags=["search"])


@router.get("")
async def search(
    q: str | None = None,
    name: str | None = None,
    location: str | None = None,
    db: Session = Depends(get_db),
) -> dict[str, list[dict[str, Any]]]:
    try:
        semantic_results = (
            await generate_embedding(q) if q and q.strip() else None
        )
    except ServerError as exc:
        raise HTTPException(
            status_code=503,
            detail="Semantic search is temporarily unavailable. Please retry shortly.",
            headers={"Retry-After": "30"},
        ) from exc

    return {
        "people": search_people_sql(db, name=name, location=location),
        "documents": (
            search_documents_semantic(db, semantic_results)
            if semantic_results is not None
            else []
        ),
    }
