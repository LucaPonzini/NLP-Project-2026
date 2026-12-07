"""Reference agents: random and minimax (negamax with alpha-beta).

They use only the engine, never an LLM. Minimax values are heuristic: the
search depth is limited, so "best value at depth 3" is a reference for move
quality, not a proof of game-theoretic optimality.
"""
from __future__ import annotations

import random

from .engine import ARCH, apply_move, legal_moves, winner
from .game import BOARD_SIZE, NORTH, SOUTH, GameState, Move, opponent
from .rules import Ruleset

WIN = 10_000
INF = 10**9


# --------------------------------------------------------------- helpers
def _master_distance(state: GameState, player: str) -> int:
    """Chebyshev distance of the player's master from the enemy arch."""
    symbol = "S" if player == SOUTH else "N"
    target = ARCH[opponent(player)]
    for r in range(BOARD_SIZE):
        c = state.board[r].find(symbol)
        if c != -1:
            return max(abs(r - target[0]), abs(c - target[1]))
    return BOARD_SIZE  # master captured: the position is terminal anyway


def evaluate(state: GameState, player: str) -> int:
    """Static evaluation from the point of view of `player`.

    10 points per student of material difference, plus the difference in
    distance of the two masters from the arch they want to reach.
    """
    flat = "".join(state.board)
    mine, theirs = ("s", "n") if player == SOUTH else ("n", "s")
    material = flat.count(mine) - flat.count(theirs)
    return 10 * material + (
        _master_distance(state, opponent(player)) - _master_distance(state, player)
    )


# ---------------------------------------------------------------- search
def negamax(state: GameState, ruleset: Ruleset, depth: int,
            alpha: int = -INF, beta: int = INF) -> int:
    """Value of `state` for the player to move (alpha-beta pruned)."""
    w = winner(state)
    if w is not None:
        # the game is over: faster wins / slower losses are better / worse
        return (WIN + depth) if w == state.turn else -(WIN + depth)
    if depth == 0:
        return evaluate(state, state.turn)
    best = -INF
    for move in legal_moves(state, ruleset):
        value = -negamax(apply_move(state, move, ruleset), ruleset,
                         depth - 1, -beta, -alpha)
        if value > best:
            best = value
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break
    return best


def move_values(state: GameState, ruleset: Ruleset, depth: int = 3
                ) -> list[tuple[Move, int]]:
    """Exact minimax value (depth-limited) of every legal move, in engine order."""
    out = []
    for move in legal_moves(state, ruleset):
        child = apply_move(state, move, ruleset)
        out.append((move, -negamax(child, ruleset, depth - 1)))
    return out


def best_moves(state: GameState, ruleset: Ruleset, depth: int = 3
               ) -> tuple[int, list[Move]]:
    """Best value and all moves that reach it."""
    values = move_values(state, ruleset, depth)
    best = max(v for _, v in values)
    return best, [m for m, v in values if v == best]


def minimax_move(state: GameState, ruleset: Ruleset, depth: int = 3) -> Move:
    """Deterministic: the first best move in engine order."""
    return best_moves(state, ruleset, depth)[1][0]


def wins_in_one(state: GameState, ruleset: Ruleset) -> list[Move]:
    """Legal moves after which the mover has won immediately."""
    return [m for m in legal_moves(state, ruleset)
            if winner(apply_move(state, m, ruleset)) == state.turn]


# ---------------------------------------------------------------- random
def random_move(state: GameState, ruleset: Ruleset, rng: random.Random) -> Move:
    return rng.choice(legal_moves(state, ruleset))
