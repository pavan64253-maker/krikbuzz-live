import asyncio
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Safe test-only environment values before importing app modules
os.environ.setdefault(
    "SECRET_KEY", "test-secret-key-for-unit-tests-only-not-for-production"
)
os.environ["GROQ_API_KEY"] = ""

from app.core.security import create_access_token, hash_password
from app.database.connection import Base, get_db
from app.models.models import AICommentary, Ball, Innings, Match, Prediction, User
from app.routes import (
    auth,
    chat,
    match_ai,
    matches,
    predictions,
    simulator,
    websocket,
)
from app.services import (
    commentary_service,
    match_ai_service,
    moderation_service,
    simulator as sim_service,
)
from app.services.prediction_service import (
    calculate_points,
    get_run_bucket,
    score_predictions,
)
from app.services.websocket_manager import ConnectionManager


class KrikbuzzCoreTests(unittest.TestCase):
    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.engine = create_engine(
            f"sqlite:///{self.db_path}",
            connect_args={"check_same_thread": False},
        )
        self.SessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=self.engine
        )
        Base.metadata.create_all(bind=self.engine)

        app = FastAPI()
        app.include_router(auth.router)
        app.include_router(matches.router)
        app.include_router(predictions.router)
        app.include_router(chat.router)
        app.include_router(match_ai.router)
        app.include_router(simulator.router)
        app.include_router(websocket.router)

        @app.get("/api/health")
        async def health():
            return {"status": "ok"}

        def override_get_db():
            db = self.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self._orig_ws_session = websocket.SessionLocal
        websocket.SessionLocal = self.SessionLocal

        # Reset in-memory state between tests
        chat.user_messages.clear()
        sim_service.resume_simulator()

        self.client = TestClient(app)

    def tearDown(self):
        websocket.SessionLocal = self._orig_ws_session
        self.engine.dispose()
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def _create_user(self, db, name, email, password="password123", role="fan"):
        user = User(
            name=name,
            email=email,
            password_hash=hash_password(password),
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token = create_access_token({"sub": str(user.id), "role": user.role})
        return user, token

    def test_health_auth_and_admin_rbac(self):
        self.assertEqual(self.client.get("/api/health").json(), {"status": "ok"})

        # Signup always assigns role="fan" even if role="admin" is supplied
        resp = self.client.post(
            "/api/auth/signup",
            json={
                "name": "Alice Fan",
                "email": "ALICE@Example.com",
                "password": "password123",
                "role": "admin",
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["user"]["role"], "fan")
        self.assertEqual(data["user"]["email"], "alice@example.com")
        fan_token = data["token"]

        # Duplicate email rejected
        dup = self.client.post(
            "/api/auth/signup",
            json={
                "name": "Alice Again",
                "email": "alice@example.com",
                "password": "password123",
            },
        )
        self.assertEqual(dup.status_code, 409)

        # Login succeeds
        login = self.client.post(
            "/api/auth/login",
            json={"email": "alice@example.com", "password": "password123"},
        )
        self.assertEqual(login.status_code, 200)

        # /api/auth/me returns user profile
        me = self.client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {fan_token}"}
        )
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["email"], "alice@example.com")

        # Seed demo match and admin user
        db = self.SessionLocal()
        try:
            sim_service.initialize_demo_match(db)
            _, admin_token = self._create_user(
                db, "Admin User", "admin@example.com", role="admin"
            )
        finally:
            db.close()

        # Fans cannot access simulator admin endpoints
        for endpoint in ["simulate", "pause", "resume"]:
            r = self.client.post(
                f"/api/matches/demo/{endpoint}",
                headers={"Authorization": f"Bearer {fan_token}"},
            )
            self.assertEqual(r.status_code, 403)

        # Admin can pause, resume, and trigger simulate
        pause_r = self.client.post(
            "/api/matches/demo/pause",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        self.assertEqual(pause_r.status_code, 200)
        self.assertTrue(sim_service.is_simulator_paused())

        with patch.object(simulator, "start_simulator_task") as mock_start:
            resume_r = self.client.post(
                "/api/matches/demo/resume",
                headers={"Authorization": f"Bearer {admin_token}"},
            )
            self.assertEqual(resume_r.status_code, 200)
            self.assertFalse(sim_service.is_simulator_paused())
            mock_start.assert_called_once()

            sim_r = self.client.post(
                "/api/matches/demo/simulate",
                headers={"Authorization": f"Bearer {admin_token}"},
            )
            self.assertEqual(sim_r.status_code, 200)
            self.assertEqual(mock_start.call_count, 2)

    def test_prediction_buckets_and_points(self):
        self.assertEqual(get_run_bucket(0), "0-5")
        self.assertEqual(get_run_bucket(5), "0-5")
        self.assertEqual(get_run_bucket(6), "6-10")
        self.assertEqual(get_run_bucket(10), "6-10")
        self.assertEqual(get_run_bucket(11), "11+")

        self.assertEqual(calculate_points("0-5", "0-5"), 10)
        self.assertEqual(calculate_points("0-5", "6-10"), 3)
        self.assertEqual(calculate_points("6-10", "11+"), 3)
        self.assertEqual(calculate_points("0-5", "11+"), 0)

    def test_cycle_predictions_locking_and_leaderboard_aggregation(self):
        db = self.SessionLocal()
        try:
            user, token = self._create_user(db, "Bob", "bob@example.com")
            innings1 = sim_service.initialize_demo_match(db)
            self.assertEqual(innings1.match_id, "demo")
            self.assertEqual(innings1.cycle_number, 1)

            headers = {"Authorization": f"Bearer {token}"}

            # Invalid bucket rejected
            bad = self.client.post(
                "/api/matches/demo/predictions",
                json={"innings": 1, "over": 1, "bucket": "20+"},
                headers=headers,
            )
            self.assertEqual(bad.status_code, 422)

            # Valid prediction for Cycle 1 Over 1
            p1 = self.client.post(
                "/api/matches/demo/predictions",
                json={"innings": 1, "over": 1, "bucket": "6-10"},
                headers=headers,
            )
            self.assertEqual(p1.status_code, 200)
            self.assertEqual(p1.json()["cycle_number"], 1)

            # Duplicate prediction in same cycle/over rejected
            dup = self.client.post(
                "/api/matches/demo/predictions",
                json={"innings": 1, "over": 1, "bucket": "0-5"},
                headers=headers,
            )
            self.assertEqual(dup.status_code, 409)

            # Bowl 6 legal balls totaling 8 runs (bucket 6-10 -> 10 pts)
            for i in range(6):
                runs = 2 if i < 2 else 1
                db.add(
                    Ball(
                        match_id="demo",
                        innings_id=innings1.id,
                        seq=i + 1,
                        over_number=1,
                        ball_number=i + 1,
                        batsman="Virat Kohli",
                        bowler="Mitchell Starc",
                        runs=runs,
                        extras=0,
                        is_legal=True,
                        is_wicket=False,
                    )
                )
                innings1.total_runs += runs
                innings1.legal_balls += 1
            db.commit()

            # Locked once over started
            locked = self.client.post(
                "/api/matches/demo/predictions",
                json={"innings": 1, "over": 1, "bucket": "6-10"},
                headers=headers,
            )
            self.assertEqual(locked.status_code, 400)

            # Scoring twice is idempotent
            score_predictions(db, "demo", 1, 1, 1)
            score_predictions(db, "demo", 1, 1, 1)

            lb1 = self.client.get("/api/matches/demo/leaderboard").json()["leaderboard"]
            self.assertEqual(
                lb1, [{"rank": 1, "user_id": user.id, "name": "Bob", "points": 10}]
            )

            # Start Cycle 2 -> resets scoreboard & lets user predict Over 1 again
            innings2 = sim_service.start_new_demo_cycle(db)
            self.assertEqual(innings2.cycle_number, 2)
            self.assertEqual(innings2.total_runs, 0)
            self.assertEqual(innings2.wickets, 0)
            self.assertEqual(innings2.legal_balls, 0)

            p2 = self.client.post(
                "/api/matches/demo/predictions",
                json={"innings": 1, "over": 1, "bucket": "0-5"},
                headers=headers,
            )
            self.assertEqual(p2.status_code, 200)
            self.assertEqual(p2.json()["cycle_number"], 2)

            # Bowl 6 legal balls totaling 7 runs in Cycle 2 (adjacent -> 3 pts)
            for i in range(6):
                runs = 2 if i == 0 else 1
                db.add(
                    Ball(
                        match_id="demo",
                        innings_id=innings2.id,
                        seq=7 + i,
                        over_number=1,
                        ball_number=i + 1,
                        batsman="Rohit Sharma",
                        bowler="Pat Cummins",
                        runs=runs,
                        extras=0,
                        is_legal=True,
                        is_wicket=False,
                    )
                )
                innings2.total_runs += runs
                innings2.legal_balls += 1
            db.commit()

            score_predictions(db, "demo", 2, 1, 1)

            # Leaderboard aggregates across cycles: 10 + 3 = 13 pts
            lb2 = self.client.get("/api/matches/demo/leaderboard").json()["leaderboard"]
            self.assertEqual(
                lb2, [{"rank": 1, "user_id": user.id, "name": "Bob", "points": 13}]
            )

            # GET /api/matches returns Cycle 2 only
            matches_resp = self.client.get("/api/matches").json()
            demo_match = next(m for m in matches_resp if m["id"] == "demo")
            self.assertEqual(demo_match["cycle_number"], 2)
            self.assertEqual(len(demo_match["innings"]), 1)
            self.assertEqual(demo_match["innings"][0]["runs"], 7)

            # Previous cycle balls are preserved
            balls_resp = self.client.get("/api/matches/demo/balls?since=0").json()[
                "balls"
            ]
            self.assertEqual([b["seq"] for b in balls_resp], list(range(1, 13)))
        finally:
            db.close()

    def test_partial_over_scored_when_innings_ends_all_out(self):
        db = self.SessionLocal()
        try:
            user, _ = self._create_user(db, "Cara", "cara@example.com")
            innings = sim_service.initialize_demo_match(db)
            db.add(
                Prediction(
                    user_id=user.id,
                    match_id="demo",
                    cycle_number=1,
                    innings=1,
                    over=1,
                    bucket="0-5",
                )
            )
            innings.wickets = 10
            innings.total_runs = 2
            innings.legal_balls = 2
            db.add(
                Ball(
                    match_id="demo",
                    innings_id=innings.id,
                    seq=1,
                    over_number=1,
                    ball_number=1,
                    batsman="Player",
                    bowler="Bowler",
                    runs=2,
                    extras=0,
                    is_legal=True,
                    is_wicket=True,
                )
            )
            db.commit()

            score_predictions(db, "demo", 1, 1, 1)
            pred = db.query(Prediction).filter(Prediction.user_id == user.id).first()
            self.assertEqual(pred.points, 10)
        finally:
            db.close()

    def test_match_ai_top_scorer_excludes_extras_and_refuses_unsupported(self):
        db = self.SessionLocal()
        try:
            _, token = self._create_user(db, "Fan", "fan@example.com")
            innings = sim_service.initialize_demo_match(db)

            # Player A: 4 bat runs + 0 extras; Player B: 1 bat run + 10 extras
            ball1 = Ball(
                match_id="demo",
                innings_id=innings.id,
                seq=1,
                over_number=1,
                ball_number=1,
                batsman="Player A",
                bowler="Bowler X",
                runs=4,
                extras=0,
                is_legal=True,
                is_wicket=False,
            )
            ball2 = Ball(
                match_id="demo",
                innings_id=innings.id,
                seq=2,
                over_number=1,
                ball_number=2,
                batsman="Player B",
                bowler="Bowler X",
                runs=1,
                extras=10,
                extra_type="wide",
                is_legal=False,
                is_wicket=False,
            )
            db.add_all([ball1, ball2])
            db.commit()
            db.add(
                AICommentary(
                    ball_id=ball2.id, commentary="Wide ball! Extra run added."
                )
            )
            innings.total_runs = 15
            innings.legal_balls = 1
            db.commit()

            top = match_ai_service.ask_match_ai(db, "demo", "Who is the top scorer?")
            self.assertIn("Player A", top)
            self.assertIn("4", top)

            score = match_ai_service.ask_match_ai(
                db, "demo", "What is the current score?"
            )
            self.assertIn("15/0", score)
            self.assertIn("0.1", score)

            # Unsupported question returns explicit refusal
            unsupported = match_ai_service.ask_match_ai(
                db, "demo", "What is the weather forecast tomorrow?"
            )
            self.assertEqual(unsupported, match_ai_service.UNAVAILABLE)

            # API endpoint
            resp = self.client.post(
                "/api/matches/demo/ask",
                json={"question": "What is the batting team?"},
                headers={"Authorization": f"Bearer {token}"},
            )
            self.assertEqual(resp.status_code, 200)
            self.assertIn("India", resp.json()["answer"])

            # Local commentary fallback
            text = commentary_service.generate_commentary(
                {
                    "runs": 4,
                    "extras": 0,
                    "is_wicket": False,
                    "over_number": 1,
                    "ball_number": 1,
                }
            )
            self.assertIn("FOUR", text)

            # Saved commentary API
            comm_resp = self.client.get("/api/matches/demo/commentary")
            self.assertEqual(comm_resp.status_code, 200)
            self.assertEqual(len(comm_resp.json()["commentary"]), 1)
        finally:
            db.close()

    def test_chat_history_and_moderation(self):
        db = self.SessionLocal()
        try:
            _, token = self._create_user(db, "Dan", "dan@example.com")
            sim_service.initialize_demo_match(db)
        finally:
            db.close()

        headers = {"Authorization": f"Bearer {token}"}
        ok = self.client.post(
            "/api/matches/demo/chat",
            json={"text": "Great match today!"},
            headers=headers,
        )
        self.assertEqual(ok.status_code, 200)

        blocked = self.client.post(
            "/api/matches/demo/chat",
            json={"text": "You are an idiot"},
            headers=headers,
        )
        self.assertEqual(blocked.status_code, 422)

        history = self.client.get("/api/matches/demo/chat").json()["messages"]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["text"], "Great match today!")
        self.assertTrue(moderation_service.local_moderation("Nice shot!"))
        self.assertFalse(moderation_service.local_moderation("stupid player"))

    def test_websocket_replay_order_and_race_safety(self):
        db = self.SessionLocal()
        try:
            innings = sim_service.initialize_demo_match(db)
            for i in range(1, 6):
                db.add(
                    Ball(
                        match_id="demo",
                        innings_id=innings.id,
                        seq=i,
                        over_number=1,
                        ball_number=i,
                        batsman="Virat Kohli",
                        bowler="Mitchell Starc",
                        runs=1,
                        extras=0,
                        is_legal=True,
                        is_wicket=False,
                    )
                )
            db.commit()
        finally:
            db.close()

        with self.client.websocket_connect("/ws?matchId=demo&since=2") as ws:
            seqs = [ws.receive_json()["seq"] for _ in range(3)]
            self.assertEqual(seqs, [3, 4, 5])

        # Verify concurrent replay + live broadcast produces strictly increasing unique seqs
        class FakeWS:
            def __init__(self):
                self.sent = []

            async def accept(self):
                pass

            async def send_json(self, msg):
                self.sent.append(msg)

        async def scenario():
            mgr = ConnectionManager()
            ws = FakeWS()
            missed = [
                {"type": "ball", "seq": 1},
                {"type": "ball", "seq": 2},
                {"type": "ball", "seq": 3},
            ]

            async def connect_task():
                await mgr.connect_and_replay("demo", ws, 0, lambda: missed)

            async def broadcast_task():
                await mgr.broadcast("demo", {"type": "ball", "seq": 3})
                await mgr.broadcast("demo", {"type": "ball", "seq": 4})

            await asyncio.gather(connect_task(), broadcast_task())
            return [m["seq"] for m in ws.sent]

        received = asyncio.run(scenario())
        self.assertEqual(received, sorted(set(received)))
        self.assertIn(4, received)

    def test_simulator_auto_cycles_and_keeps_seq_increasing(self):
        db = self.SessionLocal()
        try:
            innings1 = sim_service.initialize_demo_match(db)
            innings1.wickets = 10
            innings1.legal_balls = 60
            db.add(
                Ball(
                    match_id="demo",
                    innings_id=innings1.id,
                    seq=50,
                    over_number=10,
                    ball_number=6,
                    batsman="Arshdeep Singh",
                    bowler="Mitchell Starc",
                    runs=0,
                    extras=0,
                    is_legal=True,
                    is_wicket=True,
                )
            )
            db.commit()

            innings2 = sim_service.start_new_demo_cycle(db)
            self.assertEqual(innings2.cycle_number, 2)
            self.assertEqual(innings2.innings_number, 1)

            ball, current_innings = sim_service.simulate_one_ball(db)
            self.assertEqual(current_innings.cycle_number, 2)
            self.assertEqual(ball.seq, 51)
            self.assertEqual(ball.innings_id, innings2.id)

            # Cycle 1 data untouched
            self.assertEqual(
                db.query(Ball).filter(Ball.innings_id == innings1.id).count(), 1
            )
            self.assertEqual(
                db.query(Innings).filter(Innings.match_id == "demo").count(), 2
            )
        finally:
            db.close()

    def test_fifty_concurrent_ws_clients_fanout_under_one_second(self):
        import time

        class FastFakeWS:
            def __init__(self):
                self.received = []

            async def accept(self):
                pass

            async def send_json(self, msg):
                await asyncio.sleep(0.002)
                self.received.append(msg)

        async def scenario():
            mgr = ConnectionManager()
            clients = [FastFakeWS() for _ in range(50)]
            for c in clients:
                await mgr.connect_and_replay("demo", c, 0, lambda: [])

            start = time.monotonic()
            await mgr.broadcast("demo", {"type": "ball", "seq": 1, "runs": 4})
            elapsed = time.monotonic() - start
            return elapsed, [len(c.received) for c in clients]

        elapsed, counts = asyncio.run(scenario())
        self.assertEqual(counts, [1] * 50)
        self.assertLess(elapsed, 1.0)

    def test_innings_summary_returns_three_grounded_highlights(self):
        db = self.SessionLocal()
        try:
            innings = sim_service.initialize_demo_match(db)
            innings.total_runs = 14
            innings.wickets = 1
            innings.legal_balls = 6
            db.add_all(
                [
                    Ball(
                        match_id="demo",
                        innings_id=innings.id,
                        seq=1,
                        over_number=1,
                        ball_number=1,
                        batsman="Rohit Sharma",
                        bowler="Mitchell Starc",
                        runs=6,
                        extras=0,
                        is_legal=True,
                        is_wicket=False,
                    ),
                    Ball(
                        match_id="demo",
                        innings_id=innings.id,
                        seq=2,
                        over_number=1,
                        ball_number=2,
                        batsman="Virat Kohli",
                        bowler="Mitchell Starc",
                        runs=4,
                        extras=4,
                        extra_type="wide",
                        is_legal=False,
                        is_wicket=True,
                    ),
                ]
            )
            db.commit()

            resp = self.client.get("/api/matches/demo/summary")
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(len(data["highlights"]), 3)
            self.assertIn("14/1", data["highlights"][0])
            self.assertIn("Rohit Sharma", data["highlights"][1])
        finally:
            db.close()

    def test_redis_pubsub_envelope_relays_remote_and_skips_self(self):
        import json as _json

        class FakeWS:
            def __init__(self):
                self.received = []

            async def accept(self):
                pass

            async def send_json(self, msg):
                self.received.append(msg)

        class FakePubSub:
            def __init__(self, items):
                self._items = items

            async def listen(self):
                for item in self._items:
                    yield item

        class FakeRedis:
            def __init__(self):
                self.published = []

            async def publish(self, channel, payload):
                self.published.append((channel, payload))

            async def aclose(self):
                pass

        async def scenario():
            mgr = ConnectionManager()
            ws = FakeWS()
            await mgr.connect_and_replay("demo", ws, 0, lambda: [])

            fake_redis = FakeRedis()
            mgr._redis_pub = fake_redis

            await mgr.broadcast("demo", {"type": "ball", "seq": 10, "runs": 4})
            self.assertEqual(len(fake_redis.published), 1)
            ch, env_str = fake_redis.published[0]
            self.assertEqual(ch, "krikbuzz:match:demo")
            self.assertEqual(_json.loads(env_str)["origin"], mgr.instance_id)

            # Simulate receiving own message (must skip) + remote instance message (must relay)
            pubsub = FakePubSub(
                [
                    {
                        "type": "pmessage",
                        "channel": "krikbuzz:match:demo",
                        "data": env_str,
                    },
                    {
                        "type": "pmessage",
                        "channel": "krikbuzz:match:demo",
                        "data": _json.dumps(
                            {
                                "origin": "remote-instance-xyz",
                                "message": {"type": "ball", "seq": 11, "runs": 6},
                            }
                        ),
                    },
                ]
            )
            await mgr._listen_redis(pubsub)
            return [m["seq"] for m in ws.received]

        seqs = asyncio.run(scenario())
        self.assertEqual(seqs, [10, 11])


if __name__ == "__main__":
    unittest.main()
