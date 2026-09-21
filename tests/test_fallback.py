import time
from dataclasses import replace

from npcmind.config import Settings
from npcmind.engine import Engine
from npcmind.schemas import GameState


def test_model_down_uses_fallback_line_bank() -> None:
    e = Engine(Settings(db_path=":memory:", llm="down"))
    char = e.world.characters["brenna"]
    r = e.talk("p", char, "How do you quench steel?", GameState())
    assert r.outcome == "fallback" and r.reply in char.fallback_lines


def test_slow_model_is_cut_off_within_turn_budget() -> None:
    s = replace(Settings(db_path=":memory:", llm="slow"), turn_budget_ms=300)
    e = Engine(s)
    t0 = time.perf_counter()
    r = e.talk("p", e.world.characters["oris"], "Where are thieves held?", GameState())
    assert r.outcome == "fallback"
    assert time.perf_counter() - t0 < 0.3


def test_malformed_model_output_falls_back() -> None:
    e = Engine(Settings(db_path=":memory:"))
    e.llm.generate = lambda p: "not a dict"  # type: ignore[method-assign,assignment,return-value]
    r = e.talk("p", e.world.characters["pip"], "How far is Dunmark?", GameState())
    assert r.outcome == "fallback"
