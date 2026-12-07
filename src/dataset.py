"""Procedural dataset generation for the three tasks.

T1  legality judgement:  state + proposed move -> legal? (+ reason code)
T2  state tracking:      state + k moves        -> state after each move
T3  move choice:         state                  -> a move
T4  forced pass:         state in which no piece can move -> a pass

T4 positions cannot be sampled from play (a forced pass happens in about 1 of
20,000 positions), so they are constructed: an exhaustive search finds every
set of at most 5 pieces that blocks itself for a pair of cards, and the rest of
the position (other pieces, other cards) is filled in at random.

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
from functools import lru_cache
from pathlib import Path

from .agents import best_moves, wins_in_one
from .engine import (
    apply_move, board_moves, card_deltas, check_move, in_bounds, initial_state,
    legal_moves, winner,
)
from .game import ARCH, BOARD_SIZE, NORTH, SOUTH, GameState, Move, make_state, opponent
from .rules import RULESETS, Ruleset

SPLIT_SEED = {"pilot": 1000, "test": 2000}
SPLIT_PARITY = {"pilot": 0, "test": 1}
TASKS = ("T1", "T2", "T3")
N_PASS = 10  # T4 items per (split, ruleset)
K_VALUES = (1, 2, 4, 8)
ILLEGAL_REASONS = ("out_of_bounds", "no_piece_at_source", "not_your_piece",
                   "card_not_owned", "offset_not_on_card", "own_piece",
                   "capture_forbidden", "pass_not_allowed")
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
    two squares of the source (possibly off the board); plus the passes
    with the player's own cards (illegal while a piece can move)."""
    cards = list(state.south_cards) + list(state.north_cards) + [state.side]
    out = [Move(None, None, card) for card in state.cards_of(state.turn)]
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


# -------------------------------------------------------------------- T4
@lru_cache(maxsize=None)
def stuck_patterns(ruleset_name: str) -> tuple:
    """All (card pair, set of <= 5 squares) such that a SOUTH player owning
    exactly those squares with exactly that pair of cards cannot move.

    A set P is stuck iff every in-board target of every offset of every piece
    is again in P (own pieces block, the edge blocks). So P must be a union of
    per-square closures, which is what is enumerated here. NORTH patterns are
    the same sets rotated by 180 degrees.
    """
    rs = RULESETS[ruleset_name]
    out = []
    for pair in itertools.combinations(sorted(rs.cards), 2):
        deltas = [d for c in pair for d in card_deltas(rs, c, SOUTH)]
        singles = {}
        for r in range(BOARD_SIZE):
            for c in range(BOARD_SIZE):
                seen, stack = {(r, c)}, [(r, c)]
                while stack and len(seen) <= 5:
                    pr, pc = stack.pop()
                    for dr, dc in deltas:
                        q = (pr + dr, pc + dc)
                        if in_bounds(*q) and q not in seen:
                            seen.add(q)
                            stack.append(q)
                if len(seen) <= 5:
                    singles[(r, c)] = frozenset(seen)
        sets = set(singles.values())
        frontier = set(sets)
        for _ in range(4):
            new = {a | b for a in frontier for b in singles.values()
                   if len(a | b) <= 5} - sets
            if not new:
                break
            sets |= new
            frontier = new
        out += [(pair, tuple(sorted(P))) for P in sets]
    return tuple(sorted(out))


def stuck_states(ruleset: Ruleset, split: str, rng: random.Random, n: int) -> list[GameState]:
    """n distinct constructed non-terminal states where the mover must pass."""
    patterns = stuck_patterns(ruleset.name)
    names = sorted(ruleset.cards)
    index = {c: i for i, c in enumerate(names)}
    cells_all = [(r, c) for r in range(BOARD_SIZE) for c in range(BOARD_SIZE)]
    out: list[GameState] = []
    seen: set[GameState] = set()
    while len(out) < n:
        pair, P = rng.choice(patterns)
        turn = rng.choice([SOUTH, NORTH])
        mine = list(P) if turn == SOUTH else [(BOARD_SIZE - 1 - r, BOARD_SIZE - 1 - c) for r, c in P]
        masters = [c for c in mine if c != ARCH[opponent(turn)]]
        free = [c for c in cells_all if c not in mine]
        if not masters or not free:
            continue
        rows = [["."] * BOARD_SIZE for _ in range(BOARD_SIZE)]
        master = rng.choice(masters)
        sym_me = "sS" if turn == SOUTH else "nN"
        sym_op = "nN" if turn == SOUTH else "sS"
        for r, c in mine:
            rows[r][c] = sym_me[1] if (r, c) == master else sym_me[0]
        opp = rng.sample(free, rng.randint(1, min(5, len(free))))
        op_masters = [c for c in opp if c != ARCH[turn]]
        if not op_masters:
            continue
        op_master = rng.choice(op_masters)
        for r, c in opp:
            rows[r][c] = sym_op[1] if (r, c) == op_master else sym_op[0]
        rest = [c for c in names if c not in pair]
        extra = rng.sample(rest, 3)
        if (sum(index[c] for c in pair) + sum(index[c] for c in extra)) % 2 != SPLIT_PARITY[split]:
            continue
        mine_hand, other_hand, side = list(pair), extra[:2], extra[2]
        south, north = (mine_hand, other_hand) if turn == SOUTH else (other_hand, mine_hand)
        st = make_state(["".join(r) for r in rows], south, north, side, turn)
        if st in seen or winner(st) is not None or board_moves(st, ruleset):
            continue
        seen.add(st)
        out.append(st)
    return out


def make_t4(ruleset: Ruleset, state: GameState):
    moves = legal_moves(state, ruleset)
    assert all(m.is_pass for m in moves)
    return {"state": state.to_dict(), "legal_moves": [m.to_dict() for m in moves]}


# --------------------------------------------------------------- builders
def build(split: str, ruleset_name: str, n: int = 30, n_pass: int = N_PASS) -> list[dict]:
    """All items for one (split, ruleset): n each for T1-T3, n_pass for T4."""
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

    # T4: constructed positions in which the player to move must pass
    rng = random.Random(stable_seed(split, ruleset_name, "T4"))
    for i, st in enumerate(stuck_states(ruleset, split, rng, n_pass)):
        items.append({"id": f"{split}-{ruleset_name}-T4-{i:03d}", "task": "T4",
                      **make_t4(ruleset, st)})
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
    ap.add_argument("--n", type=int, default=30, help="items per task (T1-T3) and ruleset")
    ap.add_argument("--out", default="data")
    args = ap.parse_args()
    print("wrote", write(args.split, args.n, Path(args.out)))


if __name__ == "__main__":
    main()
