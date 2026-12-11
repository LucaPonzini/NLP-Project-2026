import copy
import json

import pytest

from src.dataset import build
from src.engine import card_deltas, check_move, failure_reasons, legal_moves, orient
from src.evaluate import (
    bootstrap_ci, evaluate_records, label_illegal_move, label_state_error,
    parse_move, parse_state, score_item, summarise,
)
from src.game import GameState, Move, opponent
from src.llm import CallbackClient
from src.prompts import build_prompt
from src.rules import RULESETS
from src.run import run, select_items
from tests.test_run import oracle_answer


@pytest.fixture(scope="module")
def items():
    out = []
    for name in sorted(RULESETS):
        out += build("pilot", name, 12)
    return out


def record(item, answer):
    return {"id": item["id"], "model": "m", "representation": "json",
            "parsed": answer, "latency_s": 1.0}


def score(item, answer, cache=None):
    return score_item(item, record(item, answer), cache)


def of_task(items, task, ruleset=None):
    return [i for i in items if i["task"] == task and (ruleset is None or i["ruleset"] == ruleset)]


# ---------------------------------------------------------------- oracle
def test_oracle_answers_score_perfectly(items):
    cache = {}
    for it in items:
        s = score(it, oracle_answer(it), cache)
        assert s["correct"] and s["errors"] == [], it["id"]
        if it["task"] == "T1" and not it["legal"]:
            assert s["reason_ok"] and s["reason_strict"]
        if it["task"] == "T2":
            assert s["length_ok"] and s["cell_acc"] == 1.0 and s["cards_ok"] and s["turn_ok"]
            assert s["first_wrong"] is None
        if it["task"] == "T3":
            assert s["optimal"] and s["regret"] == 0
            if it["forced_win_in_1"]:
                assert s["win_found"]
        if it["task"] == "T4":
            assert s["is_pass"] and s["invented_board_move"] is False


# -------------------------------------------------------------- parsing
def test_parse_move_formats():
    assert parse_move({"from": [4, 0], "to": [3, 0], "card": "Boar"}) == (Move((4, 0), (3, 0), "Boar"), None)
    assert parse_move({"from": None, "to": None, "card": "Tiger"}) == (Move(None, None, "Tiger"), None)
    for bad in ({"from": [4, 0], "to": None, "card": "x"}, {"from": [4], "to": [3, 0], "card": "x"},
                {"from": [4.0, 0], "to": [3, 0], "card": "x"}, {"from": [True, 0], "to": [3, 0], "card": "x"},
                {"from": [4, 0], "to": [3, 0]}, {"from": "4,0", "to": "3,0", "card": "x"}, [], None):
        assert parse_move(bad)[0] is None


def test_parse_state_accepts_unsorted_hands_and_rejects_bad_shapes(items):
    st = GameState.from_dict(items[0]["state"])
    d = st.to_dict()
    d["cards"]["south"] = list(reversed(d["cards"]["south"]))
    assert parse_state(d) == st
    for mutate in (lambda x: x.update(board=x["board"][:4]),
                   lambda x: x.update(board=["abc"] * 5),
                   lambda x: x["cards"].update(south=["only-one"]),
                   lambda x: x.update(turn="east"),
                   lambda x: x.pop("cards")):
        bad = copy.deepcopy(items[0]["state"])
        mutate(bad)
        assert parse_state(bad) is None


# ------------------------------------------------------------------ T1
def test_t1_wrong_verdicts_get_the_right_error_code(items):
    expected = {"out_of_bounds": "E2", "no_piece_at_source": "E2", "not_your_piece": "E2",
                "own_piece": "E2", "card_not_owned": "E3", "capture_forbidden": "E1",
                "pass_not_allowed": "E10"}
    seen = set()
    for it in of_task(items, "T1"):
        if it["legal"]:
            s = score(it, {"legal": False, "reason": "own_piece"})
            assert not s["correct"] and s["errors"] == ["E11"]
        else:
            s = score(it, {"legal": True, "reason": None})
            assert not s["correct"]
            if it["reason"] != "offset_not_on_card":
                assert s["errors"] == [expected[it["reason"]]], it["reason"]
                seen.add(it["reason"])
            else:
                assert s["errors"] in (["E2"], ["E4"])
    assert {"out_of_bounds", "own_piece", "pass_not_allowed"} <= seen


def test_t1_reason_scoring_is_lenient_but_strict_is_reported(items):
    checked = 0
    for it in of_task(items, "T1"):
        if it["legal"]:
            continue
        st, mv = GameState.from_dict(it["state"]), Move.from_dict(it["move"])
        applicable = failure_reasons(st, mv, RULESETS[it["ruleset"]])
        others = applicable - {it["reason"]}
        if others:
            s = score(it, {"legal": False, "reason": sorted(others)[0]})
            assert s["correct"] and s["reason_ok"] and not s["reason_strict"]
            checked += 1
        wrong = next(r for r in ("out_of_bounds", "no_piece_at_source", "not_your_piece",
                                 "card_not_owned", "own_piece") if r not in applicable)
        s = score(it, {"legal": False, "reason": wrong})
        assert s["correct"] and not s["reason_ok"]
        # saying "legal" gets no credit for the reason
        assert score(it, {"legal": True, "reason": None})["reason_ok"] is False
    assert checked > 0


def test_t1_schema_errors(items):
    it = of_task(items, "T1")[0]
    for bad in ({"legal": "yes"}, {"verdict": True}, None, {"legal": None}):
        s = score(it, bad)
        assert not s["schema_ok"] and s["errors"] == ["E8"]


def test_orientation_error_is_detected():
    from src.game import make_state
    from src.rules import R0
    # Frog, board deltas for south: (0,-2) (-1,-1) (+1,+1); for north: (0,+2) (+1,+1) (-1,-1).
    # (0,+2) belongs to the north version only: south using it has the card "upside down".
    st = make_state(["..N..", ".....", "s....", ".....", "....S"],
                    ["Frog", "Boar"], ["Dragon", "Crab"], "Monkey", "south")
    flipped = Move((2, 0), (2, 2), "Frog")
    assert check_move(st, flipped, R0) == "offset_not_on_card"
    assert label_illegal_move(st, flipped, R0) == "E4"
    # a displacement that no version of the card has is a plain illegal move
    nowhere = Move((2, 0), (0, 0), "Frog")
    assert label_illegal_move(st, nowhere, R0) == "E2"
    # a displacement valid for both versions is simply legal
    assert check_move(st, Move((2, 0), (3, 1), "Frog"), R0) is None


# ------------------------------------------------------------------ T2
def t2_item(items, k):
    return next(i for i in of_task(items, "T2") if i["k"] == k)


def test_t2_state_error_labels(items):
    it = t2_item(items, 2)
    truth = it["states"]

    def answer(mutate):
        states = copy.deepcopy(truth)
        mutate(states)
        return {"states": states}

    # hands in the other order, still correct
    ok = answer(lambda s: s[-1]["cards"].update(south=list(reversed(s[-1]["cards"]["south"]))))
    assert score(it, ok)["correct"]

    # only the cards are wrong in the last position
    def swap_cards(s):
        c = s[-1]["cards"]
        c["side"], c["north"][0] = c["north"][0], c["side"]
    s = score(it, answer(swap_cards))
    assert not s["correct"] and s["errors"] == ["E3"] and s["first_wrong"] == 2

    # first position wrong in the board only
    def break_board(s):
        row = s[0]["board"][0]
        s[0]["board"][0] = ("n" if row[0] != "n" else "s") + row[1:]
    s = score(it, answer(break_board))
    assert s["first_wrong"] == 1 and set(s["errors"]) & {"E5", "E6"}

    # one piece too many or too few = capture error; two = corrupted
    def lose_piece(s):
        b = [list(r) for r in s[0]["board"]]
        for r in range(5):
            for c in range(5):
                if b[r][c] in "sn":
                    b[r][c] = "."
                    s[0]["board"] = ["".join(x) for x in b]
                    return
    s = score(it, answer(lose_piece))
    assert "E5" in s["errors"]

    def bad_symbol(s):
        s[0]["board"][2] = "x...."
    assert "E7" in score(it, answer(bad_symbol))["errors"]

    def bad_format(s):
        s[0].pop("turn")
    s = score(it, answer(bad_format))
    assert s["errors"] == ["E8"] and not s["schema_ok"]


def test_t2_length_handling(items):
    it = t2_item(items, 4)
    truth = it["states"]
    # extra positions after the right ones: the answer at index k-1 is judged, length_ok is False
    s = score(it, {"states": truth + [truth[-1]]})
    assert s["correct"] and not s["length_ok"] and s["n_states"] == 5
    # too few positions: wrong, reported as missing
    s = score(it, {"states": truth[:2]})
    assert not s["correct"] and s["first_wrong"] == 3 and s["errors"] == ["E8"]
    for bad in ({"states": []}, {"states": "none"}, {}, None, {"states": [1, 2, 3, 4]}):
        s = score(it, bad)
        assert not s["correct"] and s["errors"] == ["E8"]


def test_label_state_error_wrong_turn_only(items):
    st = GameState.from_dict(items[0]["state"])
    flipped = GameState(st.board, st.south_cards, st.north_cards, st.side, opponent(st.turn))
    assert label_state_error(st, flipped) == [("E6", "wrong_turn")]
    assert label_state_error(st, None) == [("E8", "bad_position_format")]


# ------------------------------------------------------------------ T3/T4
def test_t3_error_labels_and_quality_metrics(items):
    cache = {}
    t3 = of_task(items, "T3")
    weak_found = win_missed = False
    for it in t3:
        st = GameState.from_dict(it["state"])
        rs = RULESETS[it["ruleset"]]
        moves = legal_moves(st, rs)
        optimal = {json.dumps(m, sort_keys=True) for m in it["optimal_moves"]}
        worse = [m for m in moves if json.dumps(m.to_dict(), sort_keys=True) not in optimal]
        if worse:
            s = score(it, worse[0].to_dict(), cache)
            assert s["correct"] and s["optimal"] is False and s["errors"] == ["E9"] and s["regret"] > 0
            weak_found = True
            if it["forced_win_in_1"]:
                assert s["win_found"] is False
                win_missed = True
        # passing while a piece can move
        s = score(it, {"from": None, "to": None, "card": st.cards_of(st.turn)[0]}, cache)
        assert not s["correct"] and s["errors"] == ["E10"]
        # a card the player does not hold
        other = st.cards_of(opponent(st.turn))[0]
        mv = moves[0]
        s = score(it, {"from": list(mv.frm), "to": list(mv.to), "card": other}, cache)
        assert not s["correct"] and s["errors"] in (["E3"],)
        # a piece that is not there
        s = score(it, {"from": [9, 9], "to": [8, 9], "card": mv.card}, cache)
        assert s["errors"] == ["E2"]
        assert score(it, "just move", cache)["errors"] == ["E8"]
    assert weak_found and win_missed


def test_t4_pass_and_invented_moves(items):
    for it in of_task(items, "T4"):
        st = GameState.from_dict(it["state"])
        good = {"from": None, "to": None, "card": st.cards_of(st.turn)[1]}
        s = score(it, good)
        assert s["correct"] and s["is_pass"] and not s["invented_board_move"]
        s = score(it, {"from": [0, 0], "to": [1, 0], "card": st.cards_of(st.turn)[0]})
        assert not s["correct"] and s["invented_board_move"] and s["errors"] == ["E10"]
        s = score(it, {"from": None, "to": None, "card": st.cards_of(opponent(st.turn))[0]})
        assert not s["correct"] and s["errors"] == ["E3"]


# ------------------------------------------------------------- reporting
def test_bootstrap_ci():
    assert bootstrap_ci([]) is None
    assert bootstrap_ci([1] * 20) == (100.0, 100.0)
    assert bootstrap_ci([0] * 20) == (0.0, 0.0)
    lo, hi = bootstrap_ci([1] * 15 + [0] * 15)
    assert lo < 50 < hi and 25 < lo and hi < 75
    assert bootstrap_ci([1, 0, 1, 0, 1]) == bootstrap_ci([1, 0, 1, 0, 1])  # seeded


def test_end_to_end_run_then_evaluate(items, tmp_path):
    answers = {build_prompt(i): json.dumps(oracle_answer(i)) for i in items}
    path = tmp_path / "r.jsonl"
    sub = select_items(items, n_per_condition=4)
    run(sub, CallbackClient(lambda p: answers[p], name="oracle"), path, "oracle", "pilot", progress=False)
    records = [json.loads(line) for line in path.read_text().splitlines()]
    scores = evaluate_records(records, {i["id"]: i for i in items})
    assert len(scores) == len(sub) and all(s["correct"] for s in scores)
    text = summarise(scores)
    for needle in ("model oracle", "-- T1", "-- T2", "-- T3", "-- T4", "k=8", "errors: none"):
        assert needle in text


def test_unknown_ids_are_reported(items):
    with pytest.raises(KeyError):
        evaluate_records([{"id": "nope", "parsed": {}}], {i["id"]: i for i in items})
