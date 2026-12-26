
import time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.models import Match, ChatMessage, User
from app.schemas.chat import ChatRequest
from app.core.dependencies import get_current_user
from app.services.moderation_service import moderate_message
from app.services.websocket_manager import manager


router = APIRouter(prefix="/api/matches", tags=["Fan Chat"])

# In-memory rate limiter
user_messages = {}


# GET CHAT HISTORY
@router.get("/{match_id}/chat")
def get_chat_history(
    match_id: str,
    db: Session = Depends(get_db)
):

    match = db.query(Match).filter(
        Match.id == match_id
    ).first()

    if not match:
        raise HTTPException(
            status_code=404,
            detail="Match not found"
        )

    # Fetch latest 50 non-blocked messages
    records = (
        db.query(ChatMessage, User)
        .join(User, ChatMessage.user_id == User.id)
        .filter(
            ChatMessage.match_id == match_id,
            ChatMessage.is_blocked == False
        )
        .order_by(ChatMessage.id.desc())
        .limit(50)
        .all()
    )

    # Reverse to display oldest to newest
    records.reverse()

    return {
        "messages": [
            {
                "type": "chat",
                "chat_id": chat.id,
                "user_id": chat.user_id,
                "name": user.name,
                "text": chat.text
            }
            for chat, user in records
        ]
    }


# SEND CHAT MESSAGE
@router.post("/{match_id}/chat")
async def send_chat_message(
    match_id: str,
    data: ChatRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):

    match = db.query(Match).filter(
        Match.id == match_id
    ).first()

    if not match:
        raise HTTPException(
            status_code=404,
            detail="Match not found"
        )

    # Rate limiting: 5 messages per 10 seconds
    now = time.monotonic()
    key = (current_user.id, match_id)

    timestamps = user_messages.get(key, [])

    timestamps = [
        timestamp for timestamp in timestamps
        if now - timestamp < 10
    ]

    if len(timestamps) >= 5:
        raise HTTPException(
            status_code=429,
            detail="Message limit exceeded. Try again later."
        )

    timestamps.append(now)
    user_messages[key] = timestamps

    # AI moderation
    allowed = moderate_message(data.text)

    if not allowed:
        blocked_message = ChatMessage(
            user_id=current_user.id,
            match_id=match_id,
            text=data.text,
            is_blocked=True
        )

        db.add(blocked_message)
        db.commit()

        raise HTTPException(
            status_code=422,
            detail="Message blocked by AI moderation"
        )

    # Save safe message
    chat_message = ChatMessage(
        user_id=current_user.id,
        match_id=match_id,
        text=data.text,
        is_blocked=False
    )

    db.add(chat_message)
    db.commit()
    db.refresh(chat_message)

    message = {
        "type": "chat",
        "chat_id": chat_message.id,
        "user_id": current_user.id,
        "name": current_user.name,
        "text": chat_message.text
    }

    await manager.broadcast(match_id, message)

    return {
        "message": "Chat message sent successfully",
        "chat_id": chat_message.id
    }
