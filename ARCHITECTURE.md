# Krikbuzz Live — Architecture

## System Architecture

```mermaid
flowchart LR
    UI["React + Vite Frontend"] -->|HTTP REST + JWT| API["FastAPI Backend"]
    UI <-->|WebSocket /ws?matchId=demo&since=N| WSM["ConnectionManager (Per-Match Lock)"]
    API --> AUTH["Auth & RBAC (JWT + bcrypt)"]
    API --> PRED["Prediction Service"]
    API --> CHAT["Chat + Moderation Service"]
    API --> AI["Ask Match AI Service"]
    SIM["Continuous Ball Simulator (3s loop)"] -->|Save ball & score over| DB[("PostgreSQL")]
    SIM -->|Broadcast ball / cycle_reset| WSM
    SIM -->|Async task| COMM["Commentary Service"]
    COMM -->|Save 1 record / ball| DB
    COMM -->|Broadcast commentary| WSM
    COMM -.->|Fallback on error / quota| GROQ["Groq API"]
    CHAT -.->|Fallback on error / quota| GROQ
    AI -.->|Unsupported / fallback| GROQ
    API --> DB
    WSM -->|Atomic missed-ball replay| DB
```

## Database Schema

All tables are defined in `backend/app/models/models.py`:

- **`users`**: `id`, `name`, `email` (unique), `password_hash`, `role` (`fan` | `admin`), `created_at`
- **`matches`**: `id` (`demo`), `team_a`, `team_b`, `status` (`live` | `completed`), `created_at`
- **`innings`**: `id`, `match_id` (FK), `cycle_number` (default `1`), `innings_number`, `batting_team`, `total_runs`, `wickets`, `legal_balls`
  - Unique constraint: `uq_innings_match_cycle_number` on `(match_id, cycle_number, innings_number)`
- **`balls`**: `id`, `match_id` (FK), `innings_id` (FK), `seq`, `over_number`, `ball_number`, `batsman`, `bowler`, `runs`, `extras`, `extra_type`, `is_legal`, `is_wicket`, `created_at`
  - Unique constraint on `(match_id, seq)` and index `idx_ball_match_seq` on `(match_id, seq)`
- **`predictions`**: `id`, `user_id` (FK), `match_id` (FK), `cycle_number` (default `1`), `innings`, `over`, `bucket` (`0-5` | `6-10` | `11+`), `points`, `created_at`
  - Unique constraint: `uq_prediction_user_match_cycle_over` on `(user_id, match_id, cycle_number, innings, over)`
- **`chat_messages`**: `id`, `user_id` (FK), `match_id` (FK), `text`, `is_blocked`, `created_at`
- **`ai_commentary`**: `id`, `ball_id` (FK, unique), `commentary`, `created_at`

## Cycle Support & Simulator Design

- The permanent demo match ID is `demo` (India vs Australia).
- Each innings belongs to a monotonically increasing `cycle_number`.
- Ball sequence numbers (`seq`) continue increasing monotonically across all cycles so WebSocket clients can replay from any `since` cursor without collisions.
- When a cycle reaches 20 overs (`120` legal balls) or `10` wickets:
  1. Predictions for the final over (including partial overs on all-out) are scored.
  2. On the next simulator tick, `start_new_demo_cycle()` inserts a new `Innings` with `cycle_number = max_cycle + 1`, `total_runs = 0`, `wickets = 0`, `legal_balls = 0`.
  3. A `cycle_reset` event is broadcast to all connected WebSocket clients so scoreboards reset cleanly.
  4. All previous cycles' balls, predictions, commentary, and chat remain untouched in PostgreSQL.

## Safe Migration Strategy

`backend/app/database/migrate_cycles.py` performs an idempotent, transactional migration:

1. Verifies row counts before starting.
2. Adds `cycle_number INTEGER NOT NULL DEFAULT 1` to `innings` and `predictions` only if absent.
3. Backfills any `NULL` values to `1`.
4. Drops the legacy non-cycle unique constraints if present.
5. Adds `uq_innings_match_cycle_number` and `uq_prediction_user_match_cycle_over` if absent.
6. Verifies row counts after migration match exactly before committing.

## WebSocket Replay Ordering (Race-Free)

`ConnectionManager.connect_and_replay()` eliminates replay vs live broadcast races:

1. Accepts the WebSocket connection.
2. Acquires the per-match `asyncio.Lock`.
3. Queries PostgreSQL for all balls with `Ball.seq > since` ordered ascending.
4. Sends each missed ball in order while updating `last_sent_seq[websocket]`.
5. Registers the socket in `active_connections[match_id]`.
6. Releases the lock.

Live `broadcast()` acquires the same lock and skips any ball with `seq <= last_sent_seq[websocket]`, guaranteeing strict ordering, zero missed deliveries, and zero duplicates.

## Key Trade-Offs

- **Lock-protected replay vs. maximum throughput:** Holding a per-match `asyncio.Lock` briefly during missed-ball replay guarantees zero gaps or duplicates, trading a small serialization window during reconnect spikes. Parallel `asyncio.gather()` fan-out keeps 50-client live broadcast spread around `47 ms`.
- **PostgreSQL-backed answers vs. pure LLM Q&A:** Factual match queries (score, overs, run rate, top scorer excluding extras) are computed directly from SQL instead of asking an LLM to read raw tables. This prevents hallucinated statistics and keeps Q&A fast even when API quota is exhausted.
- **In-memory rate limiter vs. Redis state:** Chat rate limiting and quota circuit-breaker flags live in process memory for zero extra local setup; moving them to Redis alongside the built-in `REDIS_URL` pub/sub hub enables multi-instance horizontal scaling.
