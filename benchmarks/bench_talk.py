"""In-process /v1/talk latency through the full HTTP stack (TestClient, no network).

uv run python benchmarks/bench_talk.py [turns]
"""

import json
import statistics
import sys
import time

from fastapi.testclient import TestClient

from npcmind.api import create_app
from npcmind.config import Settings

MSGS = [
    "hello",
    "How do you quench steel?",
    "Where does iron come from?",
    "Any work for me?",
    "What about the wax seal?",
    "Tell me about the spaceship",
    "Who rules the valley?",
]

n = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
c = TestClient(create_app(Settings(db_path=":memory:", rate_per_min=10**9, rate_burst=10**9)))
lat = []
for i in range(n):
    body = {"player_id": f"p{i % 50}", "character_id": "brenna", "message": MSGS[i % len(MSGS)]}
    t0 = time.perf_counter()
    assert c.post("/v1/talk", json=body).status_code == 200
    lat.append((time.perf_counter() - t0) * 1000)
lat.sort()
print(
    json.dumps(
        {
            "turns": n,
            "p50_ms": round(statistics.median(lat), 2),
            "p95_ms": round(lat[int(n * 0.95) - 1], 2),
            "p99_ms": round(lat[int(n * 0.99) - 1], 2),
        }
    )
)
