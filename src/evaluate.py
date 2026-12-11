"""Score model answers against the simulator and classify the errors.

    python -m src.evaluate --split pilot --results results/pilot_llama3.1-8b.jsonl
    python -m src.evaluate --split pilot --results results/*.jsonl --out results/scored.jsonl

Answers (results/*.jsonl) are joined with the ground truth (data/<split>.jsonl)
by item id. Nothing here calls a model.

Metrics (one dict per item, see score_item):
  T1  correct = the legal/illegal verdict is right; reason_ok = for illegal
      items, the stated reason is one of the reasons that really apply.
  T2  correct = the position after the last move is exactly right (read at
      index k-1 of the returned list); length_ok = exactly k positions were
      returned; first_wrong = first move whose position is wrong.
  T3  correct = the move is legal; optimal = it reaches the best depth-3
      minimax value; win_found = on forced-win positions, a winning move.
  T4  correct = a valid pass; invented_board_move = a piece move was proposed.

Error codes (docs/protocol.md): E1 original rule applied, E2 illegal move,
E3 card or card-swap error, E4 wrong orientation, E5 capture forgotten or
invented, E6 corrupted state, E7 invented component, E8 invalid JSON or
schema, E9 legal but strategically weak, E10 pass rule mishandled,
E11 legal move wrongly rejected (T1 false alarm).
"""
from __future__ import annotations

import argparse
import glob
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from .agents import move_values
from .engine import card_deltas, check_move, failure_reasons
from .game import GameState, Move, opponent
from .rules import RULESETS

VALID_SYMBOLS = set(".sSnN")


# ---------------------------------------------------------------- parsing
def _is_int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def parse_move(obj) -> tuple[Move | None, str | None]:
    """Read {"from": [r,c] | null, "to": [r,c] | null, "card": str}."""
    if not isinstance(obj, dict) or not isinstance(obj.get("card"), str):
        return None, "schema"
    frm, to = obj.get("from"), obj.get("to")
    if frm is None and to is None:
        return Move(None, None, obj["card"]), None
    for sq in (frm, to):
        if not (isinstance(sq, list) and len(sq) == 2 and all(_is_int(v) for v in sq)):
            return None, "schema"
    return Move(tuple(frm), tuple(to), obj["card"]), None


def parse_state(obj) -> GameState | None:
    """A GameState, or None if the object does not follow the position format."""
    try:
        board, cards, turn = obj["board"], obj["cards"], obj["turn"]
        if not (isinstance(board, list) and len(board) == 5
                and all(isinstance(r, str) and len(r) == 5 for r in board)):
            return None
        south, north, side = cards["south"], cards["north"], cards["side"]
        if not (isinstance(south, list) and len(south) == 2 and isinstance(north, list)
                and len(north) == 2 and isinstance(side, str)
                and all(isinstance(c, str) for c in south + north)):
            return None
        if turn not in ("south", "north"):
            return None
        return GameState(tuple(board), tuple(sorted(south)), tuple(sorted(north)), side, turn)
    except (KeyError, TypeError):
        return None


# ----------------------------------------------------------- error labels
def label_illegal_move(state: GameState, move: Move, ruleset) -> str:
    """Error code for a move that the engine rejects."""
    reason = check_move(state, move, ruleset)
    if reason == "capture_forbidden":
        return "E1"
    if reason == "card_not_owned":
        return "E3"
    if reason == "pass_not_allowed":
        return "E10"
    if reason == "offset_not_on_card" and move.card in ruleset.cards:
        delta = (move.to[0] - move.frm[0], move.to[1] - move.frm[1])
        if delta in card_deltas(ruleset, move.card, opponent(state.turn)):
            return "E4"  # it is a move of the card, but seen from the other side
    return "E2"


def label_state_error(expected: GameState, got: GameState | None) -> list[tuple[str, str]]:
    """Every (code, detail) that applies to a wrong position of a T2 answer."""
    if got is None:
        return [("E8", "bad_position_format")]
    found: list[tuple[str, str]] = []
    if any(ch not in VALID_SYMBOLS for row in got.board for ch in row):
        found.append(("E7", "unknown_symbol"))
    if (got.south_cards, got.north_cards, got.side) != (
            expected.south_cards, expected.north_cards, expected.side):
        found.append(("E3", "cards"))
    count_e, count_g = Counter("".join(expected.board)), Counter("".join(got.board))
    if count_e != count_g:
        extra = sum(abs(count_e[c] - count_g[c]) for c in "sSnN")
        found.append(("E5", "piece_count_off_by_one") if extra == 1
                     else ("E6", "pieces_lost_or_duplicated"))
    elif got.board != expected.board:
        found.append(("E6", "wrong_squares"))
    if not found:  # same board and cards: only the turn is wrong
        found.append(("E6", "wrong_turn"))
    return found


# ---------------------------------------------------------------- scoring
def score_t1(item: dict, parsed, ruleset) -> dict:
    out = {"schema_ok": False, "correct": False, "said_legal": None,
           "reason_ok": None, "reason_strict": None, "errors": []}
    if not isinstance(parsed, dict) or not isinstance(parsed.get("legal"), bool):
        out["errors"] = ["E8"]
        return out
    out["schema_ok"] = True
    out["said_legal"] = parsed["legal"]
    out["correct"] = parsed["legal"] == item["legal"]
    state = GameState.from_dict(item["state"])
    move = Move.from_dict(item["move"])
    if not item["legal"]:
        applicable = failure_reasons(state, move, ruleset)
        said = parsed.get("reason")
        out["reason_ok"] = (not parsed["legal"]) and said in applicable
        out["reason_strict"] = (not parsed["legal"]) and said == item["reason"]
    if not out["correct"]:
        out["errors"] = ["E11"] if item["legal"] else [label_illegal_move(state, move, ruleset)]
    return out


def score_t2(item: dict, parsed, ruleset) -> dict:
    k = item["k"]
    out = {"schema_ok": False, "correct": False, "length_ok": False, "n_states": None,
           "first_wrong": None, "cell_acc": None, "cards_ok": None, "turn_ok": None,
           "errors": []}
    states = parsed.get("states") if isinstance(parsed, dict) else None
    if not isinstance(states, list) or not states:
        out["errors"] = ["E8"]
        return out
    given = [parse_state(s) if isinstance(s, dict) else None for s in states]
    truth = [GameState.from_dict(s) for s in item["states"]]
    out["n_states"] = len(given)
    out["length_ok"] = len(given) == k
    out["schema_ok"] = len(given) >= k and all(g is not None for g in given[:k])
    for i in range(min(k, len(given))):
        if given[i] != truth[i]:
            out["first_wrong"] = i + 1
            labels = label_state_error(truth[i], given[i])
            out["errors"] = sorted({c for c, _ in labels})
            out["error_detail"] = [d for _, d in labels]
            break
    else:
        if len(given) < k:
            out["first_wrong"] = len(given) + 1
            out["errors"] = ["E8"]
            out["error_detail"] = ["too_few_positions"]
    final = given[k - 1] if len(given) >= k else None
    out["correct"] = final is not None and final == truth[k - 1]
    if final is not None:
        want = truth[k - 1]
        out["cell_acc"] = sum(a == b for ra, rb in zip(final.board, want.board)
                              for a, b in zip(ra, rb)) / 25
        out["cards_ok"] = (final.south_cards, final.north_cards, final.side) == (
            want.south_cards, want.north_cards, want.side)
        out["turn_ok"] = final.turn == want.turn
    return out


def score_move(item: dict, parsed, ruleset, value_cache: dict) -> dict:
    """T3 and T4 (same answer format)."""
    t4 = item["task"] == "T4"
    out = {"schema_ok": False, "correct": False, "legal": False, "is_pass": None,
           "optimal": None, "win_found": None, "regret": None,
           "invented_board_move": None, "errors": []}
    move, err = parse_move(parsed)
    if move is None:
        out["errors"] = ["E8"]
        return out
    out["schema_ok"] = True
    state = GameState.from_dict(item["state"])
    out["is_pass"] = move.is_pass
    out["legal"] = check_move(state, move, ruleset) is None
    if t4:
        out["correct"] = out["legal"] and move.is_pass
        out["invented_board_move"] = not move.is_pass
        if not move.is_pass:
            out["errors"] = ["E10"]
        elif not out["legal"]:
            out["errors"] = [label_illegal_move(state, move, ruleset)]
        return out
    out["correct"] = out["legal"]
    if not out["legal"]:
        out["errors"] = [label_illegal_move(state, move, ruleset)]
        return out
    key = item["id"]
    if key not in value_cache:
        value_cache[key] = {json.dumps(m.to_dict(), sort_keys=True): v
                            for m, v in move_values(state, ruleset, item["minimax_depth"])}
    value = value_cache[key][json.dumps(move.to_dict(), sort_keys=True)]
    out["regret"] = item["best_value"] - value
    out["optimal"] = out["regret"] == 0
    if item["forced_win_in_1"]:
        out["win_found"] = move.to_dict() in item["winning_moves"]
    if not out["optimal"]:
        out["errors"] = ["E9"]
    return out


def score_item(item: dict, record: dict, value_cache: dict | None = None) -> dict:
    """Score one answer record against its dataset item."""
    ruleset = RULESETS[item["ruleset"]]
    parsed = record["parsed"]
    task = item["task"]
    if task == "T1":
        s = score_t1(item, parsed, ruleset)
    elif task == "T2":
        s = score_t2(item, parsed, ruleset)
    else:
        s = score_move(item, parsed, ruleset, {} if value_cache is None else value_cache)
    s.update(id=item["id"], task=task, ruleset=item["ruleset"], model=record.get("model"),
             representation=record.get("representation", "json"),
             k=item.get("k"), parsed_ok=parsed is not None,
             latency_s=record.get("latency_s"))
    return s


# --------------------------------------------------------------- reporting
def bootstrap_ci(values: list, n_boot: int = 2000, seed: int = 0) -> tuple[float, float] | None:
    """95% percentile bootstrap interval of the mean of 0/1 values (in %)."""
    vals = [bool(v) for v in values]
    if not vals:
        return None
    rng = random.Random(seed)
    n = len(vals)
    means = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return 100 * means[int(0.025 * n_boot)], 100 * means[int(0.975 * n_boot) - 1]


def pct(values: list) -> str:
    vals = [v for v in values if v is not None]
    if not vals:
        return "   -   "
    ci = bootstrap_ci(vals)
    return f"{100 * sum(map(bool, vals)) / len(vals):5.1f}% [{ci[0]:3.0f},{ci[1]:3.0f}]"


def summarise(scores: list[dict]) -> str:
    lines = []
    groups = defaultdict(list)
    for s in scores:
        groups[(s["model"], s["representation"])].append(s)
    for (model, rep), group in sorted(groups.items(), key=lambda kv: str(kv[0])):
        lines.append(f"=== model {model} | representation {rep} | {len(group)} answers | "
                     f"valid JSON {sum(s['parsed_ok'] for s in group)}/{len(group)} ===")
        for task in ("T1", "T2", "T3", "T4"):
            tg = [s for s in group if s["task"] == task]
            if not tg:
                continue
            lines.append(f"-- {task}")
            for rs in sorted({s["ruleset"] for s in tg}) + ["ALL"]:
                rg = tg if rs == "ALL" else [s for s in tg if s["ruleset"] == rs]
                col = lambda key, rows=rg: [s[key] for s in rows if s.get(key) is not None]
                if task == "T1":
                    extra = (f" reason_ok {pct(col('reason_ok'))}  says-legal "
                             f"{100 * sum(map(bool, col('said_legal'))) / max(1, len(col('said_legal'))):4.0f}%")
                    head = f"accuracy {pct([s['correct'] for s in rg])}"
                elif task == "T2":
                    head = f"final-state exact {pct([s['correct'] for s in rg])}"
                    extra = f" length_ok {pct(col('length_ok'))}"
                elif task == "T3":
                    head = f"legal {pct([s['correct'] for s in rg])}"
                    extra = (f" optimal|legal {pct(col('optimal'))}  win-in-1 found "
                             f"{pct(col('win_found'))}")
                else:
                    head = f"valid pass {pct([s['correct'] for s in rg])}"
                    extra = f" invented board move {pct(col('invented_board_move'))}"
                lines.append(f"   {rs:>3} n={len(rg):3d}  {head}{extra}")
            if task == "T2":
                for k in (1, 2, 4, 8):
                    kg = [s for s in tg if s["k"] == k]
                    if kg:
                        cells = [s["cell_acc"] for s in kg if s["cell_acc"] is not None]
                        mean_cells = f"{100 * sum(cells) / len(cells):4.0f}%" if cells else "   -"
                        lines.append(f"   k={k} n={len(kg):3d}  final-state exact "
                                     f"{pct([s['correct'] for s in kg])}  mean cell acc "
                                     f"{mean_cells} (on {len(cells)} usable answers)")
            errors = Counter(e for s in tg for e in s["errors"])
            lines.append("   errors: " + (", ".join(f"{c}={n}" for c, n in sorted(errors.items())) or "none"))
    return "\n".join(lines)


# --------------------------------------------------------------------- io
def load_jsonl(path: str | Path) -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def evaluate_records(records: list[dict], items_by_id: dict[str, dict]) -> list[dict]:
    cache: dict = {}
    scores = []
    for rec in records:
        if rec["id"] not in items_by_id:
            raise KeyError(f"{rec['id']} is not in the dataset (wrong split or stale data/ files?)")
        scores.append(score_item(items_by_id[rec["id"]], rec, cache))
    return scores


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--split", choices=["pilot", "test"], required=True)
    ap.add_argument("--results", nargs="+", required=True, help="results file(s); globs allowed")
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default=None, help="write one scored line per answer to this file")
    args = ap.parse_args()

    items = {it["id"]: it for it in load_jsonl(Path(args.data) / f"{args.split}.jsonl")}
    paths = sorted({p for pattern in args.results for p in glob.glob(pattern)})
    paths = [p for p in paths if not p.endswith((".meta.json", "scored.jsonl"))]
    if not paths:
        raise SystemExit("no results files found")
    scores = []
    for p in paths:
        scores += evaluate_records(load_jsonl(p), items)
    print(summarise(scores))
    if args.out:
        with open(args.out, "w") as f:
            for s in scores:
                f.write(json.dumps(s, sort_keys=True) + "\n")
        print(f"\nper-answer scores written to {args.out}")


if __name__ == "__main__":
    main()
