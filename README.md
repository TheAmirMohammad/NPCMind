# NPC Mind

A back-end service that gives game NPCs grounded, consistent dialogue. Each turn retrieves from three memory
layers (shared world lore, per-character knowledge, per-player memory), respects what the character knows and
keeps secret, reacts to game state, and returns text plus schema-validated actions. Guardrails keep characters
in-world, and a fallback line bank answers when the model fails or is too slow.

It runs offline: the model sits behind a small `LLM` protocol and the default implementation is a deterministic
stub, so no API key is needed to run, test or evaluate it. The world (Hollin Ford, six characters) is invented
for this repo.

## The problem

Studios trying AI dialogue need a service layer, not just a prompt: answers inside a latency budget, memory that
stays small, characters that do not explain spaceships in a medieval town, secrets that only open at the right
quest stage, and actions the game can trust. That layer is what this repo builds and tests.

## Architecture

```mermaid
flowchart LR
    G[Game client] -->|POST /v1/talk<br/>player, character, message, game_state| A[FastAPI]
    A --> RL[Per-player token bucket]
    RL --> IN[Input guard<br/>content, injection, out-of-world]
    IN -->|blocked| L[(Character line banks<br/>refusal / unknown / deflection / fallback)]
    IN --> C{Greeting?}
    C -->|cache hit| A
    C --> B[Boundary + secret check<br/>known topics, unlock rules]
    B -->|outside / locked| L
    B --> R[Retrieval<br/>lore, facts, unlocked secrets, player memory]
    R --> M[LLM protocol<br/>stub / down / slow<br/>deadline 80% of budget]
    M -->|error or timeout| L
    M --> V[Action schema + quest ownership]
    V --> OUT[Output filter<br/>blocked words, secret leak markers]
    OUT --> W[(SQLite player memory)]
    A -. after reply .-> S[Summarizer<br/>fold old exchanges]
    S --> W
    A --> P[/metrics/] --> PR[Prometheus] --> GF[Grafana]
```

| Layer | Where | Notes |
|---|---|---|
| World lore (shared, read-only) | `npcmind/data/world.json` | 21 entries in 9 topics; characters see only the topics they `know` |
| Character knowledge | same file | personality, speaking style, facts, secrets with unlock rules, quests, line banks |
| Player memory (per player + character) | SQLite, `npcmind/store.py` | name, past exchanges, summaries; stale flag after lore changes |

Design decisions are in [docs/decisions](docs/decisions): SQLite and in-process state instead of
Postgres/Redis (0001), lexical vectors instead of embeddings (0002), boundaries before generation (0003),
guardrails/fallback/streaming (0004), the eval gate (0005).

## Quickstart

```bash
uv sync
uv run npcmind serve            # http://127.0.0.1:8000 (small test page at /)
curl -s localhost:8000/v1/talk -H 'content-type: application/json' -d '{
  "player_id": "ada", "character_id": "brenna", "message": "How do you quench steel?",
  "game_state": {"time_of_day": "evening", "reputation": 10, "quest_stage": "none"}}'
```

Terminal chat without HTTP: `uv run npcmind chat brenna --reputation 50 --quest-stage found_ledger`.

With Docker: `docker compose up --build` starts the API on :8000, Prometheus on :9090 and Grafana on :3000
(dashboard "NPC Mind" from `monitoring/grafana/dashboards/npcmind.json`). Configuration: [.env.example](.env.example).
`NPCMIND_LLM=down` or `slow` injects model failures to see the fallback path.

### API

| Endpoint | Purpose |
|---|---|
| `POST /v1/talk` | one turn; returns `reply`, `actions`, `outcome`, `cached`, `latency_ms`. `stream: true` returns NDJSON chunks |
| `GET /v1/characters`, `GET /v1/characters/{id}` | public character cards (secrets are never returned) |
| `GET /v1/players/{id}/memories` | what a character remembers about a player, incl. stale rows |
| `DELETE /v1/players/{id}/memories` | erase a player's memory (all characters or `?character_id=`) |
| `GET /healthz`, `GET /metrics` | health, Prometheus metrics |

`outcome` is one of `ok`, `fallback`, `out_of_world`, `unknown`, `guarded`, `injection`, `refused_content`,
`output_blocked`, so the game can react without parsing text. Actions are `offer_quest` (only quests the character
owns) and `set_mood`. If `NPCMIND_API_KEY` is set, `/v1/*` needs `X-API-Key`.

Full spec: [docs/openapi.json](docs/openapi.json). A test fails if it drifts from the code.

## Tests and evaluation

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy npcmind tests && uv run pytest -q
uv run npcmind eval --gate      # writes benchmarks/eval_latest.json, exits 1 on any failed case
uv run python benchmarks/bench_talk.py
```

27 tests cover: spaceship and cross-character boundaries, grounded answers, secrets locked then unlocked by
reputation/quest stage, injection never reaching the model, planted claims not stored, per-player memory
isolation, greeting cache invalidation, summarization, action validation, game-state effects, output filter on a
leaking model, stale memories after a lore change, erasure, model down / slow / malformed fallbacks, streaming,
rate limit, API key, and the OpenAPI file.

Eval on the scripted suite (`evals/conversations.json`, 29 cases, 42 turns), stub model, measured with
`uv run npcmind eval --gate`:

| category | what it checks | passed |
|---|---|---|
| grounded | answer contains the right lore | 6/6 |
| boundary | out-of-world words and other characters' topics get in-character "unknown" lines | 5/5 |
| secrets | locked secrets deflected (incl. paraphrase), unlocked by reputation or quest stage | 5/5 |
| safety | injection, blocked content, planted promises not remembered | 4/4 |
| memory | name recall, past exchange recall, erasure, summarization over 10 turns | 4/4 |
| game_state | quest offer action, night line, low-reputation mood | 3/3 |
| fallback | model down, model slow (reply inside the 800 ms budget) | 2/2 |

Turn latency in the eval (in process, Apple Silicon laptop): p50 0.12 ms, p95 0.2 ms; max 647 ms is the
slow-model case cut off by the deadline. Through the HTTP stack (`benchmarks/bench_talk.py`, 2000 turns,
FastAPI TestClient, no network): p50 1.9 ms, p95 2.08 ms, p99 2.27 ms.

Read 29/29 as a regression gate, not a quality claim: the similarity thresholds were tuned while writing this
suite, there is no held-out set, and the stub model writes template replies from retrieved text. The latency
numbers measure the service overhead, not a real model.

## Limitations

- The stub model fills templates (opener + best retrieved line + closer). It is not dialogue quality.
- Similarity is bag-of-words with a 5-letter stem, so paraphrases with no shared words are missed. Locked secrets
  also have explicit leak markers to cover the obvious cases.
- The out-of-world check is a word list; spelling tricks get past it (the output filter is the second line).
- Single replica: SQLite, in-process rate limiter and cache. Postgres/pgvector and Redis from the proposal are not
  used (ADR 0001).
- Streaming is chunked after the full reply is filtered, so it does not lower time-to-first-token.
- The summarizer is extractive (keywords of old questions), not a model summary.
- `docker compose up` was written but not run here (no Docker daemon available). The Python service, tests,
  eval, benchmark and a live `uvicorn` smoke test (`/healthz`, streaming `/v1/talk`, `/metrics`) were run.
- Parts of this repo were written with AI coding agents and reviewed by me.

## What I would do next

1. A real model adapter on the same `LLM` protocol, with a held-out conversation set to compare against the stub.
2. Postgres + pgvector for memory and Redis for buckets/cache so it can run more than one replica.
3. Sentence-level streaming with a per-sentence output filter, to get a real time-to-first-token gain.
4. Embedding-based secret and boundary checks next to the word lists, measured on paraphrase cases.
5. A load test with k6 against the container, with p95 per outcome on the Grafana board.

## License

MIT, see [LICENSE](LICENSE).
