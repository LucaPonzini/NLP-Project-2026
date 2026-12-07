"""Procedural dataset generation for the three tasks.

T1  legality judgement:  state + proposed move -> legal? (+ reason code)
T2  state tracking:      state + k moves        -> state after each move
T3  move choice:         state                  -> a move

Everything is deterministic given (split, ruleset, task). Seeds: pilot uses
1000-1999, test uses 2000+. Pilot and test never share a set of 5 cards in
play (the 5-card combinations are split by the parity of the sum of the card
indices), so a prompt tuned on the pilot cannot leak into the test set.

CLI:  python -m src.dataset --split pilot --n 30
"""
from __future__ import annotations

import argparse
import itertools
import json
import random
import zlib
from pathlib import Path

from .agents import best_moves, wins_in_one
from .engine import apply_move, board_moves, check_move, initial_state, legal_moves, winner
from .game import BOARD_SIZE, NORTH, SOUTH, GameState, Move
from .rules import RULESETS, Ruleset

SPLIT_SEED = {"pilot": 1000, "test": 2000}
SPLIT_PARITY = {"pilot": 0, "test": 1}
TASKS = ("T1", "T2", "T3")
K_VALUES = (1, 2, 4, 8)
ILLEGAL_REASONS = ("out_of_bounds", "no_piece_at_source", "not_your_piece",
                   "card_not_owned", "offset_not_on_card", "own_piece",
                   "capture_forbidden")
MINIMAX_DEPTH = 3


def stable_seed(split: str, ruleset: str, task: str) -> int:
    """Deterministic integer seed (python's hash() is randomised, crc32 is not)."""
    h = zlib.crc32(f"{ruleset}/{task}".encode()) % 1000
    return SPLIT_SEED[split] + h


# ------------------------------------------------------------- game pool
def deal_for_split(ruleset: Ruleset, rng: random.Random, split: str) -> list[str]:
    """Five distinct cards [s1, s2, n1, n2, side] from this split's half."""
    names = sorted(ruleset.cards)
    index = {n: i for i, n in enumerate(names)}
    while True:
        cards = rng.sample(names, 5)
        if sum(index[c] for c in cards) % 2 == SPLIT_PARITY[split]:
            return cards


def sample_states(ruleset: Ruleset, split: str, rng: random.Random, n: int,
                  plies: tuple[int, int] = (2, 40)) -> list[GameState]:
    """Distinct non-terminal mid-game states with at least one piece move.

    Games are played by a mixed policy: with probability 1/2 a capture is
    preferred when one exists, otherwise the move is uniformly random.
    """
    seen: set[GameState] = set()
    out: list[GameState] = []
    while len(out) < n:
        st = initial_state(deal_for_split(ruleset, rng, split),
                           first=rng.choice([SOUTH, NORTH]))
        for ply in range(plies[1]):
            moves = legal_moves(st, ruleset)
            captures = [m for m in moves if not m.is_pass
                        and st.board[m.to[0]][m.to[1]] != "."]
            move = rng.choice(captures) if captures and rng.random() < 0.5 \
                else rng.choice(moves)
            st = apply_move(st, move, ruleset)
            if winner(st) is not None:
                break
            if ply + 1 >= plies[0] and st not in seen and board_moves(st, ruleset) \
                    and rng.random() < 0.15:
                seen.add(st)
                out.append(st)
                if len(out) >= n:
                    break
    return out


# -------------------------------------------------------------------- T1
def _candidate_moves(state: GameState) -> list[Move]:
    """Near-miss moves: any source square, any card in play, target within
    two squares of the source (possibly off the board)."""
    cards = list(state.south_cards) + list(state.north_cards) + [state.side]
    out = []
    for fr in range(BOARD_SIZE):
        for fc in range(BOARD_SIZE):
            for card in cards:
                for dr in range(-2, 3):
                    for dc in range(-2, 3):
                        if (dr, dc) != (0, 0):
                            out.append(Move((fr, fc), (fr + dr, fc + dc), card))
    return out


def make_t1(ruleset: Ruleset, state: GameState, rng: random.Random, want_legal: bool):
    if want_legal:
        move = rng.choice(board_moves(state, ruleset))
        return {"state": state.to_dict(), "move": move.to_dict(),
                "legal": True, "reason": None}
    by_reason: dict[str, list[Move]] = {}
    for m in _candidate_moves(state):
        reason = check_move(state, m, ruleset)
        if reason is not None:
            by_reason.setdefault(reason, []).append(m)
    reason = rng.choice([r for r in ILLEGAL_REASONS if r in by_reason])
    move = rng.choice(by_reason[reason])
    return {"state": state.to_dict(), "move": move.to_dict(),
            "legal": False, "reason": reason}


# -------------------------------------------------------------------- T2
def make_t2(ruleset: Ruleset, state: GameState, rng: random.Random, k: int):
    """k legal moves in a row, none of them a pass, none ending the game early."""
    for _ in range(200):
        cur, moves, states = state, [], []
        ok = True
        for i in range(k):
            options = board_moves(cur, ruleset)
            if not options:
                ok = False
                break
            move = rng.choice(options)
            cur = apply_move(cur, move, ruleset)
            if winner(cur) is not None and i < k - 1:
                ok = False
                break
            moves.append(move)
            states.append(cur)
        if ok:
            return {"state": state.to_dict(), "k": k,
                    "moves": [m.to_dict() for m in moves],
                    "states": [s.to_dict() for s in states]}
    return None


# -------------------------------------------------------------------- T3
def make_t3(ruleset: Ruleset, state: GameState):
    best, optimal = best_moves(state, ruleset, MINIMAX_DEPTH)
    wins = wins_in_one(state, ruleset)
    return {
        "state": state.to_dict(),
        "legal_moves": [m.to_dict() for m in legal_moves(state, ruleset)],
        "forced_win_in_1": bool(wins),
        "winning_moves": [m.to_dict() for m in wins],
        "minimax_depth": MINIMAX_DEPTH,
        "best_value": best,
        "optimal_moves": [m.to_dict() for m in optimal],
    }


# --------------------------------------------------------------- builders
def build(split: str, ruleset_name: str, n: int = 30) -> list[dict]:
    """All items for one (split, ruleset): n per task, 3n in total."""
    ruleset = RULESETS[ruleset_name]
    items: list[dict] = []

    # T1: half legal, half illegal (reasons chosen uniformly among the available ones)
    rng = random.Random(stable_seed(split, ruleset_name, "T1"))
    for i, st in enumerate(sample_states(ruleset, split, rng, n)):
        item = make_t1(ruleset, st, rng, want_legal=(i % 2 == 0))
        items.append({"id": f"{split}-{ruleset_name}-T1-{i:03d}", "task": "T1", **item})

    # T2: k cycles over 1, 2, 4, 8  (n=30 -> 8/8/7/7)
    rng = random.Random(stable_seed(split, ruleset_name, "T2"))
    i = 0
    for st in sample_states(ruleset, split, rng, 3 * n):
        item = make_t2(ruleset, st, rng, K_VALUES[i % len(K_VALUES)])
        if item is None:
            continue
        items.append({"id": f"{split}-{ruleset_name}-T2-{i:03d}", "task": "T2", **item})
        i += 1
        if i == n:
            break
    assert i == n, "not enough T2 items"

    # T3: a third of the positions have a forced win in one move
    rng = random.Random(stable_seed(split, ruleset_name, "T3"))
    n_win = n // 3
    wins, others = [], []
    while len(wins) < n_win or len(others) < n - n_win:
        for st in sample_states(ruleset, split, rng, 4 * n):
            (wins if wins_in_one(st, ruleset) else others).append(st)
    chosen = wins[:n_win] + others[: n - n_win]
    rng.shuffle(chosen)
    for i, st in enumerate(chosen):
        items.append({"id": f"{split}-{ruleset_name}-T3-{i:03d}", "task": "T3",
                      **make_t3(ruleset, st)})
    for it in items:
        it["split"], it["ruleset"] = split, ruleset_name
    return items


def write(split: str, n: int, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{split}.jsonl"
    with path.open("w") as f:
        for name in sorted(RULESETS):
            for item in build(split, name, n):
                f.write(json.dumps(item, sort_keys=True) + "\n")
    return path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=sorted(SPLIT_SEED), required=True)
    ap.add_argument("--n", type=int, default=30, help="items per task and ruleset")
    ap.add_argument("--out", default="data")
    args = ap.parse_args()
    print("wrote", write(args.split, args.n, Path(args.out)))


if __name__ == "__main__":
    main()
