import json

import pytest

from src.dataset import build
from src.llm import CallbackClient
from src.prompts import build_prompt
from src.run import done_ids, result_path, run, select_items


def oracle_answer(item):
    """The correct answer for an item, written in the format asked in the prompt."""
    t = item["task"]
    if t == "T1":
        return {"legal": item["legal"], "reason": item["reason"]}
    if t == "T2":
        return {"states": item["states"]}
    return item["optimal_moves"][0] if t == "T3" else item["legal_moves"][0]


@pytest.fixture(scope="module")
def items():
    return build("pilot", "RA", 8) + build("pilot", "R0", 8)


def test_select_items_filters_and_limits(items):
    sub = select_items(items, n_per_condition=2)
    assert len(sub) == 2 * 4 * 2  # 2 per (ruleset, task), 4 tasks, 2 rulesets
    assert {i["task"] for i in select_items(items, tasks=["T1"])} == {"T1"}
    assert {i["ruleset"] for i in select_items(items, rulesets=["RA"])} == {"RA"}
    t2 = [i["k"] for i in select_items(items, n_per_condition=4, tasks=["T2"], rulesets=["R0"])]
    assert t2 == [1, 2, 4, 8]  # the first four cover every sequence length


def test_run_writes_one_record_per_item_and_resumes(items, tmp_path):
    answers = {build_prompt(i): json.dumps(oracle_answer(i)) for i in items}
    calls = []

    def fn(prompt):
        calls.append(prompt)
        return answers[prompt]

    path = result_path(tmp_path, "pilot", "llama3.1:8b")
    assert path.name == "pilot_llama3.1-8b.jsonl"
    sub = select_items(items, n_per_condition=3)
    n = run(sub, CallbackClient(fn), path, "llama3.1:8b", "pilot", progress=False)
    assert n == len(sub) == len(calls)
    records = [json.loads(line) for line in path.read_text().splitlines()]
    assert [r["id"] for r in records] == [i["id"] for i in sub]
    for r, it in zip(records, sub):
        assert r["parsed"] == oracle_answer(it) and r["parse_error"] is None
        assert r["task"] == it["task"] and r["ruleset"] == it["ruleset"]
        # the ground truth is never stored with the answers
        assert not {"optimal_moves", "legal", "states", "winning_moves"} & set(r)

    # a second run does nothing; extending the selection only asks for the new items
    assert run(sub, CallbackClient(fn), path, "llama3.1:8b", "pilot", progress=False) == 0
    bigger = select_items(items, n_per_condition=4)
    assert run(bigger, CallbackClient(fn), path, "llama3.1:8b", "pilot", progress=False) == len(bigger) - len(sub)
    assert done_ids(path) == {i["id"] for i in bigger}


def test_unparsable_answers_are_recorded_not_dropped(items, tmp_path):
    path = tmp_path / "r.jsonl"
    run(select_items(items, n_per_condition=1)[:3], CallbackClient(lambda p: "no idea"),
        path, "m", "pilot", progress=False)
    records = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(records) == 3
    assert all(r["parsed"] is None and r["parse_error"] == "no_valid_json_object" for r in records)
    assert all(r["response"] == "no idea" for r in records)


def test_run_stops_cleanly_when_ollama_is_unreachable(items, tmp_path):
    class Down:
        def generate(self, prompt):
            return {"text": None, "latency_s": 0.0, "error": "ollama_unreachable",
                    "prompt_tokens": None, "output_tokens": None}

    path = tmp_path / "r.jsonl"
    with pytest.raises(SystemExit):
        run(items[:3], Down(), path, "m", "pilot", progress=False)
    # nothing is saved for an unreachable server, so the item is retried next time
    assert path.read_text() == "" and done_ids(path) == set()
    answers = {build_prompt(i): json.dumps(oracle_answer(i)) for i in items[:3]}
    assert run(items[:3], CallbackClient(lambda p: answers[p]), path, "m", "pilot",
               progress=False) == 3


def test_grid_runs_are_saved_apart_and_marked(items, tmp_path):
    assert result_path(tmp_path, "pilot", "m:1", "grid").name == "pilot_m-1_grid.jsonl"
    assert result_path(tmp_path, "pilot", "m:1").name == "pilot_m-1.jsonl"
    sub = select_items(items, n_per_condition=1)
    answers = {build_prompt(i, "grid"): json.dumps(oracle_answer(i)) for i in sub}
    path = result_path(tmp_path, "pilot", "m", "grid")
    run(sub, CallbackClient(lambda p: answers[p]), path, "m", "pilot",
        progress=False, representation="grid")
    records = [json.loads(line) for line in path.read_text().splitlines()]
    assert {r["representation"] for r in records} == {"grid"}
    assert all("Pieces:" in r["prompt"] for r in records)
