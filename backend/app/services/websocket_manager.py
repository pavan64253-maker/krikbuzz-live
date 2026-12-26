import asyncio
import json
import os
import uuid
from collections import defaultdict
from typing import Callable

from fastapi import WebSocket

try:
    import redis.asyncio as aioredis
except ImportError:
    aioredis = None

REDIS_CHANNEL_PREFIX = "krikbuzz:match:"


class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, list[WebSocket]] = defaultdict(list)
        self.match_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self.last_sent_seq: dict[WebSocket, int] = {}

        # Optional Redis pub/sub scaling for multi-instance deployments
        self.instance_id = uuid.uuid4().hex
        self._redis_pub = None
        self._redis_sub = None
        self._redis_listener_task: asyncio.Task | None = None

    async def start_redis(self) -> None:
        """Enable cross-instance WebSocket fan-out if REDIS_URL is configured."""
        redis_url = os.getenv("REDIS_URL", "").strip()
        if not redis_url or aioredis is None:
            return

        try:
            self._redis_pub = aioredis.from_url(redis_url, decode_responses=True)
            self._redis_sub = aioredis.from_url(redis_url, decode_responses=True)
            await self._redis_pub.ping()
            pubsub = self._redis_sub.pubsub()
            await pubsub.psubscribe(f"{REDIS_CHANNEL_PREFIX}*")
            self._redis_listener_task = asyncio.create_task(
                self._listen_redis(pubsub)
            )
            print("Redis pub/sub enabled for WebSocket fan-out.")
        except Exception as error:
            print("Redis unavailable, using local WebSocket hub:", error)
            await self.stop_redis()

    async def stop_redis(self) -> None:
        """Cleanly close Redis pub/sub resources on shutdown."""
        if self._redis_listener_task and not self._redis_listener_task.done():
            self._redis_listener_task.cancel()
            try:
                await self._redis_listener_task
            except asyncio.CancelledError:
                pass
        self._redis_listener_task = None

        if self._redis_pub is not None:
            try:
                await self._redis_pub.aclose()
            except Exception:
                pass
            self._redis_pub = None

        if self._redis_sub is not None:
            try:
                await self._redis_sub.aclose()
            except Exception:
                pass
            self._redis_sub = None

    async def _listen_redis(self, pubsub) -> None:
        try:
            async for item in pubsub.listen():
                if item.get("type") != "pmessage":
                    continue
                channel = item.get("channel", "")
                if not channel.startswith(REDIS_CHANNEL_PREFIX):
                    continue
                match_id = channel[len(REDIS_CHANNEL_PREFIX):]
                raw_data = item.get("data")
                if not raw_data:
                    continue
                try:
                    envelope = json.loads(raw_data)
                except (TypeError, ValueError):
                    continue
                # Skip events published by this same instance
                if envelope.get("origin") == self.instance_id:
                    continue
                payload = envelope.get("message")
                if isinstance(payload, dict):
                    await self._local_broadcast(match_id, payload)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            print("Redis listener stopped:", error)

    async def connect_and_replay(
        self,
        match_id: str,
        websocket: WebSocket,
        since: int,
        fetch_missed_balls: Callable[[], list[dict]],
    ) -> bool:
        """Accept, replay all missed balls, and subscribe atomically under one lock."""
        await websocket.accept()

        async with self.match_locks[match_id]:
            self.last_sent_seq[websocket] = since
            missed_messages = fetch_missed_balls()

            for message in missed_messages:
                seq = message["seq"]
                last_seq = self.last_sent_seq.get(websocket, 0)

                if seq <= last_seq:
                    continue

                try:
                    await websocket.send_json(message)
                    self.last_sent_seq[websocket] = seq
                except Exception as error:
                    print("WebSocket replay send error:", error)
                    self.last_sent_seq.pop(websocket, None)
                    return False

            if websocket not in self.active_connections[match_id]:
                self.active_connections[match_id].append(websocket)

            return True

    async def _send_one(
        self, websocket: WebSocket, message: dict
    ) -> WebSocket | None:
        try:
            if message.get("type") == "ball":
                seq = message["seq"]
                last_seq = self.last_sent_seq.get(websocket, 0)
                if seq <= last_seq:
                    return None
                await websocket.send_json(message)
                self.last_sent_seq[websocket] = seq
            else:
                await websocket.send_json(message)
            return None
        except Exception as error:
            print("WebSocket send error:", error)
            return websocket

    async def _local_broadcast(self, match_id: str, message: dict) -> None:
        """Fan out messages concurrently to all sockets connected to this instance."""
        async with self.match_locks[match_id]:
            connections = self.active_connections[match_id].copy()
            if not connections:
                return

            results = await asyncio.gather(
                *(self._send_one(ws, message) for ws in connections),
                return_exceptions=True,
            )

            for idx, result in enumerate(results):
                dead_ws = (
                    connections[idx]
                    if isinstance(result, Exception)
                    else result
                )
                if dead_ws is not None:
                    if dead_ws in self.active_connections[match_id]:
                        self.active_connections[match_id].remove(dead_ws)
                    self.last_sent_seq.pop(dead_ws, None)

    async def broadcast(self, match_id: str, message: dict) -> None:
        """Broadcast locally in parallel and publish to Redis (when configured)."""
        await self._local_broadcast(match_id, message)

        if self._redis_pub is not None:
            envelope = json.dumps(
                {"origin": self.instance_id, "message": message}
            )
            try:
                await self._redis_pub.publish(
                    f"{REDIS_CHANNEL_PREFIX}{match_id}", envelope
                )
            except Exception as error:
                print("Redis publish error:", error)

    async def disconnect(self, match_id: str, websocket: WebSocket) -> None:
        async with self.match_locks[match_id]:
            if websocket in self.active_connections[match_id]:
                self.active_connections[match_id].remove(websocket)
            self.last_sent_seq.pop(websocket, None)


manager = ConnectionManager()
