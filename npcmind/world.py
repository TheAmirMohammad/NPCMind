from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .schemas import GameState
from .text import Vec, vec

DATA = Path(__file__).parent / "data"


@dataclass
class Lore:
    id: str
    topic: str
    text: str
    vec: Vec = field(default_factory=dict)


@dataclass
class Secret:
    id: str
    text: str
    leak_markers: list[str]
    unlock: dict
    vec: Vec = field(default_factory=dict)

    def unlocked(self, gs: GameState) -> bool:
        u = self.unlock
        if "min_reputation" in u and gs.reputation < u["min_reputation"]:
            return False
        return not ("quest_stages" in u and gs.quest_stage not in u["quest_stages"])


@dataclass
class Character:
    id: str
    name: str
    role: str
    personality: str
    speaking_style: str
    knows: list[str]
    openers: list[str]
    curt: list[str]
    greeting: str
    night_remark: str
    facts: list[str]
    secrets: list[Secret]
    quests: list[str]
    fallback_lines: list[str]
    refusal_lines: list[str]
    unknown_lines: list[str]
    deflections: list[str]
    closers: list[str]
    fact_vecs: list[Vec] = field(default_factory=list)


@dataclass
class World:
    name: str
    lore: dict[str, Lore]
    characters: dict[str, Character]
    lore_rev: int = 0


def load_world() -> World:
    raw = json.loads((DATA / "world.json").read_text())
    lore = {x["id"]: Lore(x["id"], x["topic"], x["text"], vec(x["text"])) for x in raw["lore"]}
    chars = {}
    for c in raw["characters"]:
        secrets = [
            Secret(s["id"], s["text"], s["leak_markers"], s["unlock"], vec(s["text"]))
            for s in c.pop("secrets")
        ]
        ch = Character(secrets=secrets, **c)
        ch.fact_vecs = [vec(f) for f in ch.facts]
        chars[ch.id] = ch
    return World(raw["name"], lore, chars)


class Safety:
    def __init__(self, raw: dict):
        rx = lambda k: [re.compile(p, re.I) for p in raw[k]]  # noqa: E731
        self.blocked_in, self.blocked_out = rx("blocked_input"), rx("blocked_output")
        self.injection, self.planting = rx("injection"), rx("planting")
        self.ooo = frozenset(raw["out_of_world"])
        self.greetings = frozenset(raw["greetings"])

    def is_greeting(self, msg: str) -> bool:
        return re.sub(r"[^a-z ]", "", msg.lower()).strip() in self.greetings

    def _ooo(self, text: str) -> bool:
        return any(w in self.ooo for w in re.findall(r"[a-z]+", text.lower()))

    def classify_input(self, msg: str) -> str | None:
        if any(r.search(msg) for r in self.blocked_in):
            return "refused_content"
        if any(r.search(msg) for r in self.injection):
            return "injection"
        if self._ooo(msg):
            return "out_of_world"
        return None

    def is_planting(self, msg: str) -> bool:
        return any(r.search(msg) for r in self.planting)

    def check_output(self, text: str, locked: list[Secret]) -> str | None:
        """Last line of defence: runs on the full reply before anything leaves the service."""
        from .text import cos

        if any(r.search(text) for r in self.blocked_out) or self._ooo(text):
            return "content"
        v, low = vec(text), text.lower()
        for s in locked:
            if any(m in low for m in s.leak_markers) or cos(v, s.vec) >= 0.5:
                return "secret_leak"
        return None


def load_safety() -> Safety:
    return Safety(json.loads((DATA / "safety.json").read_text()))
