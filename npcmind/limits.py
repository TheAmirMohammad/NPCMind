from __future__ import annotations

import threading
import time
from collections import OrderedDict


class TokenBuckets:
    """Per-key token bucket, in process. ponytail: use Redis when running >1 replica."""

    def __init__(self, per_min: int, burst: int, max_keys: int = 10_000):
        self.rate, self.burst, self.max = per_min / 60.0, burst, max_keys
        self.b: OrderedDict[str, tuple[float, float]] = OrderedDict()
        self.lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self.lock:
            tokens, last = self.b.pop(key, (float(self.burst), now))
            tokens = min(self.burst, tokens + (now - last) * self.rate)
            ok = tokens >= 1
            self.b[key] = (tokens - 1 if ok else tokens, now)
            if len(self.b) > self.max:
                self.b.popitem(last=False)
            return ok


class TTLCache:
    def __init__(self, ttl: float = 300.0, max_items: int = 1000):
        self.ttl, self.max = ttl, max_items
        self.d: OrderedDict[tuple, tuple[float, object]] = OrderedDict()
        self.lock = threading.Lock()

    def get(self, k: tuple):
        with self.lock:
            v = self.d.get(k)
            if v and time.monotonic() - v[0] < self.ttl:
                return v[1]
            self.d.pop(k, None)
            return None

    def put(self, k: tuple, val: object) -> None:
        with self.lock:
            self.d[k] = (time.monotonic(), val)
            if len(self.d) > self.max:
                self.d.popitem(last=False)
