from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="npcmind")
    sub = p.add_subparsers(dest="cmd", required=True)
    sv = sub.add_parser("serve", help="run the HTTP API")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)
    ch = sub.add_parser("chat", help="talk to a character in the terminal (in process)")
    ch.add_argument("character", nargs="?", default="brenna")
    ch.add_argument("--player", default="cli")
    ch.add_argument("--reputation", type=int, default=0)
    ch.add_argument("--time", default="day")
    ch.add_argument("--quest-stage", default="none")
    ev = sub.add_parser("eval", help="run the scripted conversation suite")
    ev.add_argument("--gate", action="store_true", help="exit 1 if any case fails")
    ev.add_argument("--out", default="benchmarks/eval_latest.json")
    a = p.parse_args(argv)

    if a.cmd == "serve":
        import uvicorn

        from .api import create_app

        logging.basicConfig(level=logging.INFO, format="%(message)s")
        uvicorn.run(create_app(), host=a.host, port=a.port)
        return 0

    if a.cmd == "eval":
        from .evals import run

        report = run()
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(report, indent=1) + "\n")
        print(json.dumps(report["summary"], indent=1))
        for f in report["failures"]:
            print("FAIL", f, file=sys.stderr)
        return 1 if a.gate and report["failures"] else 0

    from .config import Settings
    from .engine import Engine
    from .schemas import GameState

    eng = Engine(Settings.from_env())
    char = eng.world.characters[a.character]
    gs = GameState(time_of_day=a.time, reputation=a.reputation, quest_stage=a.quest_stage)
    print(f"Talking to {char.name}. Empty line quits.")
    for line in sys.stdin:
        if not line.strip():
            break
        r = eng.talk(a.player, char, line.strip()[:500], gs)
        eng.compact(a.player, char.id)
        acts = f"  {[x.model_dump() for x in r.actions]}" if r.actions else ""
        print(f"{char.name}: {r.reply}  [{r.outcome}]{acts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
