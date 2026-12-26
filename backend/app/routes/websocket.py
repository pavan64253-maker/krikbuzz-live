from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.database.connection import SessionLocal
from app.models.models import Ball, Innings, Match
from app.services.simulator import serialize_ball_event
from app.services.websocket_manager import manager

router = APIRouter()


@router.websocket("/ws")
async def match_websocket(
    websocket: WebSocket,
    matchId: str,
    since: int = 0,
):
    connected = False

    try:
        if since < 0:
            await websocket.close(code=1008)
            return

        # Verify match exists and immediately return the DB connection to the pool
        check_db = SessionLocal()
        try:
            match_exists = (
                check_db.query(Match.id).filter(Match.id == matchId).first()
                is not None
            )
        finally:
            check_db.close()

        if not match_exists:
            await websocket.close(code=1008)
            return

        def fetch_missed_balls() -> list[dict]:
            replay_db = SessionLocal()
            try:
                rows = (
                    replay_db.query(Ball, Innings)
                    .join(Innings, Ball.innings_id == Innings.id)
                    .filter(
                        Ball.match_id == matchId,
                        Ball.seq > since,
                    )
                    .order_by(Ball.seq.asc())
                    .all()
                )
                return [
                    serialize_ball_event(ball, innings)
                    for ball, innings in rows
                ]
            finally:
                replay_db.close()

        connected = await manager.connect_and_replay(
            match_id=matchId,
            websocket=websocket,
            since=since,
            fetch_missed_balls=fetch_missed_balls,
        )

        if not connected:
            return

        while True:
            await websocket.receive_text()

    except WebSocketDisconnect:
        pass

    except Exception as error:
        print("WebSocket error:", error)

    finally:
        if connected:
            await manager.disconnect(matchId, websocket)
