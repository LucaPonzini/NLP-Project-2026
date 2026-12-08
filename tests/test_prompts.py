import re

import pytest

from src.cards import ORIGINAL_CARDS
from src.dataset import build
from src.game import GameState, Move
from src.prompts import REASON_TEXT, build_prompt, describe_move
from src.rules import RULESETS


@pytest.fixture(scope="module")
def items():
    return {name: build("pilot", name, 12) for name in sorted(RULESETS)}


def card_lines(prompt):
    return re.findall(r"^- ([A-Za-z\-]+): ((?:\(-?\d,-?\d\)(?:, )?)+)$", prompt, re.MULTILINE)


def test_prompt_lists_exactly_the_five_cards_in_play_with_their_offsets(items):
    for name, rs in RULESETS.items():
        for it in items[name]:
            st = GameState.from_dict(it["state"])
            in_play = set(st.south_cards) | set(st.north_cards) | {st.side}
            lines = card_lines(build_prompt(it))
            assert {c for c, _ in lines} == in_play
            for card, offsets in lines:
                expected = ", ".join(f"({f},{r})" for f, r in rs.cards[card])
                assert offsets == expected


def test_counterfactual_rule_is_stated_only_for_rb(items):
    sentence = "Only a master may capture"
    for name, group in items.items():
        for it in group:
            assert (sentence in build_prompt(it)) == (name == "RB")


def test_capture_forbidden_code_only_listed_for_rb(items):
    for name, group in items.items():
        for it in group:
            if it["task"] == "T1":
                assert ("capture_forbidden" in build_prompt(it)) == (name == "RB")


def test_ra_prompts_use_neutral_names_only(items):
    for it in items["RA"]:
        names = {c for c, _ in card_lines(build_prompt(it))}
        assert names and all(n.startswith("Card-") for n in names)
        assert not names & set(ORIGINAL_CARDS)


def test_prompt_does_not_leak_ruleset_ids_or_answers(items):
    for name, group in items.items():
        for it in group:
            p = build_prompt(it)
            assert it["id"] not in p
            assert not re.search(r"\bR0\b|\bRA\b|\bRB\b", p)
            for banned in ("optimal", "winning_moves", "legal_moves", "minimax", "forced"):
                assert banned not in p


def test_t3_and_t4_share_the_same_question(items):
    t3 = next(i for i in items["RA"] if i["task"] == "T3")
    t4 = next(i for i in items["RA"] if i["task"] == "T4")
    q3 = build_prompt(t3).split("QUESTION\n")[1].split(", the player")[1]
    q4 = build_prompt(t4).split("QUESTION\n")[1].split(", the player")[1]
    assert q3 == q4
    assert "must pass" in q3  # the pass format is always offered, never hinted


def test_t2_prompt_lists_every_move_in_order(items):
    for name, group in items.items():
        for it in group:
            if it["task"] == "T2":
                p = build_prompt(it)
                for n, m in enumerate(it["moves"], 1):
                    assert f"{n}. {describe_move(Move.from_dict(m))}" in p
                assert f"exactly {it['k']} position" in p


def test_t1_prompt_describes_the_proposed_move(items):
    for group in items.values():
        for it in group:
            if it["task"] == "T1":
                assert describe_move(Move.from_dict(it["move"])) in build_prompt(it)


def test_every_reason_code_has_a_description():
    from src.dataset import ILLEGAL_REASONS
    assert set(ILLEGAL_REASONS) == set(REASON_TEXT)


def test_prompts_are_deterministic_and_reasonably_short(items):
    for group in items.values():
        for it in group:
            p = build_prompt(it)
            assert p == build_prompt(it)
            assert len(p) < 6000  # about 1500 tokens: fits any context window
