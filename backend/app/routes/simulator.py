from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_admin
from app.database.connection import get_db
from app.models.models import Match, User
from app.services.simulator import (
    pause_simulator,
    resume_simulator,
    start_simulator_task,
)

router = APIRouter(
    prefix="/api/matches",
    tags=["Simulator"],
)


# PAUSE SIMULATOR (Admin only)
@router.post("/{match_id}/pause")
def pause_match_simulator(
    match_id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    match = db.query(Match).filter(Match.id == match_id).first()

    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    pause_simulator()

    return {
        "message": "Simulator paused successfully",
        "match_id": match_id,
        "paused": True,
    }


# RESUME SIMULATOR (Admin only)
@router.post("/{match_id}/resume")
async def resume_match_simulator(
    match_id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    match = db.query(Match).filter(Match.id == match_id).first()

    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    resume_simulator()
    start_simulator_task()

    return {
        "message": "Simulator resumed successfully",
        "match_id": match_id,
        "paused": False,
    }


# REQUIRED ADMIN SIMULATE ENDPOINT
@router.post("/{match_id}/simulate")
async def simulate_match(
    match_id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    match = db.query(Match).filter(Match.id == match_id).first()

    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    resume_simulator()
    start_simulator_task()

    return {
        "message": "Match simulator is running",
        "match_id": match_id,
        "paused": False,
    }
