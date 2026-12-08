from src.parsing import extract_json


def test_plain_json():
    assert extract_json('{"legal": true, "reason": null}') == ({"legal": True, "reason": None}, None)


def test_code_fence_and_surrounding_text():
    text = 'Sure! Here is the answer:\n```json\n{"from": [4, 0], "to": [3, 0], "card": "Boar"}\n```\nHope it helps.'
    assert extract_json(text)[0] == {"from": [4, 0], "to": [3, 0], "card": "Boar"}
    assert extract_json('The move is {"from": null, "to": null, "card": "Tiger"} as required.')[0] == {
        "from": None, "to": None, "card": "Tiger"}


def test_nested_objects_and_braces_inside_strings():
    text = 'Answer: {"states": [{"board": ["a{b", ".....", ".....", ".....", "....."], "turn": "north"}]} done'
    obj, err = extract_json(text)
    assert err is None and obj["states"][0]["turn"] == "north"


def test_broken_or_empty_output_is_an_error_not_repaired():
    assert extract_json('{"legal": true, "reason": ') == (None, "no_valid_json_object")
    assert extract_json("I think the move is legal.") == (None, "no_valid_json_object")
    assert extract_json("") == (None, "empty_output")
    assert extract_json(None) == (None, "empty_output")
    assert extract_json("   \n") == (None, "empty_output")


def test_top_level_non_object_is_rejected():
    assert extract_json("[1, 2, 3]") == (None, "no_valid_json_object")
    assert extract_json('"hello"') == (None, "no_valid_json_object")
