from prometheus_client import Counter, Histogram

TURNS = Counter("npcmind_turns_total", "Talk turns by outcome", ["outcome"])
TURN_SECONDS = Histogram(
    "npcmind_turn_seconds",
    "End-to-end /v1/talk turn latency",
    ["outcome"],
    buckets=(0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 0.8, 1.5, 3),
)
CACHE = Counter("npcmind_cache_total", "Greeting cache lookups", ["result"])
MEM_WRITES = Counter("npcmind_memory_writes_total", "Memories written", ["kind"])
MEM_REJECTED = Counter("npcmind_memory_rejected_total", "Memory writes refused", ["reason"])
SUMMARIES = Counter("npcmind_summaries_total", "Compaction runs")
OUT_BLOCKED = Counter("npcmind_output_blocked_total", "Model replies blocked", ["reason"])
ACTIONS_REJECTED = Counter("npcmind_actions_rejected_total", "Model actions failing validation")
RATE_LIMITED = Counter("npcmind_rate_limited_total", "Requests refused by the rate limiter")
ERASURES = Counter("npcmind_erasures_total", "Player memory erasure requests")
