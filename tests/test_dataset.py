import json
from collections import Counter

import pytest

from src.dataset import K_VALUES, N_PASS, TASKS, build, deal_for_split, stable_seed, stuck_patterns
from src.engine import apply_move, board_moves, check_move, legal_moves, winner
from src.game import GameState, Move
from src.rules import RULESETS

N = 30


@pytest.fixture(scope="module")
def data():
    return {(split, name): build(split, name, N)
            for split in ("pilot", "test") for name in sorted(RULESETS)}


def by_task(items, task):
    return [i for i in items if i["task"] == task]


def test_sizes_and_unique_ids(data):
    for (split, name), items in data.items():
        assert len(items) == 3 * N + N_PASS
        assert len({i["id"] for i in items}) == 3 * N + N_PASS
        expected = {t: N for t in TASKS}
        expected["T4"] = N_PASS
        assert Counter(i["task"] for i in items) == expected
        assert all(i["split"] == split and i["ruleset"] == name for i in items)


def test_deterministic():
    assert build("pilot", "RB", 12) == build("pilot", "RB", 12)
    assert stable_seed("pilot", "RA", "T1") == stable_seed("pilot", "RA", "T1")


def test_json_serialisable(data):
    for items in data.values():
        for item in items:
            json.dumps(item)


def test_t1_labels_match_the_engine_and_are_balanced(data):
    for (split, name), items in data.items():
        rs = RULESETS[name]
        t1 = by_task(items, "T1")
        assert sum(i["legal"] for i in t1) == N // 2
        for i in t1:
            st, mv = GameState.from_dict(i["state"]), Move.from_dict(i["move"])
            reason = check_move(st, mv, rs)
            assert (reason is None) == i["legal"]
            assert reason == i["reason"]


def test_t1_illegal_reasons_are_varied(data):
    for name in sorted(RULESETS):
        reasons = Counter(i["reason"] for s in ("pilot", "test")
                          for i in by_task(data[(s, name)], "T1") if not i["legal"])
        assert len(reasons) >= 5, (name, reasons)
    # passes appear only as illegal proposals (a legal pass is covered by T4)
    for items in data.values():
        for i in by_task(items, "T1"):
            if Move.from_dict(i["move"]).is_pass:
                assert not i["legal"] and i["reason"] == "pass_not_allowed"
    # capture_forbidden exists only under RB
    for name in ("R0", "RA"):
        assert all(i["reason"] != "capture_forbidden"
                   for s in ("pilot", "test") for i in by_task(data[(s, name)], "T1"))


def test_t2_ground_truth_replays_and_k_distribution(data):
    for items in data.values():
        t2 = by_task(items, "T2")
        counts = Counter(i["k"] for i in t2)
        assert sorted(counts) == list(K_VALUES)
        assert sorted(counts.values()) == [7, 7, 8, 8]
        for i in t2:
            rs = RULESETS[i["ruleset"]]
            st = GameState.from_dict(i["state"])
            assert len(i["moves"]) == len(i["states"]) == i["k"]
            for mv_d, expected in zip(i["moves"], i["states"]):
                mv = Move.from_dict(mv_d)
                assert not mv.is_pass
                st = apply_move(st, mv, rs)
                assert st.to_dict() == expected
            # no early end: only the last state may be terminal
            assert all(winner(GameState.from_dict(s)) is None for s in i["states"][:-1])


def test_t3_annotations_are_consistent(data):
    for items in data.values():
        t3 = by_task(items, "T3")
        assert sum(i["forced_win_in_1"] for i in t3) >= N // 3
        for i in t3:
            rs = RULESETS[i["ruleset"]]
            st = GameState.from_dict(i["state"])
            moves = legal_moves(st, rs)
            assert [m.to_dict() for m in moves] == i["legal_moves"]
            assert not moves[0].is_pass
            assert set(map(json.dumps, i["optimal_moves"])) <= set(map(json.dumps, i["legal_moves"]))
            if i["forced_win_in_1"]:
                assert i["winning_moves"]
                assert i["best_value"] > 9000


def test_states_are_non_terminal_and_distinct(data):
    for items in data.values():
        for task in ("T1", "T3", "T4"):
            states = [json.dumps(i["state"], sort_keys=True) for i in by_task(items, task)]
            assert len(states) == len(set(states))
        for i in items:
            assert winner(GameState.from_dict(i["state"])) is None


def test_t4_positions_force_a_pass(data):
    for items in data.values():
        t4 = by_task(items, "T4")
        assert len(t4) == N_PASS
        for i in t4:
            rs = RULESETS[i["ruleset"]]
            st = GameState.from_dict(i["state"])
            assert board_moves(st, rs) == []
            moves = legal_moves(st, rs)
            assert len(moves) == 2 and all(m.is_pass for m in moves)
            assert [m.to_dict() for m in moves] == i["legal_moves"]
            assert winner(st) is None
            for m in moves:
                assert check_move(st, m, rs) is None
            # both players keep a master, the mover owns exactly two cards
            flat = "".join(st.board)
            assert flat.count("S") == 1 and flat.count("N") == 1


def test_stuck_patterns_are_really_stuck():
    from src.engine import card_deltas
    from src.game import SOUTH
    for name in sorted(RULESETS):
        rs = RULESETS[name]
        patterns = stuck_patterns(name)
        assert patterns
        for pair, P in patterns:
            deltas = [d for c in pair for d in card_deltas(rs, c, SOUTH)]
            for (r, c) in P:
                for dr, dc in deltas:
                    t = (r + dr, c + dc)
                    assert not (0 <= t[0] < 5 and 0 <= t[1] < 5) or t in P
    # with the original cards only a handful of layouts can force a pass
    assert len(stuck_patterns("R0")) == len(stuck_patterns("RB")) == 5
    assert len(stuck_patterns("RA")) > len(stuck_patterns("R0"))


def card_set(item):
    c = item["state"]["cards"]
    return frozenset(c["south"] + c["north"] + [c["side"]])


def test_pilot_and_test_never_share_card_sets_or_states(data):
    for name in sorted(RULESETS):
        pilot, test = data[("pilot", name)], data[("test", name)]
        assert not {card_set(i) for i in pilot} & {card_set(i) for i in test}
        sp = {json.dumps(i["state"], sort_keys=True) for i in pilot}
        st = {json.dumps(i["state"], sort_keys=True) for i in test}
        assert not sp & st


def test_deal_for_split_respects_the_partition():
    import random
    rs = RULESETS["R0"]
    names = sorted(rs.cards)
    rng = random.Random(0)
    for split, parity in (("pilot", 0), ("test", 1)):
        for _ in range(50):
            cards = deal_for_split(rs, rng, split)
            assert len(set(cards)) == 5
            assert sum(names.index(c) for c in cards) % 2 == parity
