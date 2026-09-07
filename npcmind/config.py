from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    db_path: str = ":memory:"
    llm: str = "stub"  # stub | down | slow (see npcmind/llm.py)
    turn_budget_ms: int = 800  # hard wall-clock budget for one /v1/talk turn
    rate_per_min: int = 60
    rate_burst: int = 20
    summarize_after: int = 8  # exchanges per (player, character) before compaction
    keep_recent: int = 4  # newest exchanges kept verbatim after compaction
    api_key: str = ""  # if set, X-API-Key is required on /v1/*

    @classmethod
    def from_env(cls) -> Settings:
        e = os.environ.get
        return cls(
            db_path=e("NPCMIND_DB_PATH", "npcmind.db"),
            llm=e("NPCMIND_LLM", "stub"),
            turn_budget_ms=int(e("NPCMIND_TURN_BUDGET_MS", "800")),
            rate_per_min=int(e("NPCMIND_RATE_PER_MIN", "60")),
            rate_burst=int(e("NPCMIND_RATE_BURST", "20")),
            summarize_after=int(e("NPCMIND_SUMMARIZE_AFTER", "8")),
            keep_recent=int(e("NPCMIND_KEEP_RECENT", "4")),
            api_key=e("NPCMIND_API_KEY", ""),
        )
