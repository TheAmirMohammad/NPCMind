# 0001: SQLite and in-process state instead of Postgres/pgvector and Redis

## Status
Accepted

## Context
The proposal sketches PostgreSQL + pgvector for memories and Redis for rate limits, conversation state and a
greeting cache. The goal of this repo is a service a reviewer can run with one command and no accounts.

## Decision
- Player memory lives in SQLite (`npcmind/store.py`), one connection behind a lock, with owner columns
  (`player_id`, `char_id`) on every row.
- World lore and character cards are read-only JSON loaded at start-up (`npcmind/data/world.json`).
- Rate limiting is an in-process token bucket per player; the greeting cache is an in-process TTL cache.

## Consequences
One replica only. Running more than one needs Redis for buckets/cache and Postgres for memory. The store is a
small class with five methods, so swapping it is contained. Lexical vectors are computed in Python, which is fine
for a few hundred rows per player and not for millions.
