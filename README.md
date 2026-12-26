# Krikbuzz Live — Real-Time Cricket Match Centre with AI

A full-stack real-time cricket match centre featuring a continuous ball-by-ball simulator, WebSocket streaming with missed-ball replay, cycle-safe over predictions and leaderboard, moderated fan chat, AI ball commentary, and an AI match Q&A assistant backed by PostgreSQL.

## Technology Stack

- **Frontend:** React 19, Vite 8
- **Backend:** Python 3.10+, FastAPI, SQLAlchemy 2, Uvicorn
- **Database:** PostgreSQL (`psycopg2-binary`)
- **Real-Time:** WebSockets (with atomic lock-protected replay)
- **Authentication:** JWT (`python-jose`) + bcrypt (`passlib`)
- **AI & Fallback:** Groq API with deterministic local database-backed answers, local commentary, and local chat moderation fallback

## Features

- Permanent live demo match (`demo` — India vs Australia) with balls generated every 3 seconds
- Automatic continuous match cycles (resets scoreboard to `0/0` after 20 overs or 10 wickets while preserving all previous cycles' balls, predictions, commentary, and chat)
- Continuously increasing ball sequence numbers (`seq`) across cycles
- Race-free WebSocket reconnect and missed-ball replay (`/ws?matchId=demo&since=<seq>`)
- Fan authentication (signup/login, `/api/auth/me`) with role enforcement (`fan` / `admin`; no public admin signup)
- Admin-only simulator controls (`/simulate`, `/pause`, `/resume`)
- Cycle-aware over predictions (`0-5`, `6-10`, `11+`), locked once the first delivery of the over begins, scored automatically when the over completes or innings ends (`10` exact, `3` adjacent, `0` miss)
- Cross-cycle aggregated prediction leaderboard
- Moderated live fan chat with history and per-user rate limiting (5 messages / 10 seconds)
- Non-blocking AI commentary (one record per ball) with automatic local fallback after errors or quota exhaustion
- Ask Match AI grounded strictly in stored PostgreSQL statistics (top scorer uses actual batsman runs, excluding extras; refuses unsupported questions)

## Project Structure

```text
krikbuzz-live/
├── backend/
│   ├── app/
│   │   ├── core/          # JWT security & auth dependencies
│   │   ├── database/      # Engine, init_db, safe cycle migration
│   │   ├── models/        # SQLAlchemy ORM models
│   │   ├── routes/        # Auth, matches, predictions, chat, AI, simulator, WS
│   │   ├── schemas/       # Pydantic request/response schemas
│   │   ├── services/      # Simulator, predictions, WS manager, AI services
│   │   └── main.py        # FastAPI app & lifespan
│   ├── tests/
│   │   └── test_core.py   # Automated backend test suite
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx        # Match centre UI & WebSocket client
│   │   ├── App.css        # Responsive dark theme styles
│   │   └── index.css
│   ├── .env.example
│   ├── index.html
│   └── package.json
├── ARCHITECTURE.md
└── README.md
```

## Setup & Installation

### 1. Prerequisites

- Python 3.10+
- Node.js 18+ and npm
- PostgreSQL running locally (or accessible via `DATABASE_URL`)

### 2. Backend Setup

```bash
cd backend
python -m venv venv

# Windows PowerShell
.\venv\Scripts\Activate.ps1
# macOS/Linux
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` with your PostgreSQL connection string, a strong random `SECRET_KEY`, and optionally your `GROQ_API_KEY` (leave empty to use local fallbacks only).

Create tables (for a brand new database):

```bash
python -m app.database.init_db
```

Run the safe, repeatable cycle migration (for an existing database):

```bash
python -m app.database.migrate_cycles
```

Start the FastAPI backend:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open `http://localhost:5173`.

## Demo User & Admin Setup

- **Fan account:** Sign up from the UI or call `POST /api/auth/signup`. Public signup always creates a `fan` account.
- **Admin account:** Public admin signup is intentionally disabled. To promote an existing user to admin, update their role directly in PostgreSQL:

```sql
UPDATE users SET role = 'admin' WHERE email = '<your-admin-email>';
```

Never commit real credentials or `.env` files to Git.

## API Endpoints

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/health` | Public | Health check |
| `POST` | `/api/auth/signup` | Public | Register a new fan account |
| `POST` | `/api/auth/login` | Public | Authenticate and receive JWT |
| `GET` | `/api/auth/me` | JWT | Get authenticated user profile |
| `GET` | `/api/matches` | Public | List matches with latest cycle innings summary |
| `GET` | `/api/matches/{id}/balls?since=0` | Public | Get ball history with `seq > since` |
| `GET` | `/api/matches/{id}/commentary` | Public | Get latest saved commentary |
| `POST` | `/api/matches/{id}/predictions` | JWT | Submit over prediction (`0-5`, `6-10`, `11+`) |
| `GET` | `/api/matches/{id}/leaderboard` | Public | Cross-cycle leaderboard |
| `GET` | `/api/matches/{id}/chat` | Public | Get latest 50 non-blocked chat messages |
| `POST` | `/api/matches/{id}/chat` | JWT | Post moderated chat message |
| `POST` | `/api/matches/{id}/ask` | JWT | Ask Match AI grounded in DB stats |
| `GET` | `/api/matches/{id}/summary` | Public | AI innings summary with 3 grounded highlights |
| `POST` | `/api/matches/{id}/simulate` | Admin JWT | Ensure simulator is running / resume |
| `POST` | `/api/matches/{id}/pause` | Admin JWT | Pause simulator |
| `POST` | `/api/matches/{id}/resume` | Admin JWT | Resume simulator |
| `WS` | `/ws?matchId=demo&since=0` | Public | Live events (`ball`, `commentary`, `chat`, `cycle_reset`) with missed-ball replay |

## AI Usage & Fallbacks

- **AI Commentary (`commentary_service.py`):** Runs asynchronously after ball broadcast so delivery updates are never blocked. Key events (wickets, boundaries, wides, no-balls) and any Groq errors/quota exhaustion automatically fall back to deterministic local commentary. One record per ball is enforced by a unique constraint on `ai_commentary.ball_id`.
- **Ask Match AI (`match_ai_service.py`):** Answers supported match statistics questions (score, overs, run rate, batting team, top scorer excluding extras, recent deliveries, latest commentary, teams, status) directly from PostgreSQL so numbers are never fabricated. Unsupported questions return a clear refusal when outside stored data or when Groq is unavailable/quota-exhausted.
- **Chat Moderation (`moderation_service.py`):** Uses Groq moderation when available and falls back to regex-based local moderation after errors or quota exhaustion.

## Running Tests & Checks

Backend test suite (uses an isolated temporary SQLite DB — does not modify PostgreSQL):

```bash
cd backend
python -m unittest discover -s tests -v
```

Frontend lint and build:

```bash
cd frontend
npm run lint
npm run build
```

## Module Landing Pages & Bonus Features

The React frontend uses `react-router-dom` with a shared `MatchContext` (single live WebSocket connection across all pages, zero disconnects when navigating):

- `/` — **Match Centre Hub** (animated live scoreboard hero, recent ball strip, module cards, top predictors, AI innings highlights)
- `/live` — **Live Feed & Commentary** (ball-by-ball timeline, color-coded outcome badges, non-blocking AI commentary, 3-highlight AI innings summary)
- `/predict` — **Predictions & Leaderboard** (`0-5`, `6-10`, `11+` interactive picker, automatic lock indicator, live cross-cycle leaderboard)
- `/chat` — **Fan Chat Lounge** (realtime chat, AI moderation status, rate-limit feedback)
- `/ask` — **Ask the Match AI** (quick prompt chips, **Voice Ask the Match** via Web Speech API, zero-hallucination refusal badge)
- `/admin` — **Account & Admin Console** (Login / Sign Up toggle, session info, server-enforced admin simulator Pause / Resume / Simulate controls)

Bonus capabilities implemented:
- **Wicket Push Notifications:** Browser `Notification` API toggle in the scoreboard hero.
- **Offline Scorecard PWA:** `public/manifest.json`, `public/sw.js`, and `localStorage` scorecard caching.
- **Voice Ask the Match:** Web Speech API microphone button in `/ask` (gracefully reports if unsupported).
- **G2 AI Innings Summary:** `GET /api/matches/{id}/summary` + live WebSocket `innings_summary` broadcast with 3 grounded highlights.
- **Parallel 50+ Client Fan-Out:** `ConnectionManager.broadcast()` uses `asyncio.gather()` for concurrent sub-second delivery.

## Walkthrough Cheat Sheet

- **How a reconnecting fan gets missed balls:** Client sends `/ws?matchId=demo&since=<last_seq>`. `ConnectionManager.connect_and_replay()` holds a per-match `asyncio.Lock` while querying all balls with `seq > since` ordered ascending, replaying them, and registering the socket before releasing the lock — guaranteeing no missed balls, no out-of-order frames, and no duplicates.
- **How AI is stopped from inventing stats:** Supported factual questions (score, overs, run rate, batting team, top scorer excluding extras, recent deliveries, commentary) are answered directly from PostgreSQL queries. Unsupported questions explicitly return a refusal when outside stored data or when Groq is unavailable.
- **What breaks first at 100,000 fans:** A single FastAPI process holding all WebSocket connections and an in-memory chat rate limiter / quota flag will hit memory, file-descriptor, and single-event-loop CPU limits first. Scaling out requires a Redis pub/sub backplane (G1) across multiple WebSocket gateway instances, a dedicated simulator worker process, Redis-backed rate limiting, and read replicas / CDN caching for REST endpoints.

## Known Limitations

- Rate limiting for chat (`user_messages`) and Groq `quota_exhausted` flags are stored in memory per backend process; restarting the server resets them.
- The simulator runs as an in-process asyncio background task inside FastAPI; multi-worker deployments would need a dedicated worker or distributed lock.
- Historical data from the original pre-cycle `demo` innings (`cycle_number = 1`) is preserved intact as required, and new cycles restart cleanly at `0/0`.
- Test suite runs against an isolated SQLite database for repeatability; PostgreSQL migration and constraints were additionally verified directly against the local PostgreSQL instance.
- No live cloud deployment is configured or claimed.
#   k r i k b u z z - l i v e  
 