from src.cards import INVENTED_CARDS, ORIGINAL_CARDS

EXPECTED_ORIGINAL = {
    "Tiger", "Dragon", "Frog", "Rabbit", "Crab", "Elephant", "Goose", "Rooster",
    "Monkey", "Mantis", "Eel", "Cobra", "Horse", "Ox", "Crane", "Boar",
}


def mirror(offsets):
    return frozenset((f, -r) for f, r in offsets)


def test_sixteen_original_cards_with_expected_names():
    assert set(ORIGINAL_CARDS) == EXPECTED_ORIGINAL


def test_sixteen_invented_cards_with_neutral_names():
    assert len(INVENTED_CARDS) == 16
    assert all(name.startswith("Card-") for name in INVENTED_CARDS)


def test_offsets_are_sane():
    for deck in (ORIGINAL_CARDS, INVENTED_CARDS):
        for name, offsets in deck.items():
            assert 2 <= len(offsets) <= 4, name
            assert len(set(offsets)) == len(offsets), name  # no duplicates
            assert (0, 0) not in offsets, name
            assert all(abs(f) <= 2 and abs(r) <= 2 for f, r in offsets), name


def test_mirror_pairs_of_original_cards():
    pairs = [("Frog", "Rabbit"), ("Goose", "Rooster"), ("Eel", "Cobra"), ("Horse", "Ox")]
    for a, b in pairs:
        assert mirror(ORIGINAL_CARDS[a]) == frozenset(ORIGINAL_CARDS[b])


def test_invented_cards_are_new():
    originals = {frozenset(o) for o in ORIGINAL_CARDS.values()}
    originals |= {mirror(o) for o in ORIGINAL_CARDS.values()}
    seen = set()
    for name, offsets in INVENTED_CARDS.items():
        s = frozenset(offsets)
        assert s not in originals, f"{name} copies an original card"
        assert s not in seen, f"{name} duplicates another invented card"
        seen.add(s)
