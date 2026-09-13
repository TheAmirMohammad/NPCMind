# 0003: Knowledge boundaries are enforced before the model is called

## Status
Accepted

## Context
A medieval blacksmith must not explain spaceships, and should not answer herb questions as well as the herbalist.
Prompting a model "stay in character" is not something you can test.

## Decision
Three checks run before generation:
1. Out-of-world vocabulary list (`safety.json: out_of_world`) gives an in-character "unknown" line.
2. Each character lists the lore topics it `knows`; retrieval only sees those topics. If the question matches
   lore outside the character's topics better than anything inside them, the reply is an "unknown" line.
3. Secrets have unlock rules (`min_reputation`, `quest_stages`). Locked secrets are never in the context, and a
   question that touches one gets a deflection.

## Consequences
Boundaries are testable (`tests/test_engine.py`, `evals/conversations.json`). A word list is easy to bypass
with spelling tricks; the output filter is the second line.
