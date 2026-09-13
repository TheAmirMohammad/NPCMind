# 0002: Lexical vectors instead of semantic embeddings

## Status
Accepted

## Context
Retrieval needs a similarity score for lore, character facts, secrets and memories. A real embedding model would
need a download or an API key.

## Decision
`npcmind/text.py` builds bag-of-words vectors with a crude 5-character stem and cosine similarity. Thresholds
(`KNOWN_MIN = 0.15`, `UNKNOWN_MIN = 0.2`, `SECRET_MIN = 0.35`) live at the top of `npcmind/engine.py`.

## Consequences
Deterministic and dependency-free. Paraphrases with no shared words are missed, which is why locked secrets also
carry explicit `leak_markers` and the output filter checks them again. The thresholds were tuned on the same
scripted suite used as the CI gate (see 0005).
