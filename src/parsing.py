"""Extract a JSON object from the raw text of a model answer.

Models sometimes wrap the JSON in code fences or add a sentence around it. We
accept those, but never repair broken JSON: an unparsable answer is an error of
type E8 (invalid JSON or schema), not something to be guessed.
"""
from __future__ import annotations

import json
import re

_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def _first_balanced_object(text: str) -> str | None:
    """The first {...} block with balanced braces (strings are respected)."""
    start = text.find("{")
    while start != -1:
        depth, in_str, escape = 0, False, False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                if escape:
                    escape = False
                elif ch == "\\":
                    escape = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start:i + 1]
        start = text.find("{", start + 1)
    return None


def extract_json(text: str | None) -> tuple[object | None, str | None]:
    """Return (object, None) on success or (None, error_message) on failure."""
    if text is None or not text.strip():
        return None, "empty_output"
    candidates = [text.strip()]
    candidates += [m.strip() for m in _FENCE.findall(text)]
    block = _first_balanced_object(text)
    if block:
        candidates.append(block)
    for cand in candidates:
        try:
            obj = json.loads(cand)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(obj, dict):
            return obj, None
    return None, "no_valid_json_object"
