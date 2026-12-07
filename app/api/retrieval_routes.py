"""Chunk retrieval API (session auth, RBAC-filtered, no LLM)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies.auth import get_current_user
from app.dependencies.csrf import verify_csrf
from app.dependencies.database import get_db
from app.schemas.retrieval import RetrievalQueryRequest, RetrievalQueryResponse
from app.schemas.user_context import UserContext
from app.services.retrieval import retrieve_chunks_for_user

router = APIRouter(prefix="/api/retrieval", tags=["retrieval"])


@router.post("/query", dependencies=[Depends(verify_csrf)])
def query_documents(
    body: RetrievalQueryRequest,
    db: Session = Depends(get_db),
    user: UserContext = Depends(get_current_user),
) -> RetrievalQueryResponse:
    """Return chunks matching the query within the caller's document access policy."""
    result = retrieve_chunks_for_user(db, user=user, query=body.query)
    return result.response