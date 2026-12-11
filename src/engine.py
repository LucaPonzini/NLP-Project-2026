"""Deterministic rule engine: legality, move application, winner.

This module is the executable ground truth of the project. It never calls an
LLM and has no randomness.
"""
from __future__ import annotations

from .game import (
    ARCH, BOARD_SIZE, EMPTY, NORTH, SOUTH, GameState, Move,
    make_state, opponent, owner_of,
)
from .rules import Ruleset

INITIAL_BOARD = ("nnNnn", ".....", ".....", ".....", "ssSss")


class IllegalMove(ValueError):
    def __init__(self, reason: str, move: Move):
        super().__init__(f"{reason}: {move}")
        self.reason = reason
        self.move = move


def initial_state(cards5: list[str], first: str = SOUTH) -> GameState:
    """cards5 = [south1, south2, north1, north2, side]."""
    return make_state(INITIAL_BOARD, cards5[0:2], cards5[2:4], cards5[4], first)


def orient(offset: tuple[int, int], player: str) -> tuple[int, int]:
    """Turn a card offset (forward, right) into a board delta (d_row, d_col).

    South faces row 0: forward = -row, right = +col.
    North faces row 4 (rotated by 180 degrees): forward = +row, right = -col.
    """
    f, r = offset
    return (-f, r) if player == SOUTH else (f, -r)


def card_deltas(ruleset: Ruleset, card: str, player: str) -> list[tuple[int, int]]:
    return [orient(o, player) for o in ruleset.cards[card]]


def in_bounds(r: int, c: int) -> bool:
    return 0 <= r < BOARD_SIZE and 0 <= c < BOARD_SIZE


def check_move(state: GameState, move: Move, ruleset: Ruleset) -> str | None:
    """Return None if the move is legal, otherwise a reason code.

    The checks run in this fixed order (the first failing one is reported):
    out_of_bounds (source), no_piece_at_source, not_your_piece,
    card_not_owned, out_of_bounds (target), offset_not_on_card,
    own_piece, capture_forbidden. A pass is legal only if the player has no
    board move at all (reason code otherwise: pass_not_allowed).
    """
    player = state.turn
    if move.is_pass:
        if move.card not in state.cards_of(player):
            return "card_not_owned"
        if board_moves(state, ruleset):
            return "pass_not_allowed"
        return None
    (fr, fc), (tr, tc) = move.frm, move.to
    if not in_bounds(fr, fc):
        return "out_of_bounds"
    piece = state.piece_at(fr, fc)
    if piece == EMPTY:
        return "no_piece_at_source"
    if owner_of(piece) != player:
        return "not_your_piece"
    if move.card not in state.cards_of(player):
        return "card_not_owned"
    if not in_bounds(tr, tc):
        return "out_of_bounds"
    if (tr - fr, tc - fc) not in card_deltas(ruleset, move.card, player):
        return "offset_not_on_card"
    target = state.piece_at(tr, tc)
    if owner_of(target) == player:
        return "own_piece"
    if owner_of(target) == opponent(player):
        if piece.islower() and not ruleset.students_can_capture:
            return "capture_forbidden"
    return None


def failure_reasons(state: GameState, move: Move, ruleset: Ruleset) -> set[str]:
    """Every reason code that applies to a move (empty set iff it is legal).

    check_move reports only the first failing condition in a fixed order; a
    move can fail for several reasons at once, so when judging a model's
    explanation any applicable reason is acceptable.
    """
    player = state.turn
    out: set[str] = set()
    if move.is_pass:
        if move.card not in state.cards_of(player):
            out.add("card_not_owned")
        if board_moves(state, ruleset):
            out.add("pass_not_allowed")
        return out
    (fr, fc), (tr, tc) = move.frm, move.to
    src_ok, dst_ok = in_bounds(fr, fc), in_bounds(tr, tc)
    if not (src_ok and dst_ok):
        out.add("out_of_bounds")
    piece = state.piece_at(fr, fc) if src_ok else EMPTY
    if src_ok and piece == EMPTY:
        out.add("no_piece_at_source")
    if src_ok and piece != EMPTY and owner_of(piece) != player:
        out.add("not_your_piece")
    if move.card not in state.cards_of(player):
        out.add("card_not_owned")
    if move.card in ruleset.cards and (tr - fr, tc - fc) not in card_deltas(ruleset, move.card, player):
        out.add("offset_not_on_card")
    if dst_ok:
        target = state.piece_at(tr, tc)
        if owner_of(target) == player:
            out.add("own_piece")
        if (owner_of(target) == opponent(player) and src_ok and piece.islower()
                and not ruleset.students_can_capture):
            out.add("capture_forbidden")
    return out


def is_legal(state: GameState, move: Move, ruleset: Ruleset) -> bool:
    return check_move(state, move, ruleset) is None


def board_moves(state: GameState, ruleset: Ruleset) -> list[Move]:
    """Moves of a piece, in a fixed deterministic order (no passes)."""
    player = state.turn
    moves: list[Move] = []
    for r in range(BOARD_SIZE):
        for c in range(BOARD_SIZE):
            if owner_of(state.board[r][c]) != player:
                continue
            for card in state.cards_of(player):
                for dr, dc in card_deltas(ruleset, card, player):
                    move = Move((r, c), (r + dr, c + dc), card)
                    if check_move(state, move, ruleset) is None:
                        moves.append(move)
    return moves


def legal_moves(state: GameState, ruleset: Ruleset) -> list[Move]:
    """All legal moves. If no piece can move, the two passes (one per card)."""
    moves = board_moves(state, ruleset)
    if moves:
        return moves
    return [Move(None, None, card) for card in state.cards_of(state.turn)]


def apply_move(state: GameState, move: Move, ruleset: Ruleset) -> GameState:
    """Return the new state. Raises IllegalMove if the move is not legal."""
    reason = check_move(state, move, ruleset)
    if reason is not None:
        raise IllegalMove(reason, move)
    player = state.turn
    rows = [list(row) for row in state.board]
    if not move.is_pass:
        (fr, fc), (tr, tc) = move.frm, move.to
        rows[tr][tc] = rows[fr][fc]  # a captured piece is simply overwritten
        rows[fr][fc] = EMPTY
    hand = [c for c in state.cards_of(player) if c != move.card] + [state.side]
    south = hand if player == SOUTH else list(state.south_cards)
    north = hand if player == NORTH else list(state.north_cards)
    return make_state(
        ["".join(row) for row in rows], south, north, move.card, opponent(player)
    )


def winner(state: GameState) -> str | None:
    """Winner by capture of the master or by reaching the enemy temple arch."""
    flat = "".join(state.board)
    if "S" not in flat:
        return NORTH
    if "N" not in flat:
        return SOUTH
    ar, ac = ARCH[NORTH]
    if state.board[ar][ac] == "S":
        return SOUTH
    ar, ac = ARCH[SOUTH]
    if state.board[ar][ac] == "N":
        return NORTH
    return None


def game_result(state: GameState, ruleset: Ruleset) -> str | None:
    """Winner, or None if the game goes on.

    As in the official rules, a player who cannot move does not lose: they
    pass (see Move.is_pass), so the only ways to win are the two in winner().
    """
    return winner(state)


def play(state: GameState, moves: list[Move], ruleset: Ruleset) -> list[GameState]:
    """States after each move (the initial state is not included)."""
    states = []
    for move in moves:
        state = apply_move(state, move, ruleset)
        states.append(state)
    return states
