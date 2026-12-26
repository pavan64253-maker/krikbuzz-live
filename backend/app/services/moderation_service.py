
import os
import re

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

quota_exhausted = False

# Basic local moderation when Groq is unavailable
BLOCKED_PATTERNS = [
    r"\bidiot\b",
    r"\bmoron\b",
    r"\bstupid\b",
    r"\bkill yourself\b",
    r"\bi will kill you\b",
    r"\bgo die\b"
]

def local_moderation(message: str) -> bool:

    text = message.lower()

    for pattern in BLOCKED_PATTERNS:
        if re.search(pattern, text):
            return False

    return True

def moderate_message(message: str) -> bool:

    global quota_exhausted

    # Use local moderation after quota exhaustion
    if quota_exhausted:
        return local_moderation(message)

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        return local_moderation(message)

    try:
        client = Groq(api_key=api_key)

        prompt = f"""
You are a fan chat moderation system.

Check the following message for:
- Threats
- Harassment
- Hate speech
- Abusive language
- Personal attacks

Reply with only:
ALLOW
or
BLOCK

Message: {message}
"""

        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0,
            max_tokens=10
        )

        result = response.choices[0].message.content.strip().upper()

        return result == "ALLOW"

    except Exception as error:

        print("MODERATION ERROR TYPE:", type(error).__name__)
        print("MODERATION ERROR DETAILS:", repr(error))

        error_msg = str(error).lower()
        if any(
            token in error_msg
            for token in ["rate_limit_exceeded", "insufficient_quota", "quota", "429"]
        ):
            quota_exhausted = True
            print("Groq quota exhausted. Switching to local moderation.")

        return local_moderation(message)