import os

from dotenv import load_dotenv
from groq import Groq
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.models import Ball, Innings, Match

load_dotenv()

quota_exhausted = False
# In-memory cache keyed by (match_id, cycle_number)
_summary_cache: dict[tuple[str, int], dict] = {}


def _is_quota_error(error: Exception) -> bool:
    message = str(error).lower()
    return any(
        token in message
        for token in ["rate_limit_exceeded", "insufficient_quota", "quota", "429"]
    )


def _compute_innings_stats(db: Session, match: Match, innings: Innings) -> dict:
    overs = f"{innings.legal_balls // 6}.{innings.legal_balls % 6}"
    run_rate = (
        round(innings.total_runs / (innings.legal_balls / 6), 2)
        if innings.legal_balls > 0
        else 0
    )

    balls = (
        db.query(Ball)
        .filter(Ball.innings_id == innings.id)
        .order_by(Ball.seq.asc())
        .all()
    )

    fours = sum(1 for b in balls if b.runs == 4)
    sixes = sum(1 for b in balls if b.runs == 6)
    extras_total = sum(b.extras for b in balls)

    scorer_rows = (
        db.query(Ball.batsman, func.sum(Ball.runs).label("total_runs"))
        .filter(
            Ball.innings_id == innings.id,
            Ball.batsman.isnot(None),
            Ball.batsman != "",
        )
        .group_by(Ball.batsman)
        .order_by(func.sum(Ball.runs).desc(), Ball.batsman.asc())
        .all()
    )

    top_scorer = None
    if scorer_rows:
        top_scorer = {
            "name": scorer_rows[0].batsman,
            "runs": int(scorer_rows[0].total_runs or 0),
        }

    over_runs: dict[int, int] = {}
    for b in balls:
        over_runs[b.over_number] = over_runs.get(b.over_number, 0) + b.runs + b.extras

    best_over = None
    if over_runs:
        over_num = max(over_runs, key=over_runs.get)
        best_over = {"over": over_num, "runs": over_runs[over_num]}

    return {
        "match_id": match.id,
        "teams": f"{match.team_a} vs {match.team_b}",
        "cycle_number": innings.cycle_number,
        "batting_team": innings.batting_team,
        "score": f"{innings.total_runs}/{innings.wickets}",
        "overs": overs,
        "run_rate": run_rate,
        "fours": fours,
        "sixes": sixes,
        "extras": extras_total,
        "top_scorer": top_scorer,
        "best_over": best_over,
        "status": match.status,
    }


def _local_highlights(stats: dict) -> list[str]:
    h1 = (
        f"{stats['batting_team']} finished at {stats['score']} "
        f"in {stats['overs']} overs (Run Rate: {stats['run_rate']})."
    )
    if stats["top_scorer"]:
        h2 = (
            f"Top scorer: {stats['top_scorer']['name']} "
            f"with {stats['top_scorer']['runs']} runs (excluding extras)."
        )
    else:
        h2 = f"Extras conceded during the innings: {stats['extras']}."

    if stats["best_over"]:
        h3 = (
            f"Boundaries hit: {stats['fours']} fours and {stats['sixes']} sixes; "
            f"biggest over was Over {stats['best_over']['over']} "
            f"({stats['best_over']['runs']} runs)."
        )
    else:
        h3 = f"Boundaries hit: {stats['fours']} fours and {stats['sixes']} sixes."

    return [h1, h2, h3]


def generate_innings_summary(
    db: Session, match_id: str, cycle_number: int | None = None
) -> dict | None:
    """Return a grounded 3-highlight AI summary for an innings cycle."""
    global quota_exhausted

    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        return None

    query = db.query(Innings).filter(Innings.match_id == match_id)
    if cycle_number is not None:
        query = query.filter(Innings.cycle_number == cycle_number)
    innings = query.order_by(Innings.cycle_number.desc(), Innings.id.desc()).first()
    if not innings:
        return None

    cache_key = (match_id, innings.cycle_number)
    if cache_key in _summary_cache and (
        innings.wickets >= 10 or innings.legal_balls >= 120
    ):
        return _summary_cache[cache_key]

    stats = _compute_innings_stats(db, match, innings)
    highlights = _local_highlights(stats)
    source = "database"

    api_key = os.getenv("GROQ_API_KEY")
    if api_key and not quota_exhausted:
        try:
            client = Groq(api_key=api_key)
            prompt = (
                "Write exactly 3 short bullet-point cricket innings highlights "
                "using ONLY these exact stats. Do not invent any player, shot, "
                "or number.\n"
                f"Stats: {stats}\n"
                "Return 3 concise lines, one per highlight, with no intro."
            )
            response = client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=160,
            )
            raw = (response.choices[0].message.content or "").strip()
            lines = [
                line.lstrip("-*•0123456789. ").strip()
                for line in raw.splitlines()
                if line.strip()
            ]
            if len(lines) >= 3:
                highlights = lines[:3]
                source = "groq"
        except Exception as error:
            if _is_quota_error(error):
                quota_exhausted = True

    summary = {
        "match_id": match_id,
        "cycle_number": innings.cycle_number,
        "batting_team": stats["batting_team"],
        "score": stats["score"],
        "overs": stats["overs"],
        "run_rate": stats["run_rate"],
        "highlights": highlights,
        "source": source,
    }

    if innings.wickets >= 10 or innings.legal_balls >= 120:
        _summary_cache[cache_key] = summary

    return summary
