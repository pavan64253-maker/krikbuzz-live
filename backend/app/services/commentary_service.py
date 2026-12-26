import os

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

# Stop repeated API calls after quota exhaustion
quota_exhausted = False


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


def local_commentary(ball_data: dict) -> str:
    runs = ball_data.get("runs", 0)
    extra_type = ball_data.get("extra_type")
    wicket = ball_data.get("is_wicket", False)
    over = max(int(ball_data.get("over_number", 1)) - 1, 0)
    ball = ball_data.get("ball_number", 1)
    delivery = f"{over}.{ball}"

    if wicket:
        return f"WICKET! A breakthrough on delivery {delivery}!"

    if extra_type == "wide":
        return f"Wide ball! An extra run added on delivery {delivery}."

    if extra_type == "no_ball":
        return f"No-ball! An extra run added on delivery {delivery}."

    if runs == 6:
        return f"SIX! A massive hit on delivery {delivery}!"

    if runs == 4:
        return f"FOUR! A boundary on delivery {delivery}!"

    if runs == 0:
        return f"Dot ball! No runs scored on delivery {delivery}."

    return f"{runs} run(s) scored on delivery {delivery}."


def generate_commentary(ball_data: dict) -> str:
    global quota_exhausted

    fallback = local_commentary(ball_data)

    # Generate reliable commentary for key events locally
    if (
        ball_data.get("is_wicket")
        or ball_data.get("extra_type") in ["wide", "no_ball"]
        or ball_data.get("runs") in [4, 6]
    ):
        return fallback

    if quota_exhausted:
        return fallback

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return fallback

    over_display = max(int(ball_data.get("over_number", 1)) - 1, 0)

    try:
        client = Groq(api_key=api_key)

        prompt = f"""
You are Krikbuzz Live cricket commentator.

Generate exactly ONE short commentary sentence.

Delivery data:
Batting team: {ball_data.get('batting_team')}
Runs: {ball_data.get('runs')}
Extras: {ball_data.get('extras')}
Extra type: {ball_data.get('extra_type')}
Wicket: {ball_data.get('is_wicket')}
Over.Ball: {over_display}.{ball_data.get('ball_number')}

Rules:
1. Use only the supplied delivery data.
2. Never invent player names or match statistics.
3. Do not invent shots, player actions or events.
4. Keep the commentary short and natural.
5. Return only one sentence.
"""

        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=60,
        )

        result = response.choices[0].message.content

        if result and result.strip():
            commentary = next(
                (line.strip() for line in result.splitlines() if line.strip()),
                "",
            )
            if commentary:
                return commentary

        return fallback

    except Exception as error:
        if _is_quota_error(error):
            quota_exhausted = True
            print("Groq quota exhausted. Using local commentary.")
        else:
            print("Commentary error:", error)

        return fallback
