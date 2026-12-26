import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

from app.database.connection import SessionLocal
from app.routes import simulator
from app.routes.auth import router as auth_router
from app.routes.chat import router as chat_router
from app.routes.match_ai import router as match_ai_router
from app.routes.matches import router as matches_router
from app.routes.predictions import router as predictions_router
from app.routes.websocket import router as websocket_router
from app.services.simulator import (
    initialize_demo_match,
    start_simulator_task,
    stop_simulator_task,
)
from app.services.websocket_manager import manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = SessionLocal()

    try:
        initialize_demo_match(db)
        print("Demo match initialized successfully!")
    except Exception as error:
        db.rollback()
        print("Demo match initialization error:", error)
    finally:
        db.close()

    await manager.start_redis()
    start_simulator_task()

    yield

    await stop_simulator_task()
    await manager.stop_redis()


app = FastAPI(
    title="Krikbuzz Live",
    description="Real-time Cricket Match Centre with AI",
    version="1.0.0",
    lifespan=lifespan,
)


raw_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
allowed_origins = [
    origin.strip() for origin in raw_origins.split(",") if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth_router)
app.include_router(matches_router)
app.include_router(websocket_router)
app.include_router(predictions_router)
app.include_router(chat_router)
app.include_router(match_ai_router)
app.include_router(simulator.router)


@app.get("/api/health")
async def health_check():
    return {"status": "ok"}
