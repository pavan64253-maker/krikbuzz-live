# Krikbuzz Live — Real-Time Cricket Match Centre with AI

![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?style=flat-square&logo=fastapi)
![React](https://img.shields.io/badge/Frontend-React%2019%20%2B%20Vite-61DAFB?style=flat-square&logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-336791?style=flat-square&logo=postgresql)
![WebSockets](https://img.shields.io/badge/Realtime-WebSockets%20%2B%20Redis-10b981?style=flat-square)
![Tests](https://img.shields.io/badge/Tests-11%2F11%20Passed-22c55e?style=flat-square)
![Fanout](https://img.shields.io/badge/50%20WS%20Clients-47ms%20Spread-f59e0b?style=flat-square)

A mobile-first, real-time cricket match centre featuring a continuous ball-by-ball simulator, sub-second WebSocket fan-out with missed-ball replay, cycle-safe over predictions and leaderboard, AI-moderated fan chat, non-blocking AI commentary, an AI match Q&A assistant (text + voice), and offline PWA scorecard caching.

---

## Key Features

- **Always-Live Match Simulator (`demo`):** Generates a delivery every 3 seconds and automatically starts a new cycle after 20 overs or 10 wickets while preserving all prior cycles' records and continuously increasing ball sequence numbers (`seq`).
- **Sub-Second Realtime & Missed-Ball Replay:** Concurrent `asyncio.gather()` WebSocket fan-out (verified with **50 real TCP clients in `47.0 ms`**) plus atomic per-match lock replay (`/ws?matchId=demo&since=<seq>`) so reconnecting fans never miss or duplicate a ball.
- **Optional Redis Pub/Sub Scaling (G1):** Automatically activates cross-instance fan-out when `REDIS_URL` is configured, falling back cleanly to a local hub otherwise.
- **Auth & Role Enforcement:** Bcrypt-hashed passwords and JWT auth (`/signup`, `/login`, `/me`). Public signup strictly assigns `fan`; simulator controls (`/simulate`, `/pause`, `/resume`) are server-enforced for `admin` only.
- **Over Predictions & Leaderboard:** Predict the next over run bucket (`0-5`, `6-10`, `11+`) before the first delivery starts. Exact = `10` pts, adjacent = `3` pts, miss = `0` pts. Automatically scores completed overs and early all-outs; leaderboard aggregates across cycles.
- **Moderated Fan Chat:** Realtime match chat with a `5 messages / 10 seconds` rate limit and AI abuse moderation (`HTTP 422`), with regex local fallback.
- **Grounded AI Commentary & Ask Match:** One async commentary record per ball (never blocks the live feed). Ask Match AI queries PostgreSQL directly (top scorer strictly excludes extras) and refuses unsupported questions instead of fabricating stats.
- **AI Innings Summary (G2):** Generates 3 grounded highlights per cycle (`GET /api/matches/{id}/summary` + live `innings_summary` WebSocket event).
- **Bonus Features:** Browser **Wicket Push Notifications**, **Offline Scorecard PWA** (`manifest.json` + `sw.js` + `localStorage` snapshot), and **Voice "Ask the Match"** (Web Speech API).

---

## Module Pages

All routes share a single live WebSocket connection via `MatchContext` (zero disconnects while navigating):

| Route | Module | Description |
| --- | --- | --- |
| `/` | **Match Centre Hero** | Split hero, live scoreboard card, commentary ticker, module showcase, highlights & top predictors |
| `/live` | **Live Feed & Commentary** | Ball-by-ball timeline, AI commentary stream, and 3-highlight AI innings summary |
| `/predict` | **Predictions & Leaderboard** | Interactive `0-5` / `6-10` / `11+` picker, lock indicator, and cross-cycle leaderboard |
| `/chat` | **Fan Chat Lounge** | Realtime moderated chat with rate-limit feedback |
| `/ask` | **Ask the Match AI** | Quick prompts, Q&A thread, and Voice microphone input |
| `/admin` | **Account & Controls** | Login / Sign Up toggle and role-gated admin simulator controls |

---

## Project Structure

```text
krikbuzz-live/
├── backend/
│   ├── app/
│   │   ├── core/          # JWT security & auth/admin dependencies
│   │   ├── database/      # Engine pool, init_db, idempotent cycle migration
│   │   ├── models/        # SQLAlchemy ORM models
│   │   ├── routes/        # Auth, matches, predictions, chat, AI, simulator, WS
│   │   ├── schemas/       # Pydantic request/response schemas
│   │   ├── services/      # Simulator, predictions, WS + Redis hub, AI services
│   │   └── main.py        # FastAPI app & lifespan
│   ├── tests/
│   │   ├── test_core.py     # 11 automated unit & integration tests
│   │   └── test_load_ws.py  # Real 50-client TCP WebSocket fan-out test
│   ├── promote_admin.py   # Promote an existing user to admin safely
│   ├── reset_password.py  # Interactive password reset helper
│   ├── Dockerfile
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── public/            # manifest.json, sw.js, _redirects, favicon.svg
│   ├── src/
│   │   ├── components/    # ScoreboardHero
│   │   ├── context/       # Shared MatchContext (single WS + offline cache)
│   │   ├── pages/         # Home, Live, Predictions, Chat, AskAI, AdminAuth
│   │   ├── App.jsx
│   │   ├── App.css
│   │   ├── index.css
│   │   └── main.jsx
│   ├── vercel.json
│   ├── .env.example
│   └── package.json
├── ARCHITECTURE.md
├── render.yaml            # One-click Render Blueprint (DB + API + Web)
└── README.md
```

---

## Local Setup & Execution

### 1. Backend

```bash
cd backend
python -m venv venv

# Windows PowerShell
.\venv\Scripts\Activate.ps1
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

Set `DATABASE_URL` and a strong random `SECRET_KEY` in `backend/.env` (`GROQ_API_KEY` and `REDIS_URL` are optional).

```bash
# Brand new database
python -m app.database.init_db

# Existing database (safe, idempotent cycle migration)
python -m app.database.migrate_cycles

# Start API server
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open `http://localhost:5173`.

### 3. Admin Account Setup

Public signup always creates a `fan` account. To promote an existing user to `admin`:

```bash
cd backend
python promote_admin.py <user-email>
```

---

## API Contract

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/health` | Public | Returns `{ "status": "ok" }` |
| `POST` | `/api/auth/signup` | Public | Register a fan account → `{ "token", "user" }` |
| `POST` | `/api/auth/login` | Public | Authenticate → `{ "token", "user" }` |
| `GET` | `/api/auth/me` | JWT | Current user profile |
| `GET` | `/api/matches` | Public | Matches with latest cycle innings summary |
| `GET` | `/api/matches/{id}/balls?since=0` | Public | All balls with `seq > since` |
| `GET` | `/api/matches/{id}/commentary` | Public | Latest saved AI commentary |
| `GET` | `/api/matches/{id}/summary` | Public | 3-highlight AI innings summary |
| `POST` | `/api/matches/{id}/predictions` | JWT | Submit over prediction (`0-5`, `6-10`, `11+`) |
| `GET` | `/api/matches/{id}/leaderboard` | Public | Cross-cycle aggregated leaderboard |
| `GET` | `/api/matches/{id}/chat` | Public | Latest 50 non-blocked chat messages |
| `POST` | `/api/matches/{id}/chat` | JWT | Post moderated chat message (`422` if abusive) |
| `POST` | `/api/matches/{id}/ask` | JWT | Ask Match AI → `{ "answer" }` |
| `POST` | `/api/matches/{id}/simulate` | Admin JWT | Ensure simulator is running |
| `POST` | `/api/matches/{id}/pause` | Admin JWT | Pause simulator |
| `POST` | `/api/matches/{id}/resume` | Admin JWT | Resume simulator |
| `WS` | `/ws?matchId=demo&since=0` | Public | Live events + atomic missed-ball replay |

---

## Verification Results

```bash
# Backend unit & integration tests (isolated temporary SQLite DB)
cd backend
python -m unittest discover -s tests -v
# Result: 11/11 PASSED

# Real 50-client TCP WebSocket fan-out test (against running backend)
python tests/test_load_ws.py http://127.0.0.1:8000
# Result: 50/50 clients received live ball within 47.0 ms spread (< 1000 ms)

# Frontend lint & production build
cd frontend
npm run lint    # 0 errors, 0 warnings
npm run build   # Built dist/ cleanly
```

> Note: On Python 3.10, `pytest==9.2.0` has an upstream internal bug (`NodeId._str_cache`), so `python -m unittest discover -s tests -v` is recommended.

---

## Production Deployment (Render Blueprint)

1. Push this repository to GitHub (confirm `backend/.env` is excluded via `.gitignore`).
2. In [Render](https://render.com), click **New + → Blueprint** and select this repository (`render.yaml` provisions PostgreSQL + FastAPI backend + Vite static frontend).
3. Configure environment variables:
   - `krikbuzz-live-api`: set `ALLOWED_ORIGINS` to your frontend HTTPS URL (and optional `GROQ_API_KEY`, `REDIS_URL`).
   - `krikbuzz-live-web`: set `VITE_API_URL` to your backend HTTPS URL and redeploy.
4. Promote an admin account from the Render API shell using `python promote_admin.py <admin-email>`.

---

## Walkthrough Notes

- **Missed-ball replay:** Reconnecting clients pass `since=<last_seq>`. `ConnectionManager.connect_and_replay()` acquires a per-match `asyncio.Lock`, queries all `Ball.seq > since` ascending, sends replay frames, and registers the socket before releasing the lock — preventing gaps, reordering, or duplicates.
- **Preventing AI hallucinations:** Supported factual queries (score, overs, run rate, batting team, top scorer excluding extras, recent deliveries, commentary) are answered directly from PostgreSQL. Unsupported questions return an explicit refusal instead of guessing.
- **What breaks first at 100,000 fans:** A single FastAPI process holding all WebSocket connections plus in-memory rate-limit/quota state will hit memory, file-descriptor, and event-loop limits first. Scaling out requires Redis pub/sub (`REDIS_URL`, implemented) across multiple WebSocket gateway instances, a dedicated simulator worker process, Redis-backed rate limiting, and read replicas / CDN caching for REST endpoints.

---

## Known Limitations

- Chat rate limiting and Groq `quota_exhausted` flags are stored in memory per process.
- The simulator runs inside the FastAPI process; multi-worker deployments should run one dedicated simulator worker.
- Voice "Ask the Match" uses the browser Web Speech API (best supported in Chrome and Edge).
