from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, TypeAdapter

ID = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]


class GameState(BaseModel):
    time_of_day: Literal["morning", "day", "evening", "night"] = "day"
    reputation: int = Field(0, ge=-100, le=100, description="Player standing with this character")
    quest_stage: str = Field("none", max_length=64)


class OfferQuest(BaseModel):
    type: Literal["offer_quest"]
    quest_id: str = Field(max_length=64)


class SetMood(BaseModel):
    type: Literal["set_mood"]
    mood: Literal["friendly", "neutral", "wary", "angry"]


Action = Annotated[OfferQuest | SetMood, Field(discriminator="type")]
ActionAdapter: TypeAdapter[OfferQuest | SetMood] = TypeAdapter(Action)


class TalkRequest(BaseModel):
    player_id: ID
    character_id: ID
    message: str = Field(min_length=1, max_length=500)
    game_state: GameState = GameState()
    stream: bool = False


class TalkResponse(BaseModel):
    reply: str
    actions: list[Action] = []
    outcome: Literal[
        "ok",
        "fallback",
        "refused_content",
        "injection",
        "out_of_world",
        "unknown",
        "guarded",
        "output_blocked",
    ]
    cached: bool = False
    latency_ms: float


class CharacterCard(BaseModel):
    """Public view. Secrets are deliberately not part of this model."""

    id: str
    name: str
    role: str
    personality: str
    speaking_style: str
    knows: list[str]
    facts: list[str]


class MemoryOut(BaseModel):
    id: int
    character_id: str
    kind: str
    text: str
    stale: bool


class MemoriesOut(BaseModel):
    player_id: str
    memories: list[MemoryOut]


class DeletedOut(BaseModel):
    player_id: str
    deleted: int
