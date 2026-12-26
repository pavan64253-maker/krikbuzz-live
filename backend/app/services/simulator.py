import asyncio
import random

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.connection import SessionLocal
from app.models.models import AICommentary, Ball, Innings, Match
from app.services.commentary_service import generate_commentary
from app.services.innings_summary_service import generate_innings_summary
from app.services.prediction_service import score_predictions
from app.services.websocket_manager import manager


MATCH_ID = "demo"

MAX_OVERS = 20
MAX_WICKETS = 10
SIMULATOR_INTERVAL = 3

INDIA_BATSMEN = [
    "Rohit Sharma",
    "Virat Kohli",
    "Shubman Gill",
    "Suryakumar Yadav",
    "Hardik Pandya",
    "KL Rahul",
    "Rishabh Pant",
    "Ravindra Jadeja",
    "Jasprit Bumrah",
    "Mohammed Siraj",
    "Arshdeep Singh",
]

AUSTRALIA_BOWLERS = [
    "Mitchell Starc",
    "Pat Cummins",
    "Josh Hazlewood",
    "Adam Zampa",
    "Glenn Maxwell",
]

OUTCOMES = [
    {"runs": 0, "extras": 0, "extra_type": None, "legal": True, "wicket": False},
    {"runs": 1, "extras": 0, "extra_type": None, "legal": True, "wicket": False},
    {"runs": 2, "extras": 0, "extra_type": None, "legal": True, "wicket": False},
    {"runs": 3, "extras": 0, "extra_type": None, "legal": True, "wicket": False},
    {"runs": 4, "extras": 0, "extra_type": None, "legal": True, "wicket": False},
    {"runs": 6, "extras": 0, "extra_type": None, "legal": True, "wicket": False},
    {"runs": 0, "extras": 1, "extra_type": "wide", "legal": False, "wicket": False},
    {"runs": 0, "extras": 1, "extra_type": "no_ball", "legal": False, "wicket": False},
    {"runs": 0, "extras": 0, "extra_type": None, "legal": True, "wicket": False},
    {"runs": 0, "extras": 0, "extra_type": None, "legal": True, "wicket": True},
]

simulator_paused = False
_simulator_task: asyncio.Task | None = None


def pause_simulator() -> None:
    global simulator_paused
    simulator_paused = True
    print("Simulator paused.")


def resume_simulator() -> None:
    global simulator_paused
    simulator_paused = False
    print("Simulator resumed.")


def is_simulator_paused() -> bool:
    return simulator_paused


def is_simulator_running() -> bool:
    return _simulator_task is not None and not _simulator_task.done()


def start_simulator_task() -> asyncio.Task:
    """Start the background simulator task once, preventing duplicates."""
    global _simulator_task
    if _simulator_task is None or _simulator_task.done():
        _simulator_task = asyncio.create_task(run_ball_simulator())
        print("Ball simulator task started.")
    return _simulator_task


async def stop_simulator_task() -> None:
    """Gracefully stop the background simulator task."""
    global _simulator_task
    if _simulator_task is not None and not _simulator_task.done():
        _simulator_task.cancel()
        try:
            await _simulator_task
        except asyncio.CancelledError:
            print("Ball simulator stopped during server shutdown.")
    _simulator_task = None


def get_latest_innings(db: Session, match_id: str = MATCH_ID) -> Innings | None:
    return (
        db.query(Innings)
        .filter(Innings.match_id == match_id)
        .order_by(Innings.cycle_number.desc(), Innings.id.desc())
        .first()
    )


def initialize_demo_match(db: Session) -> Innings:
    """Ensure the permanent `demo` India vs Australia match and Cycle 1 innings exist."""
    match = db.query(Match).filter(Match.id == MATCH_ID).first()

    if not match:
        match = Match(
            id=MATCH_ID,
            team_a="India",
            team_b="Australia",
            status="live",
        )
        db.add(match)
        try:
            db.commit()
            db.refresh(match)
        except IntegrityError:
            db.rollback()
            match = db.query(Match).filter(Match.id == MATCH_ID).first()

    innings = get_latest_innings(db, MATCH_ID)

    if not innings:
        innings = Innings(
            match_id=MATCH_ID,
            cycle_number=1,
            innings_number=1,
            batting_team="India",
            total_runs=0,
            wickets=0,
            legal_balls=0,
        )
        db.add(innings)
        try:
            db.commit()
            db.refresh(innings)
        except IntegrityError:
            db.rollback()
            innings = get_latest_innings(db, MATCH_ID)

    return innings


def start_new_demo_cycle(db: Session) -> Innings:
    """Create the next cycle innings while preserving all previous cycles' records."""
    match = db.query(Match).filter(Match.id == MATCH_ID).first()

    if not match:
        match = Match(
            id=MATCH_ID,
            team_a="India",
            team_b="Australia",
            status="live",
        )
        db.add(match)
    else:
        match.status = "live"

    db.commit()

    max_cycle = (
        db.query(func.max(Innings.cycle_number))
        .filter(Innings.match_id == MATCH_ID)
        .scalar()
    )
    next_cycle = (max_cycle or 0) + 1

    innings = Innings(
        match_id=MATCH_ID,
        cycle_number=next_cycle,
        innings_number=1,
        batting_team="India",
        total_runs=0,
        wickets=0,
        legal_balls=0,
    )

    try:
        db.add(innings)
        db.commit()
        db.refresh(innings)
        print(f"New demo match cycle started: cycle #{next_cycle}.")
        return innings
    except IntegrityError:
        db.rollback()
        existing = get_latest_innings(db, MATCH_ID)
        if existing:
            return existing
        raise


def simulate_one_ball(db: Session) -> tuple[Ball, Innings] | None:
    """Generate and persist one ball for the current cycle of the demo match."""
    innings = get_latest_innings(db, MATCH_ID)

    if not innings:
        innings = initialize_demo_match(db)

    match = db.query(Match).filter(Match.id == MATCH_ID).first()

    if not match:
        return None

    if innings.legal_balls >= MAX_OVERS * 6 or innings.wickets >= MAX_WICKETS:
        match.status = "completed"
        db.commit()
        return None

    last_seq = (
        db.query(func.max(Ball.seq))
        .filter(Ball.match_id == MATCH_ID)
        .scalar()
    )
    seq = (last_seq or 0) + 1

    outcome = random.choice(OUTCOMES)

    legal_balls = innings.legal_balls
    over_number = (legal_balls // 6) + 1
    ball_number = (legal_balls % 6) + 1

    batsman = INDIA_BATSMEN[innings.wickets % len(INDIA_BATSMEN)]
    bowler = AUSTRALIA_BOWLERS[(over_number - 1) % len(AUSTRALIA_BOWLERS)]

    ball = Ball(
        match_id=MATCH_ID,
        innings_id=innings.id,
        seq=seq,
        over_number=over_number,
        ball_number=ball_number,
        batsman=batsman,
        bowler=bowler,
        runs=outcome["runs"],
        extras=outcome["extras"],
        extra_type=outcome["extra_type"],
        is_legal=outcome["legal"],
        is_wicket=outcome["wicket"],
    )

    innings.total_runs += outcome["runs"] + outcome["extras"]

    if outcome["wicket"]:
        innings.wickets += 1

    if outcome["legal"]:
        innings.legal_balls += 1

    innings_finished = (
        innings.legal_balls >= MAX_OVERS * 6
        or innings.wickets >= MAX_WICKETS
    )

    if innings_finished:
        match.status = "completed"

    db.add(ball)
    db.commit()
    db.refresh(ball)
    db.refresh(innings)

    # Score predictions when an over completes or when the innings ends early (all out)
    if (outcome["legal"] and innings.legal_balls % 6 == 0) or innings_finished:
        score_predictions(
            db,
            MATCH_ID,
            innings.cycle_number,
            innings.innings_number,
            ball.over_number,
        )

    return ball, innings


def serialize_ball_event(ball: Ball, innings: Innings) -> dict:
    """Create the canonical ball payload shared by live broadcasts and replay."""
    return {
        "type": "ball",
        "seq": ball.seq,
        "innings_id": ball.innings_id,
        "cycle_number": innings.cycle_number,
        "batting_team": innings.batting_team,
        "batsman": ball.batsman,
        "bowler": ball.bowler,
        "over_number": ball.over_number,
        "ball_number": ball.ball_number,
        "runs": ball.runs,
        "extras": ball.extras,
        "extra_type": ball.extra_type,
        "is_legal": ball.is_legal,
        "is_wicket": ball.is_wicket,
    }


async def generate_and_save_commentary(ball_id: int, ball_data: dict) -> None:
    """Generate commentary asynchronously and broadcast without blocking ball updates."""
    db = SessionLocal()

    try:
        existing = (
            db.query(AICommentary)
            .filter(AICommentary.ball_id == ball_id)
            .first()
        )
        if existing:
            return

        commentary = await asyncio.to_thread(generate_commentary, ball_data)

        if not commentary or commentary == "AI commentary unavailable.":
            return

        ai_record = AICommentary(
            ball_id=ball_id,
            commentary=commentary,
        )

        db.add(ai_record)
        db.commit()

        await manager.broadcast(
            MATCH_ID,
            {
                "type": "commentary",
                "ball_seq": ball_data["seq"],
                "commentary": commentary,
            },
        )

    except IntegrityError:
        db.rollback()

    except Exception as error:
        db.rollback()
        print("AI commentary save error:", error)

    finally:
        db.close()


async def generate_and_broadcast_summary(cycle_number: int) -> None:
    """Generate and broadcast the 3-highlight innings summary without blocking the loop."""
    db = SessionLocal()
    try:
        summary = await asyncio.to_thread(
            generate_innings_summary,
            db,
            MATCH_ID,
            cycle_number,
        )
        if summary:
            await manager.broadcast(
                MATCH_ID,
                {
                    "type": "innings_summary",
                    **summary,
                },
            )
    except Exception as error:
        print("Innings summary broadcast error:", error)
    finally:
        db.close()


async def run_ball_simulator() -> None:
    """Continuously generate a ball every 3 seconds, auto-cycling after innings end."""
    while True:
        try:
            while simulator_paused:
                await asyncio.sleep(0.5)

            db = SessionLocal()

            try:
                match = db.query(Match).filter(Match.id == MATCH_ID).first()

                if not match:
                    initialize_demo_match(db)

                innings = get_latest_innings(db, MATCH_ID)

                if not innings:
                    innings = initialize_demo_match(db)

                if (
                    (match and match.status == "completed")
                    or innings.legal_balls >= MAX_OVERS * 6
                    or innings.wickets >= MAX_WICKETS
                ):
                    new_innings = start_new_demo_cycle(db)
                    await manager.broadcast(
                        MATCH_ID,
                        {
                            "type": "cycle_reset",
                            "match_id": MATCH_ID,
                            "cycle_number": new_innings.cycle_number,
                            "innings": new_innings.innings_number,
                            "innings_id": new_innings.id,
                            "batting_team": new_innings.batting_team,
                            "runs": 0,
                            "wickets": 0,
                            "overs": "0.0",
                            "run_rate": 0,
                        },
                    )
                else:
                    result = simulate_one_ball(db)

                    if result:
                        ball, current_innings = result
                        ball_event = serialize_ball_event(ball, current_innings)

                        await manager.broadcast(MATCH_ID, ball_event)

                        asyncio.create_task(
                            generate_and_save_commentary(ball.id, ball_event)
                        )

                        # Broadcast G2 AI innings summary asynchronously (never blocks simulator)
                        if (
                            current_innings.legal_balls >= MAX_OVERS * 6
                            or current_innings.wickets >= MAX_WICKETS
                        ):
                            asyncio.create_task(
                                generate_and_broadcast_summary(
                                    current_innings.cycle_number
                                )
                            )

            except asyncio.CancelledError:
                raise

            except Exception as error:
                db.rollback()
                print("Simulator error:", error)

            finally:
                db.close()

            await asyncio.sleep(SIMULATOR_INTERVAL)

        except asyncio.CancelledError:
            print("Simulator loop cancelled.")
            raise

        except Exception as outer_error:
            print("Unexpected simulator loop error:", outer_error)
            await asyncio.sleep(SIMULATOR_INTERVAL)
