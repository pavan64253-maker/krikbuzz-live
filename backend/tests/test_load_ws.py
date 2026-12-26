"""Real-network 50-concurrent-client WebSocket load & latency verification.

Usage (against a running Krikbuzz Live backend):
    python tests/test_load_ws.py
"""

import asyncio
import json
import sys
import time
import urllib.request

import websockets

API_URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
WS_URL = API_URL.replace("http", "ws", 1)
CLIENT_COUNT = 50


def get_latest_seq() -> int:
    with urllib.request.urlopen(
        f"{API_URL}/api/matches/demo/balls?since=0", timeout=5
    ) as resp:
        balls = json.loads(resp.read().decode()).get("balls", [])
        return balls[-1]["seq"] if balls else 0


async def client_worker(
    idx: int,
    initial_since: int,
    all_ready: asyncio.Event,
    ready_counter: list,
    target_seq_box: list,
    results: dict,
):
    url = f"{WS_URL}/ws?matchId=demo&since={initial_since}"
    async with websockets.connect(url, open_timeout=15) as ws:
        ready_counter.append(idx)
        if len(ready_counter) == CLIENT_COUNT:
            # Snapshot latest seq AFTER all 50 sockets are connected, target next live ball
            target_seq_box[0] = get_latest_seq() + 1
            all_ready.set()

        await all_ready.wait()
        target_seq = target_seq_box[0]

        while True:
            raw = await asyncio.wait_for(ws.recv(), timeout=15.0)
            msg = json.loads(raw)
            if msg.get("type") == "ball" and msg.get("seq", 0) >= target_seq:
                results[idx] = (msg["seq"], time.monotonic())
                return


async def run_load_test():
    since = get_latest_seq()
    print(f"Connecting {CLIENT_COUNT} real WebSocket clients since seq={since}...")
    all_ready = asyncio.Event()
    ready_counter = []
    target_seq_box = [None]
    results = {}

    tasks = [
        asyncio.create_task(
            client_worker(i, since, all_ready, ready_counter, target_seq_box, results)
        )
        for i in range(CLIENT_COUNT)
    ]
    await asyncio.gather(*tasks)

    seqs = [v[0] for v in results.values()]
    times = [v[1] for v in results.values()]
    spread_ms = (max(times) - min(times)) * 1000.0
    print(
        f"ALL 50 CONNECTED -> Live ball seq={min(seqs)}..{max(seqs)} received by "
        f"{len(results)}/{CLIENT_COUNT} clients! Fan-out spread={spread_ms:.1f} ms"
    )
    assert len(results) == CLIENT_COUNT, "Not all clients received the live ball!"
    assert min(seqs) == max(seqs), "Clients did not align on the same live ball!"
    assert spread_ms < 1000.0, f"Fan-out spread {spread_ms:.1f} ms >= 1000 ms"
    print("PASS: All 50 real WebSocket clients received the live ball within 1 second.")


if __name__ == "__main__":
    asyncio.run(run_load_test())
