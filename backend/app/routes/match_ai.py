from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.services.innings_summary_service import generate_innings_summary
from app.services.match_ai_service import ask_match_ai

router = APIRouter(
    prefix="/api/matches",
    tags=["Match AI"],
)


class MatchQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=300)


@router.post("/{match_id}/ask")
def ask_question(
    match_id: str,
    data: MatchQuestion,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    answer = ask_match_ai(db, match_id, data.question)

    if answer == "Match not found.":
        raise HTTPException(status_code=404, detail=answer)

    return {
        "question": data.question,
        "answer": answer,
    }


@router.get("/{match_id}/summary")
def get_innings_summary(
    match_id: str,
    cycle: int | None = Query(None, ge=1),
    db: Session = Depends(get_db),
):
    """Return a grounded 3-highlight AI summary for the latest or requested cycle."""
    summary = generate_innings_summary(db, match_id, cycle)
    if not summary:
        raise HTTPException(status_code=404, detail="Match summary unavailable")
    return summary
