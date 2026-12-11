import random

import pytest

from src.engine import (
    IllegalMove, apply_move, board_moves, card_deltas, check_move, game_result,
    initial_state, legal_moves, orient, play, winner,
)
from src.game import NORTH, SOUTH, GameState, Move, make_state
from src.rules import R0, RA, RB, RULESETS, Ruleset


def S(board, south, north, side, turn=SOUTH):
    return make_state(board, south, north, side, turn)


# ----------------------------------------------------------------- setup
def test_initial_board_and_cards():
    st = initial_state(["Tiger", "Boar", "Dragon", "Crab", "Monkey"])
    assert st.board == ("nnNnn", ".....", ".....", ".....", "ssSss")
    assert st.south_cards == ("Boar", "Tiger")  # sorted
    assert st.north_cards == ("Crab", "Dragon")
    assert st.side == "Monkey" and st.turn == SOUTH


def test_initial_legal_moves_count_by_hand():
    # Tiger: 5 jumps of two squares forward (back step leaves the board).
    # Boar: 5 steps forward; sideways steps hit the edge or an own piece.
    st = initial_state(["Tiger", "Boar", "Dragon", "Crab", "Monkey"])
    moves = legal_moves(st, R0)
    assert len(moves) == 10
    assert {m.card for m in moves} == {"Tiger", "Boar"}


# ----------------------------------------------------------- orientation
def test_orientation_is_rotated_for_north():
    # Frog (forward, right): (0,-2) (1,-1) (-1,1)
    assert set(card_deltas(R0, "Frog", SOUTH)) == {(0, -2), (-1, -1), (1, 1)}
    assert set(card_deltas(R0, "Frog", NORTH)) == {(0, 2), (1, 1), (-1, -1)}
    assert orient((2, 0), SOUTH) == (-2, 0)
    assert orient((2, 0), NORTH) == (2, 0)


# --------------------------------------------------------- apply / swap
def test_capture_and_card_swap():
    board = ["N....", ".n...", "..s..", ".....", "..S.."]
    st = S(board, ["Monkey", "Tiger"], ["Boar", "Crab"], "Rabbit")
    move = Move((2, 2), (1, 1), "Monkey")
    new = apply_move(st, move, R0)
    assert new.board == ("N....", ".s...", ".....", ".....", "..S..")
    assert new.south_cards == ("Rabbit", "Tiger")  # played Monkey, took Rabbit
    assert new.side == "Monkey"
    assert new.north_cards == ("Boar", "Crab")
    assert new.turn == NORTH
    # the input state is untouched (immutability)
    assert st.board[1] == ".n..." and st.side == "Rabbit"


def test_north_moves_in_the_other_direction():
    board = ["N....", ".....", ".....", ".....", "..S.."]
    st = S(board, ["Tiger", "Dragon"], ["Boar", "Crab"], "Monkey", NORTH)
    new = apply_move(st, Move((0, 0), (1, 0), "Boar"), R0)
    assert new.board[1][0] == "N" and new.board[0][0] == "."


# ------------------------------------------------------------ victories
def test_win_by_capturing_the_master():
    board = ["N....", ".s...", ".....", ".....", "..S.."]
    st = S(board, ["Monkey", "Tiger"], ["Boar", "Crab"], "Rabbit")
    new = apply_move(st, Move((1, 1), (0, 0), "Monkey"), R0)
    assert winner(new) == SOUTH
    assert game_result(new, R0) == SOUTH


def test_win_by_reaching_enemy_arch_south():
    board = [".....", "..S..", ".....", ".....", "N...."]
    st = S(board, ["Boar", "Tiger"], ["Crab", "Dragon"], "Monkey")
    assert winner(st) is None
    new = apply_move(st, Move((1, 2), (0, 2), "Boar"), R0)
    assert winner(new) == SOUTH


def test_win_by_reaching_enemy_arch_north():
    board = ["S....", ".....", ".....", "..N..", "....."]
    st = S(board, ["Crab", "Dragon"], ["Boar", "Tiger"], "Monkey", NORTH)
    new = apply_move(st, Move((3, 2), (4, 2), "Boar"), R0)
    assert winner(new) == NORTH


def test_student_on_the_arch_does_not_win():
    board = ["N....", ".....", ".....", "..s..", "....S"]
    st = S(board, ["Boar", "Tiger"], ["Crab", "Dragon"], "Monkey")
    # a south student already standing on the north arch (0,2): no win
    board = ["N.s..", ".....", ".....", ".....", "....S"]
    st = S(board, ["Boar", "Tiger"], ["Crab", "Dragon"], "Monkey")
    assert winner(st) is None


# ------------------------------------------------------------------ pass
STUCK_CARDS = {
    "X1": ((-1, 0), (0, -1)),
    "X2": ((-1, -1), (0, -2)),
    "X3": ((1, 0),), "X4": ((1, 0),), "X5": ((1, 0),),
}


def stuck_state():
    ruleset = Ruleset("T", STUCK_CARDS)
    st = S(["....N", ".....", ".....", ".....", "S...."],
           ["X1", "X2"], ["X3", "X4"], "X5", SOUTH)
    return st, ruleset


def test_player_without_moves_must_pass_and_does_not_lose():
    st, ruleset = stuck_state()
    assert board_moves(st, ruleset) == []
    assert game_result(st, ruleset) is None          # not a loss
    moves = legal_moves(st, ruleset)
    assert moves == [Move(None, None, "X1"), Move(None, None, "X2")]
    assert all(m.is_pass for m in moves)


def test_pass_exchanges_the_card_and_changes_turn():
    st, ruleset = stuck_state()
    new = apply_move(st, Move(None, None, "X1"), ruleset)
    assert new.board == st.board
    assert new.south_cards == ("X2", "X5")
    assert new.side == "X1"
    assert new.turn == NORTH


def test_pass_not_allowed_when_a_board_move_exists(start):
    assert check_move(start, Move(None, None, "Boar"), R0) == "pass_not_allowed"
    assert check_move(start, Move(None, None, "Dragon"), R0) == "card_not_owned"


def test_pass_json_roundtrip():
    m = Move(None, None, "Tiger")
    assert Move.from_dict(m.to_dict()) == m


# ----------------------------------------------------- illegal reasons
@pytest.fixture
def start():
    return initial_state(["Tiger", "Boar", "Dragon", "Crab", "Monkey"])


@pytest.mark.parametrize("move, reason", [
    (Move((5, 0), (4, 0), "Boar"), "out_of_bounds"),
    (Move((2, 2), (1, 2), "Boar"), "no_piece_at_source"),
    (Move((0, 0), (1, 0), "Boar"), "not_your_piece"),
    (Move((4, 0), (2, 0), "Dragon"), "card_not_owned"),
    (Move((4, 0), (4, -1), "Boar"), "out_of_bounds"),
    (Move((4, 0), (3, 1), "Boar"), "offset_not_on_card"),
    (Move((4, 0), (4, 1), "Boar"), "own_piece"),
    (Move((4, 0), (3, 0), "Boar"), None),
])
def test_reason_codes(start, move, reason):
    assert check_move(start, move, R0) == reason


def test_apply_illegal_raises(start):
    with pytest.raises(IllegalMove) as exc:
        apply_move(start, Move((4, 0), (4, 1), "Boar"), R0)
    assert exc.value.reason == "own_piece"


# ----------------------------------------------------------- ruleset RB
def test_rb_students_cannot_capture_but_masters_can():
    st_student = S(["N....", ".n...", "..s..", ".....", "....S"],
                   ["Monkey", "Tiger"], ["Boar", "Crab"], "Rabbit")
    mv = Move((2, 2), (1, 1), "Monkey")
    assert check_move(st_student, mv, R0) is None
    assert check_move(st_student, mv, RB) == "capture_forbidden"
    assert mv not in legal_moves(st_student, RB)

    st_master = S(["N....", ".n...", "..S..", ".....", "....s"],
                  ["Monkey", "Tiger"], ["Boar", "Crab"], "Rabbit")
    assert check_move(st_master, mv, RB) is None
    assert apply_move(st_master, mv, RB).board[1][1] == "S"


# ------------------------------------------------- independent validator
def independent_legal(state, move, ruleset):
    """A second, deliberately explicit implementation used to cross-check."""
    player = state.turn
    (fr, fc), (tr, tc) = move.frm, move.to
    if not (0 <= fr < 5 and 0 <= fc < 5 and 0 <= tr < 5 and 0 <= tc < 5):
        return False
    piece = state.board[fr][fc]
    mine = "sS" if player == SOUTH else "nN"
    theirs = "nN" if player == SOUTH else "sS"
    if piece not in mine:
        return False
    if move.card not in state.cards_of(player):
        return False
    ok = False
    for f, r in ruleset.cards[move.card]:
        if player == SOUTH:
            ok |= (tr - fr, tc - fc) == (-f, r)
        else:
            ok |= (tr - fr, tc - fc) == (f, -r)
    if not ok:
        return False
    target = state.board[tr][tc]
    if target in mine:
        return False
    if target in theirs and piece.islower() and not ruleset.students_can_capture:
        return False
    return True


def random_playout(ruleset, seed, max_plies=120):
    rng = random.Random(seed)
    st = initial_state(ruleset.deal(rng), first=rng.choice([SOUTH, NORTH]))
    history = [st]
    for _ in range(max_plies):
        if game_result(st, ruleset) is not None:
            break
        st = apply_move(st, rng.choice(legal_moves(st, ruleset)), ruleset)
        history.append(st)
    return history


@pytest.mark.parametrize("name", sorted(RULESETS))
def test_legal_moves_match_independent_validator(name):
    ruleset = RULESETS[name]
    for seed in range(25):
        for st in random_playout(ruleset, seed, max_plies=40):
            fast = set(board_moves(st, ruleset))
            slow = {
                Move((fr, fc), (tr, tc), card)
                for fr in range(5) for fc in range(5)
                for tr in range(-1, 6) for tc in range(-1, 6)
                for card in st.cards_of(st.turn)
                if independent_legal(st, Move((fr, fc), (tr, tc), card), ruleset)
            }
            assert fast == slow


@pytest.mark.parametrize("name", sorted(RULESETS))
def test_invariants_over_random_games(name):
    ruleset = RULESETS[name]
    for seed in range(60):
        history = random_playout(ruleset, 1000 + seed)
        for prev, cur in zip(history, history[1:]):
            assert cur.turn != prev.turn
            flat_prev, flat_cur = "".join(prev.board), "".join(cur.board)
            for sym, cap in (("S", 1), ("N", 1), ("s", 4), ("n", 4)):
                assert flat_cur.count(sym) <= min(cap, flat_prev.count(sym))
            cards = list(cur.south_cards) + list(cur.north_cards) + [cur.side]
            assert len(cards) == 5 and len(set(cards)) == 5
            assert len(cur.south_cards) == 2 and len(cur.north_cards) == 2
            # at most one piece disappears per move, and only by capture
            assert len(flat_prev.replace(".", "")) - len(flat_cur.replace(".", "")) in (0, 1)


@pytest.mark.parametrize("name", sorted(RULESETS))
def test_playouts_are_deterministic(name):
    assert random_playout(RULESETS[name], 7) == random_playout(RULESETS[name], 7)


def test_play_returns_one_state_per_move():
    st = initial_state(["Tiger", "Boar", "Dragon", "Crab", "Monkey"])
    first = legal_moves(st, R0)[0]
    states = play(st, [first], R0)
    assert len(states) == 1 and states[0] == apply_move(st, first, R0)


# ----------------------------------------------------------------- JSON
def test_json_roundtrip():
    st = random_playout(RA, 3)[5]
    assert GameState.from_dict(st.to_dict()) == st
    m = legal_moves(st, RA)[0]
    assert Move.from_dict(m.to_dict()) == m
    assert isinstance(st.to_json(), str)


# ------------------------------------------------------- failure_reasons
def test_failure_reasons_agree_with_check_move():
    from src.engine import failure_reasons
    for name in sorted(RULESETS):
        ruleset = RULESETS[name]
        for seed in range(6):
            for st in random_playout(ruleset, 300 + seed, max_plies=25)[2:]:
                cards = list(st.south_cards) + list(st.north_cards) + [st.side]
                for fr in range(-1, 6):
                    for fc in range(-1, 6):
                        for dr, dc in ((1, 0), (-2, 1), (0, -1), (2, 2), (-1, -1)):
                            for card in cards[:3]:
                                m = Move((fr, fc), (fr + dr, fc + dc), card)
                                reasons = failure_reasons(st, m, ruleset)
                                first = check_move(st, m, ruleset)
                                assert (first is None) == (not reasons)
                                if first is not None:
                                    assert first in reasons
        stuck, rs = stuck_state()
        for card in stuck.cards_of(stuck.turn):
            assert failure_reasons(stuck, Move(None, None, card), rs) == set()
        assert failure_reasons(stuck, Move(None, None, "X3"), rs) == {"card_not_owned"}
        start = initial_state(["Tiger", "Boar", "Dragon", "Crab", "Monkey"])
        assert failure_reasons(start, Move(None, None, "Boar"), R0) == {"pass_not_allowed"}
