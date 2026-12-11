"""A readable sheet for the manual check of the error labels.

    python -m src.manual_check --split test --scored results/scored_test.jsonl \
        --results results/test_*.jsonl --out results/analysis/manual_check.md

It draws 30 wrong answers at random (fixed seed, spread over the four tasks) and
writes a Markdown file. For every answer it shows the position, what was asked,
what the simulator says is true, what the model answered, and the error code(s)
the program assigned, with the meaning of each code. Open the file, read each
case, and write yes or no (plus a note if no) after "Label correct:".
"""

from __future__ import annotations

import argparse
import glob
import json
import random
from collections import defaultdict

from .engine import check_move, failure_reasons
from .evaluate import parse_move, parse_state
from .game import GameState, Move
from .prompts import grid_text
from .rules import RULESETS

CODES = {
    "E1": "applied the ORIGINAL rule where the counterfactual rule forbids it (RB capture)",
    "E2": "illegal move (not covered by E1, E3, E4): off board, no piece / not your piece, "
          "offset not on the named card, or landing on own piece",
    "E3": "card error: card not in hand, or wrong card exchange in the new position",
    "E4": "wrong orientation: the offset exists on the card but only from the other side "
          "(forward/backward flipped)",
    "E5": "capture forgotten or invented: exactly one piece too many or too few on the board",
    "E6": "corrupted state: pieces lost/duplicated or standing on wrong squares (or wrong turn)",
    "E7": "invented component: a symbol that does not exist on the board",
    "E8": "invalid answer: not parseable, wrong JSON structure, or too few positions",
    "E9": "legal but not the best move",
    "E10": "pass rule mishandled: a board move where a pass was required, or a pass when "
           "moves exist",
    "E11": "false alarm: a legal move judged illegal",
}
QUOTA = {"T1": 8, "T2": 8, "T3": 8, "T4": 6}


def load(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def state_block(state: GameState) -> str:
    return "```\n" + grid_text(state).strip() + "\n```"


def board_block(state: GameState | None) -> str:
    if state is None:
        return "(not readable)"
    rows = "\n".join(f"{r}   " + " ".join(state.board[r]) for r in range(5))
    return ("```\n    0 1 2 3 4\n" + rows + f"\nsouth hand {state.south_cards}, north hand "
            f"{state.north_cards}, side {state.side}, turn {state.turn}\n```")


def describe(m: dict) -> str:
    if m["from"] is None:
        return f"pass with {m['card']}"
    return f"{m['card']}: [{m['from'][0]},{m['from'][1]}] -> [{m['to'][0]},{m['to'][1]}]"


def case_text(n: int, sc: dict, item: dict, raw: dict) -> str:
    rs = RULESETS[item["ruleset"]]
    state = GameState.from_dict(item["state"])
    parsed = raw.get("parsed")
    out = [f"## {n}. {sc['id']} -- {sc['model']} ({sc['representation']}) -- {sc['task']}, {item['ruleset']}",
           "", "**Position given to the model**", state_block(state), ""]
    t = item["task"]
    if t == "T1":
        out += [f"**Asked:** is this move legal? `{describe(item['move'])}`", "",
                f"**Truth (simulator):** {'legal' if item['legal'] else 'ILLEGAL'}"
                + ("" if item["legal"] else
                   f", reasons that apply: {sorted(failure_reasons(state, Move.from_dict(item['move']), rs))}"),
                "", f"**Model answered:** `{json.dumps(parsed)}`"]
    elif t == "T2":
        out += [f"**Asked:** apply these {item['k']} move(s) and give the position after each: "
                + "; ".join(f"`{describe(m)}`" for m in item["moves"]), ""]
        idx = (sc.get("first_wrong") or 1) - 1
        truth = GameState.from_dict(item["states"][min(idx, len(item["states"]) - 1)])
        states = parsed.get("states") if isinstance(parsed, dict) else None
        given = None
        if isinstance(states, list) and idx < len(states) and isinstance(states[idx], dict):
            given = parse_state(states[idx])
        out += [f"**Truth after move {idx + 1} (the first wrong position):**", board_block(truth), "",
                f"**Model's position after move {idx + 1}:**", board_block(given)]
        if given is None:
            out += ["", "Raw answer start: `" + (raw.get("response") or "")[:400].replace("\n", " ") + "`"]
        if sc.get("error_detail"):
            out += ["", f"Program detail: {sc['error_detail']}"]
    else:  # T3 / T4
        move, _ = parse_move(parsed)
        out += [("**Asked:** choose a legal move." if t == "T3" else
                 "**Asked:** choose a legal move (here no board move exists, so a pass is required)."), ""]
        if t == "T4":
            out += ["**Truth (simulator):** no board move is legal; the only legal answers are passes "
                    "(choose one of your two cards, from/to = null).", ""]
        out += [f"**Model answered:** `{json.dumps(parsed)}`"]
        if move is not None and t == "T3":
            reason = check_move(state, move, rs)
            out += ["", f"**Simulator verdict:** {'legal' if reason is None else 'ILLEGAL: ' + reason}; "
                    f"all applicable reasons: {sorted(failure_reasons(state, move, rs))}"]
    out += ["", "**Codes assigned by the program:**"]
    out += [f"- {c}: {CODES[c]}" for c in sc["errors"]]
    out += ["", "**Label correct (yes/no):** ", "", "**Notes:** ", "", "---", ""]
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", required=True, choices=["pilot", "test"])
    ap.add_argument("--scored", required=True)
    ap.add_argument("--results", nargs="+", required=True)
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="results/analysis/manual_check.md")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    items = {it["id"]: it for it in load(f"{args.data}/{args.split}.jsonl")}
    raw = {}
    for pat in args.results:
        for path in glob.glob(pat):
            if path.endswith(".meta.json") or "scored" in path:
                continue
            for rec in load(path):
                raw[(rec["id"], rec["model"], rec.get("representation", "json"))] = rec
    scored = [r for r in load(args.scored) if not r["correct"] and r["errors"]
              and (r["id"], r["model"], r["representation"]) in raw]

    rng = random.Random(args.seed)
    by_task = defaultdict(list)
    for r in scored:
        by_task[r["task"]].append(r)
    chosen = []
    for t, quota in QUOTA.items():
        chosen += rng.sample(by_task[t], min(quota, len(by_task[t])))

    head = ["# Manual check of the error labels", "",
            "For each case: read the position, the truth and the model's answer, then decide whether "
            "the code(s) the program assigned describe what went wrong. Write `yes` or `no` after "
            "\"Label correct:\"; if `no`, say in Notes which code would be right.", "",
            "Code meanings:", ""] + [f"- **{c}**: {d}" for c, d in CODES.items()] + ["", "---", ""]
    body = [case_text(i, sc, items[sc["id"]], raw[(sc["id"], sc["model"], sc["representation"])])
            for i, sc in enumerate(chosen, 1)]
    with open(args.out, "w") as f:
        f.write("\n".join(head + body))
    print(f"{len(chosen)} cases written to {args.out}")


if __name__ == "__main__":
    main()
