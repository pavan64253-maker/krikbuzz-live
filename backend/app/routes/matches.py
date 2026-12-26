from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.models import AICommentary, Ball, Innings, Match

router = APIRouter(
    prefix="/api/matches",
    tags=["Matches"],
)


# GET ALL MATCHES (latest cycle per match)
@router.get("")
def get_matches(db: Session = Depends(get_db)):
    matches = db.query(Match).all()
    result = []

    for match in matches:
        latest_cycle = (
            db.query(func.max(Innings.cycle_number))
            .filter(Innings.match_id == match.id)
            .scalar()
        )

        innings_list = []
        if latest_cycle is not None:
            innings_list = (
                db.query(Innings)
                .filter(
                    Innings.match_id == match.id,
                    Innings.cycle_number == latest_cycle,
                )
                .order_by(Innings.innings_number.asc())
                .all()
            )

        innings_data = []

        for innings in innings_list:
            overs = f"{innings.legal_balls // 6}.{innings.legal_balls % 6}"
            run_rate = (
                round(innings.total_runs / (innings.legal_balls / 6), 2)
                if innings.legal_balls > 0
                else 0
            )

            innings_data.append(
                {
                    "innings": innings.innings_number,
                    "innings_id": innings.id,
                    "cycle_number": innings.cycle_number,
                    "batting_team": innings.batting_team,
                    "runs": innings.total_runs,
                    "wickets": innings.wickets,
                    "legal_balls": innings.legal_balls,
                    "overs": overs,
                    "run_rate": run_rate,
                }
            )

        result.append(
            {
                "id": match.id,
                "team_a": match.team_a,
                "team_b": match.team_b,
                "status": match.status,
                "cycle_number": latest_cycle or 1,
                "innings": innings_data,
            }
        )

    return result


# GET BALL HISTORY
@router.get("/{match_id}/balls")
def get_match_balls(
    match_id: str,
    since: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    match = db.query(Match).filter(Match.id == match_id).first()

    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    rows = (
        db.query(Ball, Innings)
        .join(Innings, Ball.innings_id == Innings.id)
        .filter(
            Ball.match_id == match_id,
            Ball.seq > since,
        )
        .order_by(Ball.seq.asc())
        .all()
    )

    return {
        "balls": [
            {
                "seq": ball.seq,
                "innings_id": ball.innings_id,
                "cycle_number": innings.cycle_number,
                "batting_team": innings.batting_team,
                "over_number": ball.over_number,
                "ball_number": ball.ball_number,
                "batsman": ball.batsman,
                "bowler": ball.bowler,
                "runs": ball.runs,
                "extras": ball.extras,
                "extra_type": ball.extra_type,
                "is_legal": ball.is_legal,
                "is_wicket": ball.is_wicket,
            }
            for ball, innings in rows
        ]
    }


# GET SAVED AI COMMENTARY HISTORY
@router.get("/{match_id}/commentary")
def get_match_commentary(
    match_id: str,
    db: Session = Depends(get_db),
):
    match = db.query(Match).filter(Match.id == match_id).first()

    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    records = (
        db.query(AICommentary, Ball)
        .join(Ball, AICommentary.ball_id == Ball.id)
        .filter(Ball.match_id == match_id)
        .order_by(Ball.seq.desc())
        .limit(10)
        .all()
    )

    return {
        "commentary": [
            {
                "seq": ball.seq,
                "text": ai_record.commentary,
            }
            for ai_record, ball in records
        ]
    }
