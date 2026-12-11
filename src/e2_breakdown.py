"""Why are the illegal moves illegal? Breakdown of E2 (and the other illegal-move codes).

    python -m src.e2_breakdown --split test --results results/test_*.jsonl

For every T3 answer whose move the engine rejects, this prints the engine's first
failure reason (check_move), per model and representation. The reasons are:
out_of_bounds, no_piece_at_source, not_your_piece, card_not_owned,
offset_not_on_card, own_piece, capture_forbidden, pass_not_allowed.
"""

from __future__ import annotations

import argparse
import glob
import json
from collections import Counter, defaultdict

from .engine import check_move
from .evaluate import parse_move
from .game import GameState
from .rules import RULESETS


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", required=True, choices=["pilot", "test"])
    ap.add_argument("--results", nargs="+", required=True)
    ap.add_argument("--data", default="data")
    ap.add_argument("--task", default="T3", choices=["T1", "T3"])
    args = ap.parse_args()

    with open(f"{args.data}/{args.split}.jsonl") as f:
        items = {it["id"]: it for it in map(json.loads, f)}
    files = [p for pat in args.results for p in glob.glob(pat)]
    files = [p for p in files if not p.endswith(".meta.json") and "scored" not in p]

    table = defaultdict(Counter)
    totals = Counter()
    for path in sorted(files):
        with open(path) as f:
            for rec in map(json.loads, f):
                item = items.get(rec["id"])
                if item is None or item["task"] != args.task:
                    continue
                key = (rec["model"], rec.get("representation", "json"))
                totals[key] += 1
                move, err = parse_move(rec.get("parsed"))
                if move is None:
                    table[key]["unreadable_answer"] += 1
                    continue
                state = GameState.from_dict(item["state"])
                reason = check_move(state, move, RULESETS[item["ruleset"]])
                if reason is not None:
                    table[key][reason] += 1

    for key in sorted(table):
        print(f"\n{key[0]} ({key[1]}): {totals[key]} answers, {sum(table[key].values())} illegal or unreadable")
        for reason, count in table[key].most_common():
            print(f"   {reason:20s} {count:4d}  ({100 * count / totals[key]:.0f}% of all answers)")


if __name__ == "__main__":
    main()
