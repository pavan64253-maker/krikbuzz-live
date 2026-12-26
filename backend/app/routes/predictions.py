from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models.models import Ball, Innings, Match, Prediction, User
from app.schemas.prediction import PredictionRequest

router = APIRouter(
    prefix="/api/matches",
    tags=["Predictions"],
)


# Submit prediction for the active cycle's upcoming over
@router.post("/{match_id}/predictions")
def submit_prediction(
    match_id: str,
    data: PredictionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    match = db.query(Match).filter(Match.id == match_id).first()

    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    if match.status != "live":
        raise HTTPException(
            status_code=400,
            detail="Predictions are closed for this match",
        )

    innings = (
        db.query(Innings)
        .filter(
            Innings.match_id == match_id,
            Innings.innings_number == data.innings,
        )
        .order_by(Innings.cycle_number.desc(), Innings.id.desc())
        .first()
    )

    if not innings:
        raise HTTPException(status_code=404, detail="Innings not found")

    if innings.legal_balls >= 120 or innings.wickets >= 10:
        raise HTTPException(
            status_code=400,
            detail="Innings completed. Predictions are closed.",
        )

    current_over = (innings.legal_balls // 6) + 1

    if data.over != current_over:
        raise HTTPException(
            status_code=400,
            detail=f"Prediction is allowed only for over {current_over}",
        )

    # Lock once the first delivery of that over (legal or illegal) begins
    over_started = (
        db.query(Ball.id)
        .filter(
            Ball.innings_id == innings.id,
            Ball.over_number == current_over,
        )
        .first()
    )

    if over_started:
        raise HTTPException(
            status_code=400,
            detail="Prediction is locked because the over has started",
        )

    existing = (
        db.query(Prediction)
        .filter(
            Prediction.user_id == current_user.id,
            Prediction.match_id == match_id,
            Prediction.cycle_number == innings.cycle_number,
            Prediction.innings == data.innings,
            Prediction.over == data.over,
        )
        .first()
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Prediction already submitted for this over",
        )

    prediction = Prediction(
        user_id=current_user.id,
        match_id=match_id,
        cycle_number=innings.cycle_number,
        innings=data.innings,
        over=data.over,
        bucket=data.bucket,
    )

    try:
        db.add(prediction)
        db.commit()
        db.refresh(prediction)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Prediction already submitted for this over",
        )

    return {
        "message": "Prediction submitted successfully",
        "prediction_id": prediction.id,
        "cycle_number": prediction.cycle_number,
        "innings": prediction.innings,
        "over": prediction.over,
        "bucket": prediction.bucket,
    }


# Get leaderboard (aggregated across all cycles)
@router.get("/{match_id}/leaderboard")
def get_leaderboard(
    match_id: str,
    db: Session = Depends(get_db),
):
    match = db.query(Match).filter(Match.id == match_id).first()

    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    results = (
        db.query(
            User.id,
            User.name,
            func.sum(Prediction.points).label("total_points"),
        )
        .join(Prediction, Prediction.user_id == User.id)
        .filter(Prediction.match_id == match_id)
        .group_by(User.id, User.name)
        .order_by(
            func.sum(Prediction.points).desc(),
            User.name.asc(),
        )
        .all()
    )

    leaderboard = [
        {
            "rank": rank,
            "user_id": user.id,
            "name": user.name,
            "points": int(user.total_points or 0),
        }
        for rank, user in enumerate(results, start=1)
    ]

    return {"leaderboard": leaderboard}
