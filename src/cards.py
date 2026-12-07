"""Movement cards for the simulator.

Offsets are written as (forward, right) from the point of view of the card
owner: ``forward`` is the direction of the opponent, ``right`` is the owner's
right-hand side. Negative numbers mean backward / left. The engine rotates
them by 180 degrees for the player who sits on the other side of the board.

ORIGINAL_CARDS: the 16 cards of the base game. They were transcribed from the
textual descriptions on chessvariants.org (Onitama page) and cross-checked
with a published review for the Goose card. They have NOT yet been compared
with a physical copy or the official rulebook images: do that before the
final run (open item in docs/protocol.md).

INVENTED_CARDS: 16 cards made up for this project, with neutral names, used by
the ruleset RA. Tests make sure that none of them coincides with an original
card or with its left/right mirror image.
"""
from __future__ import annotations

Offset = tuple[int, int]  # (forward, right)

ORIGINAL_CARDS: dict[str, tuple[Offset, ...]] = {
    "Tiger": ((2, 0), (-1, 0)),
    "Dragon": ((1, -2), (1, 2), (-1, -1), (-1, 1)),
    "Frog": ((0, -2), (1, -1), (-1, 1)),
    "Rabbit": ((0, 2), (1, 1), (-1, -1)),
    "Crab": ((0, -2), (0, 2), (1, 0)),
    "Elephant": ((0, -1), (0, 1), (1, -1), (1, 1)),
    "Goose": ((0, -1), (0, 1), (1, -1), (-1, 1)),
    "Rooster": ((0, -1), (0, 1), (1, 1), (-1, -1)),
    "Monkey": ((1, -1), (1, 1), (-1, -1), (-1, 1)),
    "Mantis": ((1, -1), (1, 1), (-1, 0)),
    "Eel": ((1, -1), (-1, -1), (0, 1)),
    "Cobra": ((1, 1), (-1, 1), (0, -1)),
    "Horse": ((1, 0), (-1, 0), (0, -1)),
    "Ox": ((1, 0), (-1, 0), (0, 1)),
    "Crane": ((1, 0), (-1, -1), (-1, 1)),
    "Boar": ((1, 0), (0, -1), (0, 1)),
}

INVENTED_CARDS: dict[str, tuple[Offset, ...]] = {
    "Card-A": ((2, 1), (0, -1), (-1, 0)),
    "Card-B": ((2, -1), (0, 1), (-1, 0)),
    "Card-C": ((1, 2), (-1, -2), (1, 0)),
    "Card-D": ((1, -2), (-1, 2), (1, 0)),
    "Card-E": ((2, 0), (0, 2), (0, -2)),
    "Card-F": ((1, 1), (1, -1), (-2, 0)),
    "Card-G": ((-1, -1), (-1, 1), (2, 0)),
    "Card-H": ((1, 0), (2, 1), (-1, -1)),
    "Card-I": ((1, 0), (2, -1), (-1, 1)),
    "Card-J": ((0, 1), (0, -1), (2, 2)),
    "Card-K": ((1, 1), (-1, -1), (2, -1)),
    "Card-L": ((1, -1), (-1, 1), (2, 1)),
    "Card-M": ((2, 1), (2, -1)),
    "Card-N": ((1, 0), (-1, 0), (-2, 0)),
    "Card-O": ((1, 2), (1, -2), (-1, 0)),
    "Card-P": ((0, 1), (1, -1), (-1, 0), (-2, 1)),
}
