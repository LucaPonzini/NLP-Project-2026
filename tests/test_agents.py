import random

from src.agents import (
    best_moves, evaluate, minimax_move, move_values, negamax, random_move, wins_in_one,
)
from src.engine import apply_move, initial_state, is_legal, legal_moves, winner
from src.game import NORTH, SOUTH, Move, make_state
from src.rules import R0, RULESETS


def S(board, south, north, side, turn=SOUTH):
    return make_state(board, south, north, side, turn)


def test_random_move_is_legal_and_seeded():
    st = initial_state(["Tiger", "Boar", "Dragon", "Crab", "Monkey"])
    a = random_move(st, R0, random.Random(5))
    b = random_move(st, R0, random.Random(5))
    assert a == b and is_legal(st, a, R0)


def test_wins_in_one_by_capture_and_by_arch():
    st = S(["N....", ".s...", ".....", ".....", "..S.."],
           ["Monkey", "Tiger"], ["Boar", "Crab"], "Rabbit")
    assert wins_in_one(st, R0) == [Move((1, 1), (0, 0), "Monkey")]
    st = S([".....", "..S..", ".....", ".....", "N...."],
           ["Boar", "Tiger"], ["Crab", "Dragon"], "Monkey")
    assert Move((1, 2), (0, 2), "Boar") in wins_in_one(st, R0)


def test_minimax_takes_a_win_in_one():
    st = S(["N....", ".s...", ".....", ".....", "..S.."],
           ["Monkey", "Tiger"], ["Boar", "Crab"], "Rabbit")
    move = minimax_move(st, R0, depth=3)
    assert winner(apply_move(st, move, R0)) == SOUTH
    best, optimal = best_moves(st, R0, 3)
    assert best > 9000 and move in optimal


def test_minimax_avoids_losing_the_master_to_a_capture_in_one():
    # The north student on (1,1) attacks (2,2) with Monkey (one step diagonally
    # forward for north). South has no immediate win with Boar/Ox.
    st = S(["N....", ".n...", "..S..", ".....", "....s"],
           ["Boar", "Ox"], ["Monkey", "Crab"], "Rabbit", SOUTH)
    assert not wins_in_one(st, R0)
    values = dict(move_values(st, R0, depth=2))
    losing, safe = [], []
    for move, value in values.items():
        child = apply_move(st, move, R0)
        (losing if wins_in_one(child, R0) else safe).append(value)
    assert losing and safe                      # the position is a real test
    assert all(v < -9000 for v in losing)       # leaving the master en prise loses
    assert minimax_move(st, R0, depth=2) in [
        m for m, v in values.items() if v == max(values.values())]
    assert max(values.values()) > -9000         # an escape exists and is chosen


def test_negamax_terminal_values():
    st = S(["N....", ".s...", ".....", ".....", "..S.."],
           ["Monkey", "Tiger"], ["Boar", "Crab"], "Rabbit")
    child = apply_move(st, Move((1, 1), (0, 0), "Monkey"), R0)
    assert winner(child) == SOUTH and child.turn == NORTH
    assert negamax(child, R0, 2) < -9000  # the side to move has already lost


def test_evaluate_is_antisymmetric():
    st = initial_state(["Tiger", "Boar", "Dragon", "Crab", "Monkey"])
    assert evaluate(st, SOUTH) == -evaluate(st, NORTH) == 0


def test_move_values_match_best_moves_on_random_positions():
    from tests.test_engine import random_playout
    for name, rs in sorted(RULESETS.items()):
        for seed in range(5):
            for st in random_playout(rs, 50 + seed, max_plies=12)[3:6]:
                if winner(st):
                    continue
                values = move_values(st, rs, 3)
                best, optimal = best_moves(st, rs, 3)
                assert best == max(v for _, v in values)
                assert set(optimal) == {m for m, v in values if v == best}
                assert minimax_move(st, rs, 3) in optimal
                assert {m for m, _ in values} == set(legal_moves(st, rs))
