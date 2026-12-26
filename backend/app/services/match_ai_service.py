import os
import re

from dotenv import load_dotenv
from groq import Groq
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.models import AICommentary, Ball, Innings, Match

load_dotenv()

# Stop repeated API calls after quota exhaustion
quota_exhausted = False

UNAVAILABLE = "This information is not available in the stored match data."


def _is_quota_error(error: Exception) -> bool:
    message = str(error).lower()
    return any(
        token in message
        for token in [
            "rate_limit_exceeded",
            "insufficient_quota",
            "quota",
            "429",
            "tokens per day",
        ]
    )


def _format_delivery(ball: dict) -> str:
    over_display = max(int(ball["over"]) - 1, 0)
    label = f"{over_display}.{ball['ball']}"
    if ball["wicket"]:
        outcome = "W"
    elif ball["extras"]:
        outcome = f"{ball['extras']} {ball['extra_type'] or 'extra'}"
    else:
        outcome = f"{ball['runs']} run(s)"
    return f"{label}: {outcome}"


def _matches_any(query: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, query) for pattern in patterns)


def local_match_answer(question: str, context: dict) -> str:
    q = question.lower().strip()

    # Check top scorer before general score/runs
    if _matches_any(
        q,
        [
            r"\btop scorer\b",
            r"\bhighest scorer\b",
            r"\bmost runs\b",
            r"\bwho scored the most\b",
            r"\bleading scorer\b",
        ],
    ):
        if context["top_scorer"]:
            name, runs = context["top_scorer"]
            return f"Top scorer is {name} with {runs} runs."
        return UNAVAILABLE

    if _matches_any(q, [r"\bstatus\b", r"\blive or completed\b"]):
        return f"Match status: {context['status']}."

    if _matches_any(q, [r"\bteams?\b"]) and _matches_any(
        q, [r"\bplaying\b", r"\bteams?\b", r"\bwho\b", r"\bwhich\b"]
    ):
        return f"The teams are {context['teams']}."

    if _matches_any(q, [r"\bbatting team\b", r"\bwho is batting\b"]):
        return f"The current batting team is {context['batting_team']}."

    if _matches_any(q, [r"\brun rate\b", r"\brr\b"]):
        return f"Current run rate is {context['run_rate']}."

    if _matches_any(q, [r"\bcommentary\b"]):
        return f"Latest AI commentary: {context['latest_ai_commentary']}"

    if _matches_any(q, [r"\brecent\b", r"\blast ball\b", r"\bdeliveries\b"]):
        if not context["latest_deliveries"]:
            return "No deliveries have been recorded yet for this cycle."
        formatted = ", ".join(
            _format_delivery(b) for b in context["latest_deliveries"]
        )
        return f"Recent deliveries stored in the database: {formatted}."

    if _matches_any(q, [r"\bscore\b", r"\bscoreboard\b", r"\bruns\b", r"\bwickets?\b"]):
        return (
            f"{context['batting_team']} current score is "
            f"{context['score']} in {context['overs']} overs "
            f"(Cycle {context['cycle_number']})."
        )

    if _matches_any(q, [r"\bovers?\b"]):
        return f"Completed overs: {context['overs']}."

    return UNAVAILABLE


def ask_match_ai(db: Session, match_id: str, question: str) -> str:
    global quota_exhausted

    match = db.query(Match).filter(Match.id == match_id).first()

    if not match:
        return "Match not found."

    innings = (
        db.query(Innings)
        .filter(Innings.match_id == match_id)
        .order_by(
            Innings.cycle_number.desc(),
            Innings.innings_number.desc(),
            Innings.id.desc(),
        )
        .first()
    )

    if not innings:
        return "Match innings data is unavailable."

    overs = f"{innings.legal_balls // 6}.{innings.legal_balls % 6}"
    run_rate = (
        round(innings.total_runs / (innings.legal_balls / 6), 2)
        if innings.legal_balls > 0
        else 0
    )

    balls = (
        db.query(Ball)
        .filter(Ball.innings_id == innings.id)
        .order_by(Ball.seq.desc())
        .limit(12)
        .all()
    )

    latest_balls = [
        {
            "over": ball.over_number,
            "ball": ball.ball_number,
            "runs": ball.runs,
            "extras": ball.extras,
            "extra_type": ball.extra_type,
            "wicket": ball.is_wicket,
        }
        for ball in reversed(balls)
    ]

    # Top scorer uses actual batsman runs (Ball.runs), strictly excluding extras
    scorer_rows = (
        db.query(
            Ball.batsman,
            func.sum(Ball.runs).label("total_runs"),
        )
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
        top_scorer = (
            scorer_rows[0].batsman,
            int(scorer_rows[0].total_runs or 0),
        )

    latest_commentary = (
        db.query(AICommentary)
        .join(Ball, AICommentary.ball_id == Ball.id)
        .filter(Ball.innings_id == innings.id)
        .order_by(Ball.seq.desc())
        .first()
    )

    commentary_text = (
        latest_commentary.commentary if latest_commentary else "Not available"
    )

    match_context = {
        "cycle_number": innings.cycle_number,
        "teams": f"{match.team_a} vs {match.team_b}",
        "batting_team": innings.batting_team,
        "score": f"{innings.total_runs}/{innings.wickets}",
        "overs": overs,
        "run_rate": run_rate,
        "status": match.status,
        "top_scorer": top_scorer,
        "latest_deliveries": latest_balls,
        "latest_ai_commentary": commentary_text,
    }

    # Answer supported factual questions directly from the database so stats are never fabricated
    direct_answer = local_match_answer(question, match_context)
    if direct_answer != UNAVAILABLE:
        return direct_answer

    if quota_exhausted:
        return UNAVAILABLE

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return UNAVAILABLE

    try:
        client = Groq(api_key=api_key)

        prompt = f"""
You are Krikbuzz Match AI.

You must answer using ONLY the supplied match data.

Match data:
{match_context}

Rules:
1. Never invent players, scores, statistics or events.
2. If the requested information is missing, unsupported, or requires prediction/opinion, respond exactly:
   "{UNAVAILABLE}"
3. Keep the answer short and clear.
4. Do not use outside cricket knowledge.

User question: {question}
"""

        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=150,
        )

        answer = response.choices[0].message.content

        if not answer or not answer.strip():
            return UNAVAILABLE

        return answer.strip()

    except Exception as error:
        if _is_quota_error(error):
            quota_exhausted = True
            print("Groq quota exhausted. Using database-based answers.")
        else:
            print("Match AI error:", error)

        return UNAVAILABLE
