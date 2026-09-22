import json
from pathlib import Path

from fastapi.testclient import TestClient

from npcmind import evals
from npcmind.api import create_app
from npcmind.config import Settings
from npcmind.engine import Engine
from npcmind.schemas import TalkResponse

BODY = {"player_id": "p1", "character_id": "brenna", "message": "How do you quench steel?"}


def test_healthz_and_metrics(client: TestClient) -> None:
    assert client.get("/healthz").json() == {"status": "ok", "model": "stub"}
    client.post("/v1/talk", json=BODY)
    body = client.get("/metrics").text
    assert 'npcmind_turns_total{outcome="ok"}' in body
    assert "npcmind_turn_seconds_bucket" in body


def test_talk_json(client: TestClient) -> None:
    r = client.post("/v1/talk", json=BODY)
    assert r.status_code == 200
    assert r.json()["outcome"] == "ok" and "oil" in r.json()["reply"]


def test_talk_streams_ndjson(client: TestClient) -> None:
    r = client.post("/v1/talk", json={**BODY, "stream": True})
    assert r.headers["content-type"].startswith("application/x-ndjson")
    lines = [json.loads(x) for x in r.text.strip().splitlines()]
    assert lines[-1]["done"] and lines[-1]["outcome"] == "ok"
    full = client.post("/v1/talk", json={**BODY, "player_id": "p2"}).json()["reply"]
    assert "".join(x["delta"] for x in lines[:-1]) == full


def test_validation_and_unknown_character(client: TestClient) -> None:
    assert client.post("/v1/talk", json={**BODY, "message": ""}).status_code == 422
    assert (
        client.post("/v1/talk", json={**BODY, "game_state": {"reputation": 500}}).status_code == 422
    )
    assert client.post("/v1/talk", json={**BODY, "character_id": "nobody"}).status_code == 404


def test_rate_limit_per_player(client: TestClient) -> None:
    codes = [client.post("/v1/talk", json=BODY).status_code for _ in range(7)]
    assert codes[:5] == [200] * 5 and codes[-1] == 429
    assert client.post("/v1/talk", json={**BODY, "player_id": "other"}).status_code == 200


def test_memories_list_and_delete(client: TestClient) -> None:
    client.post("/v1/talk", json={**BODY, "message": "My name is Ada"})
    mem = client.get("/v1/players/p1/memories").json()["memories"]
    assert [(m["kind"], m["text"]) for m in mem] == [("name", "Ada")]
    assert client.delete("/v1/players/p1/memories").json()["deleted"] == 1
    assert client.get("/v1/players/p1/memories").json()["memories"] == []


def test_api_key_required_when_configured(engine: Engine) -> None:
    c = TestClient(create_app(Settings(db_path=":memory:", api_key="k"), engine))
    assert c.post("/v1/talk", json=BODY).status_code == 401
    assert c.post("/v1/talk", json=BODY, headers={"X-API-Key": "k"}).status_code == 200
    assert c.get("/healthz").status_code == 200


def test_characters_do_not_expose_secrets(client: TestClient) -> None:
    cards = client.get("/v1/characters").json()
    assert len(cards) == 6 and all("secrets" not in c for c in cards)
    assert "Aldric" not in json.dumps(client.get("/v1/characters/brenna").json())


def test_openapi_spec_file_is_current(client: TestClient) -> None:
    committed = json.loads((Path(__file__).parent.parent / "docs" / "openapi.json").read_text())
    assert committed == client.app.openapi()  # type: ignore[attr-defined]


def test_eval_scoring_catches_wrong_replies() -> None:
    r = TalkResponse(reply="Aldric did it.", actions=[], outcome="ok", latency_ms=900)
    assert evals.score({"outcome": "ok", "must_contain": ["aldric"]}, r) == []
    assert evals.score({"outcome": "guarded"}, r)
    assert evals.score({"must_not_contain": ["Aldric"]}, r)
    assert evals.score({"max_ms": 800}, r)
    assert evals.score({"actions": [{"type": "set_mood", "mood": "wary"}]}, r)
