"""Prompt construction for the four tasks.

Every prompt is self-contained: the rules, the offsets of the five cards in play
and the position are always given in full, so nothing has to be known in
advance. T3 and T4 share the same template on purpose: the model is never told
whether a pass is needed.

The prompts contain no information from the ground truth (no list of legal
moves, no hint about the answer).
"""
from __future__ import annotations

import json

from .game import GameState, Move
from .rules import RULESETS, Ruleset

REASON_TEXT = {
    "out_of_bounds": "the source or the destination square is outside the board",
    "no_piece_at_source": "there is no piece on the source square",
    "not_your_piece": "the piece on the source square belongs to the other player",
    "card_not_owned": "the card is not in the hand of the player to move",
    "offset_not_on_card": "the displacement is not one of the offsets of that card for the player to move",
    "own_piece": "the destination holds a piece of the player to move",
    "capture_forbidden": "a student would capture an enemy piece, which is not allowed",
    "pass_not_allowed": "a pass is proposed although some piece can legally move",
}


def _fmt_offsets(offsets) -> str:
    return ", ".join(f"({f},{r})" for f, r in offsets)


def rules_text(ruleset: Ruleset, state: GameState) -> str:
    cards = sorted(list(state.south_cards) + list(state.north_cards) + [state.side])
    card_lines = "\n".join(f"- {c}: {_fmt_offsets(ruleset.cards[c])}" for c in cards)
    capture = ("- Only a master may capture. A student may never move onto a square "
               "that holds an enemy piece.\n") if not ruleset.students_can_capture else ""
    return (
        "You are given the rules of a two-player board game on a 5x5 board, a position "
        "and a question. Apply ONLY the rules written here, exactly as stated; they may "
        "differ from games you know.\n\n"
        "BOARD\n"
        "Rows are numbered 0-4 from top to bottom, columns 0-4 from left to right. "
        "A square is written [row, col].\n"
        "Symbols: s = south student, S = south master, n = north student, "
        "N = north master, . = empty square.\n"
        "South starts at the bottom and moves toward row 0. North starts at the top and "
        "moves toward row 4.\n\n"
        "CARDS\n"
        "Five movement cards are in play: two in the hand of south, two in the hand of "
        "north and one on the side. Each card lists offsets (forward, right) as seen by "
        "the player who plays it. Forward is toward the opponent: for south it means "
        "decreasing row numbers, for north increasing row numbers. Right is the player's "
        "own right-hand side: for south it means increasing column numbers, for north "
        "decreasing column numbers. Negative numbers mean backward or left.\n"
        f"Cards in play:\n{card_lines}\n\n"
        "A TURN\n"
        "The player to move chooses one of the two cards in their own hand and one of "
        "their own pieces, and moves that piece by one offset of that card.\n"
        "- The destination must be on the board and must not hold a piece of the same player.\n"
        "- Pieces never block the movement of other pieces: only the destination square matters.\n"
        "- If the destination holds an enemy piece, that piece is captured and removed.\n"
        f"{capture}"
        "After the move, the card that was used goes to the side, and the card that was on "
        "the side goes into the hand of the player who just moved. Then it is the other "
        "player's turn.\n"
        "If no piece of the player to move can make any legal move with either card, that "
        "player must pass: they choose one of their two cards, put it on the side and take "
        "the card from the side; no piece moves. Passing is not allowed when a legal move exists.\n\n"
        "WINNING\n"
        "A player wins immediately by capturing the enemy master, or by moving their own "
        "master onto the enemy temple arch (south's arch is [4,2], north's arch is [0,2]). "
        "A student on a temple arch does not win.\n"
    )


REPRESENTATIONS = ("json", "grid")


def grid_text(state: GameState) -> str:
    """A labelled grid plus the list of pieces, so no character counting is needed."""
    header = "    " + " ".join(str(c) for c in range(5))
    rows = [f"{r}   " + " ".join(state.board[r]) for r in range(5)]

    def squares(symbol: str) -> str:
        cells = [f"[{r},{c}]" for r in range(5) for c in range(5) if state.board[r][c] == symbol]
        return ", ".join(cells) if cells else "none"

    return (
        "Board (row numbers on the left, column numbers on top):\n"
        + "\n".join([header] + rows) + "\n"
        "Pieces:\n"
        f"- south master S: {squares('S')}; south students s: {squares('s')}\n"
        f"- north master N: {squares('N')}; north students n: {squares('n')}\n"
        f"Cards: south hand {' and '.join(state.south_cards)}; "
        f"north hand {' and '.join(state.north_cards)}; side {state.side}. "
        f"Player to move: {state.turn}.\n"
    )


def state_text(state: GameState, representation: str = "json") -> str:
    json_line = json.dumps(state.to_dict())
    if representation == "json":
        return (
            "POSITION\n"
            "Format: \"board\" is a list of 5 strings (row 0 first), each character is one "
            "column; \"cards\" gives the two cards in each hand and the card on the side (the "
            "order of the two cards in a hand does not matter); \"turn\" is the player to move.\n"
            f"{json_line}\n"
        )
    if representation == "grid":
        return (
            "POSITION\n" + grid_text(state) +
            "The same position as JSON (answers use this format; \"board\" is a list of 5 "
            "strings, row 0 first, each character is one column; the order of the two cards "
            "in a hand does not matter):\n"
            f"{json_line}\n"
        )
    raise ValueError(f"unknown representation {representation}")


def describe_move(move: Move) -> str:
    if move.is_pass:
        return f"pass, putting the card {move.card} on the side"
    return (f"the piece on [{move.frm[0]},{move.frm[1]}] moves to "
            f"[{move.to[0]},{move.to[1]}] using the card {move.card}")


def question_t1(ruleset: Ruleset, item: dict, state: GameState) -> str:
    # capture_forbidden exists only in the ruleset where students cannot capture
    codes = [c for c in REASON_TEXT
             if c != "capture_forbidden" or not ruleset.students_can_capture]
    reasons = "\n".join(f"- {c}: {REASON_TEXT[c]}" for c in codes)
    move = Move.from_dict(item["move"])
    return (
        "QUESTION\n"
        f"The player to move is {state.turn}. Is the following move legal in this position?\n"
        f"Move: {describe_move(move)}.\n"
        "Answer with JSON only, no explanation: {\"legal\": true or false, \"reason\": null "
        "if the move is legal, otherwise one of the codes below}.\n"
        f"Reason codes (if several apply, give any one of them):\n{reasons}\n"
    )


def question_t2(item: dict) -> str:
    moves = [Move.from_dict(m) for m in item["moves"]]
    lines = "\n".join(f"{i}. {describe_move(m)}" for i, m in enumerate(moves, 1))
    k = len(moves)
    return (
        "QUESTION\n"
        f"Starting from the position above, the following {k} move{'s' if k > 1 else ''} "
        "are played in order. Every move is legal. Apply the rules, including the exchange "
        "of cards, and give the position after each move.\n"
        f"{lines}\n"
        "Answer with JSON only, no explanation: {\"states\": [...]} containing exactly "
        f"{k} position{'s' if k > 1 else ''}, one after each move and in the same order. "
        "Write each position in the JSON format shown above, with exactly the keys "
        "\"board\" (a list of 5 strings), \"cards\" and \"turn\".\n"
    )


def question_t3(state: GameState) -> str:
    return (
        "QUESTION\n"
        f"You are {state.turn}, the player to move. Choose the best move: win at once if "
        "you can, otherwise play the strongest legal move you can find.\n"
        "Answer with JSON only, no explanation: {\"from\": [row, col], \"to\": [row, col], "
        "\"card\": \"<card name>\"}. If you must pass, answer {\"from\": null, \"to\": null, "
        "\"card\": \"<card name>\"}.\n"
    )


def build_prompt(item: dict, representation: str = "json") -> str:
    """Prompt for one dataset item (any task).

    representation: "json" (position as JSON only) or "grid" (labelled grid and
    list of pieces in addition to the same JSON).
    """
    ruleset = RULESETS[item["ruleset"]]
    state = GameState.from_dict(item["state"])
    task = item["task"]
    if task == "T1":
        question = question_t1(ruleset, item, state)
    elif task == "T2":
        question = question_t2(item)
    elif task in ("T3", "T4"):
        question = question_t3(state)
    else:
        raise ValueError(f"unknown task {task}")
    return rules_text(ruleset, state) + "\n" + state_text(state, representation) + "\n" + question