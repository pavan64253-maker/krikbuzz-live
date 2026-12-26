
from app.database.connection import Base, engine
from app.models.models import (
    User,
    Match,
    Innings,
    Ball,
    Prediction,
    ChatMessage,
    AICommentary
)

def init_database():
    Base.metadata.create_all(bind=engine)
    print("Krikbuzz Live database tables created successfully!")

if __name__ == "__main__":
    init_database()
