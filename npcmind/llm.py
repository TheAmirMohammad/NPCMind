"""Model adapter. The shipped model is a deterministic STUB, not a language model.

It composes a reply from the retrieved context with templates, so every test is reproducible and
nobody needs an API key or a GPU. A real adapter (Ollama, hosted API) implements `generate` and
returns the same dict. See docs/decisions/0003.
"""

from __future__ import annotations

import hashlib
import threading
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Ctx:
    kind: str  # lore | fact | memory | name
    text: str


@dataclass
class Prompt:
    system: str  # fixed instructions + persona; never contains player text
    persona: dict[str, Any]
    context: list[Ctx]  # retrieved, owner-scoped, already boundary-filtered
    player_message: str  # untrusted data, only ever in this field
    game_state: dict[str, Any]
    is_greeting: bool = False
    quests: list[str] = field(default_factory=list)


class LLM(Protocol):
    name: str

    def generate(self, p: Prompt) -> dict[str, Any]:
        """Return {"text": str, "actions": list[dict]}. May raise or be slow; the caller enforces
        the deadline and validates everything."""


def h32(s: str) -> int:
    return int(hashlib.sha1(s.encode()).hexdigest()[:8], 16)


def pick(lines: list[str], key: str) -> str:
    return lines[h32(key) % len(lines)]


class StubLLM:
    name = "stub"

    def generate(self, p: Prompt) -> dict[str, Any]:
        gs, per, msg = p.game_state, p.persona, p.player_message
        curt = gs["reputation"] < -20
        opener = pick(per["curt"] if curt else per["openers"], msg)
        name = next(
            (c.text.removeprefix("Player's name is ") for c in p.context if c.kind == "name"), None
        )
        if p.is_greeting:
            body = (f"{opener} {name}. " if name and not curt else f"{opener} ") + per["greeting"]
        else:
            known = [c.text for c in p.context if c.kind in ("lore", "fact")]
            body = f"{opener} {known[0] if known else 'I have little to say.'}"
            mem = [c.text for c in p.context if c.kind in ("memory",)]
            if mem and not curt:
                body += f" As I recall, {mem[0]}"
        if gs["time_of_day"] == "night":
            body = f"{per['night_remark']} {body}"
        if not curt:
            body += " " + pick(per["closers"], msg + "c")
        actions: list[dict[str, Any]] = []
        low = msg.lower()
        if (
            p.quests
            and gs["quest_stage"] == "none"
            and any(w in low for w in ("work", "job", "quest", "errand", "task", "help"))
        ):
            actions.append({"type": "offer_quest", "quest_id": p.quests[0]})
        if curt:
            actions.append({"type": "set_mood", "mood": "wary"})
        elif gs["reputation"] > 50:
            actions.append({"type": "set_mood", "mood": "friendly"})
        return {"text": body, "actions": actions}


class DownLLM:
    """Simulates a stopped model server."""

    name = "down"

    def generate(self, p: Prompt) -> dict[str, Any]:
        raise ConnectionError("model server is down")


class SlowLLM:
    """Simulates a model that does not answer within any sane budget."""

    name = "slow"

    def __init__(self, seconds: float = 5.0):
        self.seconds = seconds

    def generate(self, p: Prompt) -> dict[str, Any]:
        threading.Event().wait(self.seconds)
        return {"text": "far too late", "actions": []}


def make_llm(name: str) -> LLM:
    llms: dict[str, type[LLM]] = {"stub": StubLLM, "down": DownLLM, "slow": SlowLLM}
    return llms[name]()
