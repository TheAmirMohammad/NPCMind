"""Player-memory store (SQLite). Lore and character facts are read-only and live in world.json."""

from __future__ import annotations

import sqlite3
import threading
import time
from dataclasses import dataclass

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  player_id TEXT NOT NULL, char_id TEXT NOT NULL,
  kind TEXT NOT NULL,            -- exchange | summary | name
  text TEXT NOT NULL, created REAL NOT NULL,
  lore_rev INTEGER NOT NULL DEFAULT 0, stale INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS ix_mem_owner ON memories(player_id, char_id);
"""


@dataclass
class Memory:
    id: int
    player_id: str
    char_id: str
    kind: str
    text: str
    created: float
    lore_rev: int
    stale: bool


class Store:
    def __init__(self, path: str):
        # ponytail: one connection + one lock. Swap for a pool / Postgres when write rate matters.
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        with self.lock:
            self.db.executescript(SCHEMA)

    def ping(self) -> bool:
        with self.lock:
            return self.db.execute("SELECT 1").fetchone()[0] == 1

    def add(self, player: str, char: str, kind: str, text: str, rev: int) -> int:
        with self.lock:
            cur = self.db.execute(
                "INSERT INTO memories(player_id,char_id,kind,text,created,lore_rev)"
                " VALUES(?,?,?,?,?,?)",
                (player, char, kind, text, time.time(), rev),
            )
            self.db.commit()
            return int(cur.lastrowid or 0)

    def rows(
        self,
        player: str,
        char: str | None = None,
        include_stale: bool = False,
        kind: str | None = None,
        limit: int = 200,
    ) -> list[Memory]:
        q, a = "SELECT * FROM memories WHERE player_id=?", [player]
        if char:
            q, a = q + " AND char_id=?", a + [char]
        if kind:
            q, a = q + " AND kind=?", a + [kind]
        if not include_stale:
            q += " AND stale=0"
        q += " ORDER BY id DESC LIMIT ?"
        with self.lock:
            rs = self.db.execute(q, a + [limit]).fetchall()
        return [
            Memory(
                r["id"],
                r["player_id"],
                r["char_id"],
                r["kind"],
                r["text"],
                r["created"],
                r["lore_rev"],
                bool(r["stale"]),
            )
            for r in rs
        ]

    def delete_player(self, player: str, char: str | None = None) -> int:
        q, a = "DELETE FROM memories WHERE player_id=?", [player]
        if char:
            q, a = q + " AND char_id=?", a + [char]
        with self.lock:
            n = self.db.execute(q, a).rowcount
            self.db.commit()
        return n

    def delete_ids(self, ids: list[int]) -> None:
        with self.lock:
            self.db.executemany("DELETE FROM memories WHERE id=?", [(i,) for i in ids])
            self.db.commit()

    def mark_stale(self, ids: list[int]) -> None:
        with self.lock:
            self.db.executemany("UPDATE memories SET stale=1 WHERE id=?", [(i,) for i in ids])
            self.db.commit()

    def all_fresh_before(self, rev: int) -> list[Memory]:
        with self.lock:
            rs = self.db.execute(
                "SELECT * FROM memories WHERE stale=0 AND lore_rev<?", (rev,)
            ).fetchall()
        return [
            Memory(
                r["id"],
                r["player_id"],
                r["char_id"],
                r["kind"],
                r["text"],
                r["created"],
                r["lore_rev"],
                False,
            )
            for r in rs
        ]
