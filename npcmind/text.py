"""Lexical sparse vectors. NOT semantic embeddings: see docs/decisions/0002."""

from __future__ import annotations

import math
import re
from collections import Counter

STOP = frozenset(
    "the a an and or of to in on at is are was were be been it its this that these those you your "
    "me my i we us our he she they them his her their what who whom which how why when where do "
    "does did can could would should will shall have has had for with from by about as but not no "
    "tell say said please any some there here than then so if into out up".split()
)

Vec = dict[str, float]


def tokens(s: str) -> list[str]:
    # crude stem: first 5 chars, so "swords"/"sword" and "bridges"/"bridge" collide
    return [w[:5] for w in re.findall(r"[a-z]+", s.lower()) if len(w) > 2 and w not in STOP]


def vec(s: str) -> Vec:
    c = Counter(tokens(s))
    n = math.sqrt(sum(v * v for v in c.values()))
    return {k: v / n for k, v in c.items()} if n else {}


def cos(a: Vec, b: Vec) -> float:
    if len(b) < len(a):
        a, b = b, a
    return sum(v * b.get(k, 0.0) for k, v in a.items())
