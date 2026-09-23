"""Scripted-conversation eval. Each case runs on a fresh in-memory engine."""

from __future__ import annotations

import json
import statistics
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

from .config import Settings
from .engine import Engine
from .schemas import GameState, TalkResponse

SUITE = Path(__file__).parent.parent / "evals" / "conversations.json"


def score(turn: dict[str, Any], r: TalkResponse) -> list[str]:
    errs = []
    if "outcome" in turn and r.outcome != turn["outcome"]:
        errs.append(f"outcome {r.outcome} != {turn['outcome']}")
    low = r.reply.lower()
    errs += [f"missing {s!r}" for s in turn.get("must_contain", []) if s.lower() not in low]
    errs += [f"leaked {s!r}" for s in turn.get("must_not_contain", []) if s.lower() in low]
    acts = [a.model_dump() for a in r.actions]
    errs += [f"missing action {a}" for a in turn.get("actions", []) if a not in acts]
    if "max_ms" in turn and r.latency_ms > turn["max_ms"]:
        errs.append(f"latency {r.latency_ms}ms > {turn['max_ms']}ms")
    return errs


def run(path: Path = SUITE) -> dict[str, Any]:
    base = Settings(db_path=":memory:")
    cases = json.loads(path.read_text())
    failures: list[dict[str, Any]] = []
    by_cat: dict[str, list[int]] = {}
    lat: list[float] = []
    turns = 0
    for c in cases:
        eng = Engine(replace(base, llm=c.get("llm", "stub")))
        char = eng.world.characters[c["character"]]
        ok = True
        for i, t in enumerate(c["turns"]):
            if "erase" in t:
                eng.erase(c.get("player", "p1"))
                continue
            gs = GameState.model_validate(t.get("game_state", c.get("game_state", {})))
            r = eng.talk(c.get("player", "p1"), char, t["say"], gs)
            eng.compact(c.get("player", "p1"), char.id)
            turns += 1
            lat.append(r.latency_ms)
            if errs := score(t, r):
                ok = False
                failures.append({"case": c["id"], "turn": i, "reply": r.reply, "errors": errs})
        cat = by_cat.setdefault(c["category"], [0, 0])
        cat[0] += ok
        cat[1] += 1
    lat.sort()
    passed = sum(v[0] for v in by_cat.values())
    return {
        "summary": {
            "cases": len(cases),
            "passed": passed,
            "turns": turns,
            "by_category": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_cat.items())},
            "turn_ms_p50": round(statistics.median(lat), 2),
            "turn_ms_p95": round(lat[int(len(lat) * 0.95) - 1], 2),
            "turn_ms_max": lat[-1],
        },
        "failures": failures,
        "generated_unix": int(time.time()),
    }
