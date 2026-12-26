
from sqlalchemy import (
    Column, Integer, String, Boolean, ForeignKey,
    DateTime, Text, UniqueConstraint, Index
)
from sqlalchemy.sql import func

from app.database.connection import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(10), default="fan", nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Match(Base):
    __tablename__ = "matches"

    id = Column(String(50), primary_key=True)
    team_a = Column(String(100), nullable=False)
    team_b = Column(String(100), nullable=False)
    status = Column(String(20), default="live", nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Innings(Base):
    __tablename__ = "innings"

    id = Column(Integer, primary_key=True)
    match_id = Column(String(50), ForeignKey("matches.id"), nullable=False)

    cycle_number = Column(Integer, default=1, server_default="1", nullable=False)
    innings_number = Column(Integer, nullable=False)

    batting_team = Column(String(100), nullable=False)
    total_runs = Column(Integer, default=0, nullable=False)
    wickets = Column(Integer, default=0, nullable=False)
    legal_balls = Column(Integer, default=0, nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "match_id",
            "cycle_number",
            "innings_number",
            name="uq_innings_match_cycle_number"
        ),
    )


class Ball(Base):
    __tablename__ = "balls"

    id = Column(Integer, primary_key=True)
    match_id = Column(String(50), ForeignKey("matches.id"), nullable=False)
    innings_id = Column(Integer, ForeignKey("innings.id"), nullable=False)

    seq = Column(Integer, nullable=False)
    over_number = Column(Integer, nullable=False)
    ball_number = Column(Integer, nullable=False)

    batsman = Column(String(100))
    bowler = Column(String(100))

    runs = Column(Integer, default=0, nullable=False)
    extras = Column(Integer, default=0, nullable=False)
    extra_type = Column(String(20))
    is_legal = Column(Boolean, default=True, nullable=False)
    is_wicket = Column(Boolean, default=False, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("match_id", "seq"),
        Index("idx_ball_match_seq", "match_id", "seq"),
    )


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    match_id = Column(String(50), ForeignKey("matches.id"), nullable=False)

    cycle_number = Column(Integer, default=1, server_default="1", nullable=False)
    innings = Column(Integer, nullable=False)
    over = Column(Integer, nullable=False)
    bucket = Column(String(10), nullable=False)

    points = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "match_id",
            "cycle_number",
            "innings",
            "over",
            name="uq_prediction_user_match_cycle_over"
        ),
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    match_id = Column(String(50), ForeignKey("matches.id"), nullable=False)

    text = Column(Text, nullable=False)
    is_blocked = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class AICommentary(Base):
    __tablename__ = "ai_commentary"

    id = Column(Integer, primary_key=True)
    ball_id = Column(Integer, ForeignKey("balls.id"), unique=True, nullable=False)
    commentary = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
