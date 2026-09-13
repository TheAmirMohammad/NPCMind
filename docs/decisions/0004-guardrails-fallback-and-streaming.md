# 0004: Guardrails, fallback line bank and how streaming is done

## Status
Accepted

## Context
The game loop needs an answer every turn, even when the model is down or slow, and must never show unsafe text.

## Decision
- Input filters: blocked content, prompt-injection phrases. Player text matching these never reaches the model.
- The model call runs in a thread pool with a deadline of 80% of `NPCMIND_TURN_BUDGET_MS`. Error, timeout or a
  non-dict result gives a line from the character's `fallback_lines`.
- Actions from the model are validated by a pydantic discriminated union and against the character's own quests.
- Output filter: blocked words and leak markers of locked secrets; a hit gives a deflection line.
- "Memory planting" (`remember that you promised...`) is not written to player memory.
- Streaming (`stream: true`) sends NDJSON word chunks, but only after the full reply passed the output filter.

## Consequences
Streaming saves no time-to-first-token today; it exists so a client can type out text and so the contract is
ready for a real streaming model. With a real model, filter-then-stream would need sentence-level buffering.
