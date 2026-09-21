from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterator
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, StreamingResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from . import metrics as m
from .config import Settings
from .engine import Engine
from .limits import TokenBuckets
from .schemas import (
    ID,
    CharacterCard,
    DeletedOut,
    MemoriesOut,
    MemoryOut,
    TalkRequest,
    TalkResponse,
)
from .world import Character

log = logging.getLogger("npcmind")
STATIC = Path(__file__).parent / "static"


def create_app(settings: Settings | None = None, engine: Engine | None = None) -> FastAPI:
    s = settings or Settings.from_env()
    eng = engine or Engine(s)
    buckets = TokenBuckets(s.rate_per_min, s.rate_burst)
    app = FastAPI(
        title="NPC Mind",
        version="0.1.0",
        description="Grounded NPC dialogue with character memory and guardrails.",
    )
    app.state.engine = eng

    def auth(x_api_key: str = Header("", alias="X-API-Key")) -> None:
        if s.api_key and x_api_key != s.api_key:
            raise HTTPException(401, "invalid or missing X-API-Key")

    def character(cid: str) -> Character:
        ch = eng.world.characters.get(cid)
        if not ch:
            raise HTTPException(404, f"unknown character {cid!r}")
        return ch

    @app.middleware("http")
    async def access_log(request: Request, call_next):  # type: ignore[no-untyped-def]
        t0 = time.perf_counter()
        resp = await call_next(request)
        log.info(
            json.dumps(
                {
                    "path": request.url.path,
                    "method": request.method,
                    "status": resp.status_code,
                    "ms": round((time.perf_counter() - t0) * 1000, 2),
                }
            )
        )
        return resp

    @app.get("/healthz", tags=["ops"])
    def healthz() -> dict[str, str]:
        eng.store.ping()
        return {"status": "ok", "model": eng.llm.name}

    @app.get("/metrics", tags=["ops"], include_in_schema=False)
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/", include_in_schema=False)
    def index() -> HTMLResponse:
        return HTMLResponse((STATIC / "index.html").read_text())

    @app.post(
        "/v1/talk",
        response_model=TalkResponse,
        dependencies=[Depends(auth)],
        responses={
            200: {
                "content": {"application/x-ndjson": {}},
                "description": "JSON, or NDJSON chunks when stream=true",
            }
        },
    )
    def talk(req: TalkRequest, bg: BackgroundTasks) -> Response | TalkResponse:
        if not buckets.allow(req.player_id):
            m.RATE_LIMITED.inc()
            raise HTTPException(429, "slow down, traveller")
        res = eng.talk(req.player_id, character(req.character_id), req.message, req.game_state)
        bg.add_task(eng.compact, req.player_id, req.character_id)  # summarizer runs after reply
        if not req.stream:
            return res

        def chunks() -> Iterator[str]:
            # the reply is filtered as a whole before any of it is sent; see ADR 0004
            words = res.reply.split(" ")
            for i, w in enumerate(words):
                yield json.dumps({"delta": w + (" " if i < len(words) - 1 else "")}) + "\n"
            yield json.dumps({"done": True, **res.model_dump(exclude={"reply"})}) + "\n"

        return StreamingResponse(chunks(), media_type="application/x-ndjson", background=bg)

    @app.get("/v1/characters", response_model=list[CharacterCard], dependencies=[Depends(auth)])
    def characters() -> list[CharacterCard]:
        return [card(c) for c in eng.world.characters.values()]

    @app.get(
        "/v1/characters/{character_id}", response_model=CharacterCard, dependencies=[Depends(auth)]
    )
    def get_character(character_id: ID) -> CharacterCard:
        return card(character(character_id))

    @app.get(
        "/v1/players/{player_id}/memories", response_model=MemoriesOut, dependencies=[Depends(auth)]
    )
    def memories(player_id: ID, character_id: ID | None = None) -> MemoriesOut:
        if character_id:
            character(character_id)
        rows = eng.store.rows(player_id, character_id, include_stale=True)
        return MemoriesOut(
            player_id=player_id,
            memories=[
                MemoryOut(id=r.id, character_id=r.char_id, kind=r.kind, text=r.text, stale=r.stale)
                for r in rows
            ],
        )

    @app.delete(
        "/v1/players/{player_id}/memories", response_model=DeletedOut, dependencies=[Depends(auth)]
    )
    def erase(player_id: ID, character_id: ID | None = None) -> DeletedOut:
        return DeletedOut(player_id=player_id, deleted=eng.erase(player_id, character_id))

    return app


def card(c: Character) -> CharacterCard:
    return CharacterCard(
        id=c.id,
        name=c.name,
        role=c.role,
        personality=c.personality,
        speaking_style=c.speaking_style,
        knows=c.knows,
        facts=c.facts,
    )
