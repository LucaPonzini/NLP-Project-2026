"""Game objects: coordinates, moves and states.

Coordinates are (row, col), 0-indexed, row 0 at the top of the board.
South starts on row 4 (bottom) and moves toward row 0; north starts on row 0.

Board symbols: 's' south student, 'S' south master, 'n' north student,
'N' north master, '.' empty.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

BOARD_SIZE = 5
SOUTH = "south"
NORTH = "north"
EMPTY = "."

# Temple arch of each player (centre of that player's own back row).
ARCH = {SOUTH: (4, 2), NORTH: (0, 2)}


def opponent(player: str) -> str:
    return NORTH if player == SOUTH else SOUTH


def owner_of(symbol: str) -> str | None:
    if symbol in ("s", "S"):
        return SOUTH
    if symbol in ("n", "N"):
        return NORTH
    return None


@dataclass(frozen=True)
class Move:
    """A board move, or a pass (frm = to = None) that only exchanges a card.

    The official rulebook allows a pass only when no card allows any legal
    move: the player must still put one of their two cards on the side and
    take the side card.
    """
    frm: tuple[int, int] | None
    to: tuple[int, int] | None
    card: str

    @property
    def is_pass(self) -> bool:
        return self.frm is None

    def to_dict(self) -> dict:
        if self.is_pass:
            return {"from": None, "to": None, "card": self.card}
        return {"from": list(self.frm), "to": list(self.to), "card": self.card}

    @staticmethod
    def from_dict(d: dict) -> "Move":
        if d["from"] is None:
            return Move(None, None, d["card"])
        return Move(tuple(d["from"]), tuple(d["to"]), d["card"])


@dataclass(frozen=True)
class GameState:
    board: tuple[str, ...]        # 5 strings of length 5
    south_cards: tuple[str, ...]  # 2 card names, sorted
    north_cards: tuple[str, ...]  # 2 card names, sorted
    side: str                     # the neutral card
    turn: str                     # SOUTH or NORTH

    def cards_of(self, player: str) -> tuple[str, ...]:
        return self.south_cards if player == SOUTH else self.north_cards

    def piece_at(self, r: int, c: int) -> str:
        return self.board[r][c]

    def to_dict(self) -> dict:
        return {
            "board": list(self.board),
            "cards": {
                "south": list(self.south_cards),
                "north": list(self.north_cards),
                "side": self.side,
            },
            "turn": self.turn,
        }

    @staticmethod
    def from_dict(d: dict) -> "GameState":
        return make_state(
            d["board"], d["cards"]["south"], d["cards"]["north"],
            d["cards"]["side"], d["turn"],
        )

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True)

    def render(self) -> str:
        return "\n".join(self.board)


def make_state(board, south_cards, north_cards, side, turn) -> GameState:
    """Build a state, normalising the order of the two hands."""
    board = tuple(board)
    assert len(board) == BOARD_SIZE and all(len(r) == BOARD_SIZE for r in board)
    return GameState(
        board=board,
        south_cards=tuple(sorted(south_cards)),
        north_cards=tuple(sorted(north_cards)),
        side=side,
        turn=turn,
    )
