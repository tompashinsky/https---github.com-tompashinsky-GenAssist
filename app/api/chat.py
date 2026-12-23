from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from google.genai.errors import ServerError
from sqlalchemy.orm import Session

from app.core.agent import run_research_agent
from app.db.database import get_db
from app.schemas.chat import ChatRequest

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("")
async def chat(
    request: ChatRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        return await run_research_agent(db, request.message)
    except ServerError as exc:
        raise HTTPException(
            status_code=503,
            detail="Research assistance is temporarily unavailable. Please retry shortly.",
            headers={"Retry-After": "30"},
        ) from exc
