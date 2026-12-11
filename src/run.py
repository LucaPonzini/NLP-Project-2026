"""Run a model on a dataset split and save every answer.

    # look at the prompts without calling any model
    python -m src.run --split pilot --dry-run

    # small pilot: 5 items per ruleset and task (T4: 5 too)
    python -m src.run --split pilot --model llama3.1:8b --n-per-condition 5

    # same items with a labelled grid and a list of pieces in the prompt
    python -m src.run --split pilot --model llama3.1:8b --n-per-condition 5 --repr grid

    # full test run (can be interrupted and restarted: finished ids are skipped)
    python -m src.run --split test --model llama3.1:8b

Results are appended to results/<split>_<model>.jsonl after every single call,
so nothing is lost if the run is interrupted. The ground truth is NOT stored
here: evaluation joins the answers with data/<split>.jsonl by id.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .llm import DEFAULT_HOST, OllamaClient
from .parsing import extract_json
from .prompts import REPRESENTATIONS, build_prompt


def load_items(split: str, data_dir: str | Path = "data") -> list[dict]:
    with open(Path(data_dir) / f"{split}.jsonl") as f:
        return [json.loads(line) for line in f]


def select_items(items: list[dict], n_per_condition: int | None = None,
                 tasks: list[str] | None = None, rulesets: list[str] | None = None
                 ) -> list[dict]:
    """Filter by task / ruleset and keep the first n items of each (ruleset, task).

    For T2 the first items cycle through k = 1, 2, 4, 8, so n >= 4 covers every length.
    """
    out, count = [], {}
    for it in items:
        if tasks and it["task"] not in tasks:
            continue
        if rulesets and it["ruleset"] not in rulesets:
            continue
        key = (it["ruleset"], it["task"])
        if n_per_condition is not None and count.get(key, 0) >= n_per_condition:
            continue
        count[key] = count.get(key, 0) + 1
        out.append(it)
    return out


def result_path(out_dir: str | Path, split: str, model: str,
                representation: str = "json") -> Path:
    suffix = "" if representation == "json" else f"_{representation}"
    return Path(out_dir) / f"{split}_{model.replace(':', '-').replace('/', '-')}{suffix}.jsonl"


def done_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    with path.open() as f:
        return {json.loads(line)["id"] for line in f if line.strip()}


def run(items: list[dict], client, path: Path, model_name: str, split: str,
        progress: bool = True, representation: str = "json") -> int:
    """Query the client for every item not yet in `path`. Returns the number of new calls."""
    path.parent.mkdir(parents=True, exist_ok=True)
    finished = done_ids(path)
    todo = [it for it in items if it["id"] not in finished]
    with path.open("a") as f:
        for n, it in enumerate(todo, 1):
            prompt = build_prompt(it, representation)
            reply = client.generate(prompt)
            if reply["error"] == "ollama_unreachable":
                # not a model answer: save nothing, so this item is retried next time
                raise SystemExit("Ollama is not reachable. Open the Ollama app and run the "
                                 "same command again: finished items are kept and skipped.")
            parsed, parse_error = extract_json(reply["text"])
            record = {
                "id": it["id"], "split": split, "ruleset": it["ruleset"], "task": it["task"],
                "model": model_name, "representation": representation, "prompt": prompt, "response": reply["text"],
                "parsed": parsed, "parse_error": parse_error, "error": reply["error"],
                "latency_s": reply["latency_s"], "prompt_tokens": reply["prompt_tokens"],
                "output_tokens": reply["output_tokens"],
            }
            f.write(json.dumps(record, sort_keys=True) + "\n")
            f.flush()
            if progress:
                status = reply["error"] or ("ok" if parsed is not None else parse_error)
                print(f"[{n}/{len(todo)}] {it['id']}  {reply['latency_s']:.1f}s  {status}", flush=True)
    return len(todo)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--split", choices=["pilot", "test"], required=True)
    ap.add_argument("--model", default="llama3.1:8b")
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="results")
    ap.add_argument("--host", default=DEFAULT_HOST)
    ap.add_argument("--n-per-condition", type=int, default=None,
                    help="keep only the first N items of each (ruleset, task)")
    ap.add_argument("--tasks", nargs="*", default=None, help="e.g. T1 T3")
    ap.add_argument("--rulesets", nargs="*", default=None, help="e.g. R0 RB")
    ap.add_argument("--dry-run", action="store_true",
                    help="print one prompt per task and exit, without calling any model")
    ap.add_argument("--repr", dest="representation", choices=REPRESENTATIONS, default="json",
                    help="how the position is written in the prompt (default: json)")
    ap.add_argument("--no-json-mode", action="store_true",
                    help="do not force Ollama's JSON mode")
    args = ap.parse_args()

    items = select_items(load_items(args.split, args.data), args.n_per_condition,
                         args.tasks, args.rulesets)
    if args.dry_run:
        shown = set()
        for it in items:
            if it["task"] not in shown:
                shown.add(it["task"])
                print("=" * 30, it["id"], "=" * 30)
                print(build_prompt(it, args.representation))
        print(f"{len(items)} items selected")
        return

    client = OllamaClient(args.model, host=args.host, json_mode=not args.no_json_mode)
    path = result_path(args.out, args.split, args.model, args.representation)
    meta_path = path.with_suffix(".meta.json")
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(client.describe(), indent=2))
    print(f"{len(items)} items -> {path}")
    run(items, client, path, args.model, args.split, representation=args.representation)


if __name__ == "__main__":
    main()
