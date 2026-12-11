# Rules used in the project

Source: official Arcane Wonders Onitama rulebook
(https://www.arcanewonders.com/wp-content/uploads/2021/05/Onitama-Rulebook.pdf). Cards: see `src/cards.py`.

## Base game (R0)

- Board 5x5. Coordinates are (row, column) with row 0 at the top. South starts on row 4 and moves towards row 0;
  North starts on row 0.
- Each player has 1 master and 4 students. Starting squares: master on the middle column of the home row,
  students on the other four squares of the home row. The temple arch of each player is the middle square of
  their home row: South (4,2), North (0,2).
- 16 cards exist; 5 are dealt per game: 2 for each player and 1 on the side.
- A card lists offsets (forward, right) as seen by its owner. For North the offsets are rotated by 180 degrees.
- A move: choose one of your two cards, one of your pieces and one offset of that card. The piece must stay on
  the board and may not land on a piece of its own colour. Landing on an enemy piece captures it. Pieces do not
  block each other (a move jumps over any piece in between).
- After a move the used card goes to the side and the previous side card goes to the mover's hand.
- Win: capture the enemy master, or move your own master onto the enemy temple arch.
  A student on the arch does not win.
- **Forced pass.** If a player has no legal move, they must pass: choose one of their cards, put it on the side
  and take the side card. Passing is not allowed when a legal move exists. A player with no legal move does
  not lose.

## Variants

| Ruleset | Cards | Change |
|---|---|---|
| R0 | the 16 original cards | none |
| RA | 16 invented cards `Card-A`..`Card-P` (neutral names, offsets made up for the project; none equals an original card or its left/right mirror image) | cards only |
| RB | the 16 original cards | **counterfactual capture rule:** only masters can capture. A student moving onto an enemy piece is an illegal move. |

## Answer formats

- A move: `{"card": "<name>", "from": [r, c], "to": [r, c]}`. A pass: `{"card": "<name>", "from": null, "to": null}`.
- A position: `{"board": [5 strings], "cards": {"south": [2], "north": [2], "side": "<name>"}, "turn": "south" | "north"}`.
  Board characters: `.` empty, `s` south student, `S` south master, `n` north student, `N` north master.

## Ground truth

`src/engine.py` is the single source of truth: `check_move` (legality, first failing reason),
`failure_reasons` (all failing reasons), `legal_moves`, `apply_move`, `winner`.
Illegal-move reasons: `out_of_bounds`, `no_piece_at_source`, `not_your_piece`, `card_not_owned`,
`offset_not_on_card`, `own_piece`, `capture_forbidden` (RB only), `pass_not_allowed`.
