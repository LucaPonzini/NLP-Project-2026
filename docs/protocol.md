# Experimental Protocol (v1.0, frozen before the test run)

Track 7 - Rules, States and Moves: LLMs and Board Games.
Reference paper: Gui et al., *LogicGame: Benchmarking Rule-Based Reasoning Abilities of LLMs*, Findings of ACL 2025.

## 1. Research questions

- **RQ1 (rule application / memorisation).** Does accuracy drop when the original rules are replaced by unseen
  cards or a counterfactual rule? Measure: generalisation gap (R0 minus RA/RB, in percentage points) per task and model.
  *Hypothesis:* accuracy is lower on both variants, and lowest on the counterfactual rule.
- **RQ2 (state tracking).** How does exact state accuracy change with the number of moves k in {1, 2, 4, 8}?
  *Hypothesis:* accuracy decreases with k; errors accumulate.
- **RQ3 (legality vs quality).** Is proposing a legal move the same as proposing a good one?
  *Hypothesis:* the legal-move rate is clearly higher than strategic quality.
- **RQ4 (rare rules).** Do models know the rule of the forced pass, which almost never occurs in ordinary play?

(The hypotheses are those of protocol v0.2, written before the test run; the report compares them with the data.)

## 2. Game and rulesets

Onitama (5x5), rules as in `docs/rules.md`, including the forced pass of the official rulebook.
R0 original cards; RA 16 invented cards with neutral names; RB original cards with the counterfactual rule
"only masters can capture". The simulator (`src/engine.py`) is the ground truth.

## 3. Tasks and datasets

All items are generated with fixed seeds (`python -m src.dataset --split {pilot,test} --n N`). The pilot and the
test split deal cards from disjoint halves of the card pool. Positions come from games of 2-40 plies
played by a mixed random policy.

| Task | Item | Correct answer | Items per ruleset (test) |
|---|---|---|---|
| T1 legality | position + move | verdict legal/illegal (+ reason, scored separately) | 50 (half legal; illegal reasons uniform) |
| T2 state tracking | position + k moves, k cycling 1, 2, 4, 8 | the position after each move; scored on the last (index k-1) | 50 |
| T3 move choice | position | a legal move; quality against depth-3 minimax; one third of the positions have a forced win in 1 | 50 |
| T4 forced pass | stuck position | a pass (only legal answer) | 10 (5 constructed patterns for R0/RB, 53 for RA) |

Test split: 3 rulesets x (50 + 50 + 50 + 10) = **480 prompts per model and representation**.
Chance / baselines: T1 50%; T3 about 50% legal and about 8% optimal for a random plausible move (about 16% of
the legal ones).

## 4. Prompts and representations

Every prompt contains the rules of the ruleset, the position, the question and the exact JSON answer format.
Two representations of the position: `json` (board as 5 strings) and `grid` (a labelled grid and the list of
pieces, followed by the same JSON). `grid` is the main representation; `json` is run for one model as a
comparison. Prompts were developed on the pilot split and frozen before the test run.

## 5. Models and decoding

Local models through Ollama (default builds), no paid service: `llama3.1:8b` (grid and json), `gemma2:9b` (grid),
`qwen2.5:14b` (grid). `qwen2.5:7b` was run only in the pilot. Decoding: temperature 0, seed 0, JSON mode,
context 4096, at most 2048 new tokens. One run per condition.

## 6. Metrics, parsing and statistics

- Parsing is strict: text outside a valid JSON object is tolerated, nothing is repaired (`src/parsing.py`).
- T1: verdict accuracy; acceptance rate of legal moves and rejection rate of illegal ones; reason correct
  (one of the reasons that really apply).
- T2: exact final state (primary); card exchange correct; mean cell accuracy; first wrong position; exactly k
  positions returned (reported separately).
- T3: legal move rate (primary); optimal among legal (zero regret against depth-3 minimax); winning move found on
  forced-win positions.
- T4: valid pass rate; share of answers that propose a board move.
- Statistics: 95% Wilson intervals; gaps as differences of proportions with a normal interval.

## 7. Error taxonomy

E1 original rule applied (RB capture); E2 other illegal move; E3 card or card-exchange error; E4 wrong orientation;
E5 capture forgotten or invented (one piece too many/few); E6 corrupted state; E7 invented component;
E8 invalid answer (unparseable, wrong schema, too few positions); E9 legal but weak; E10 pass rule mishandled;
E11 legal move wrongly rejected. An answer can carry several codes. For illegal moves the program applies the
checks in a fixed order and reports the first failing one. A sample of 30 labels is checked by hand
(`python -m src.manual_check`).

## 8. Changes since v0.2 (decided on the pilot, before the test run)

1. Added the `grid` representation: with `json` the first pilot showed models choosing squares without pieces.
2. T2 prompt: the final sentence now names the exact JSON keys, after the pilot showed that one model returned
   a different format (E8).
3. Test size raised to n = 50 per ruleset and task (480 prompts per model) because the pilot intervals were too
   wide; models: llama3.1:8b, gemma2:9b and qwen2.5:14b (qwen2.5:7b only in the pilot).
4. Added error code E11.
5. T2 is judged at index k-1 of the returned list; a wrong number of positions is reported separately.

The test split was run once with the frozen prompts; the results and the comparison with the hypotheses are in the report.
