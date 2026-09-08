# 0005: Scripted conversation suite as a CI gate

## Status
Accepted

## Context
Dialogue quality is hard to measure; regressions in boundaries, secrets and fallback are not.

## Decision
`evals/conversations.json` holds 29 multi-turn cases in seven categories (grounded, boundary, secrets, safety,
memory, game_state, fallback). `npcmind eval --gate` runs each case on a fresh in-memory engine and fails CI on any
miss. The report goes to `benchmarks/eval_latest.json`.

## Consequences
The thresholds in 0002 were tuned while writing this suite, and there is no held-out set, so 29/29 is a
regression gate, not a quality claim. A stub model makes the replies template-like; the suite checks outcome,
required/forbidden phrases, actions and latency, not prose quality.
