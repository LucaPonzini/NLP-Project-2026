# Experimental Protocol (v0.2, frozen before the main run)

Track 7 - Rules, States and Moves: LLMs and Board Games.
Reference paper: Gui et al., *LogicGame: Benchmarking Rule-Based Reasoning Abilities of LLMs*, Findings of ACL 2025.

## 1. Research question

Can small open LLMs apply the rules of a board game described in natural language, track its state over a sequence of moves, and choose good moves, when the rules differ from the original game?

- **RQ1 (rule application / memorisation).** Does accuracy drop when the original rules are replaced by unseen cards or a counterfactual rule? Measure: generalisation gap (original minus variant, in percentage points) per task and model.
  *Hypothesis:* accuracy is lower on both variants, and lowest on the counterfactual rule that contradicts the original game.
- **RQ2 (state tracking).** How does exact state accuracy change with the number of moves k in {1, 2, 4, 8}?
  *Hypothesis:* accuracy decreases with k; errors accumulate.
- **RQ3 (legality vs quality).** Is proposing a legal move the same as proposing a good one?
  *Hypothesis:* legal move rate is clearly higher than strategic quality.
- **RQ4 (rare rules).** Do models know the rule of the forced pass, which almost never occurs in ordinary play?
  *Hypothesis:* models rarely pass when they must, and propose invented board moves instead.
- **Optional (only if time remains).** One-shot vs zero-shot on state tracking (LogicGame reports that examples help execution but can hurt planning).

## 2. Differences from LogicGame

| LogicGame | This project |
|---|---|
| General benchmark, many puzzle types | One board game, studied in depth |
| Hand-written problems, public dataset | Procedurally generated states, fixed seeds |
| Process compared as character-level string similarity | States compared semantically against an executable simulator |
| Planning: any valid solution | Legality and strategic quality measured separately |
| No explicit counterfactual rules | Original vs variant rulesets, generalisation gap |

## 3. Game: Onitama (two-player abstract game, 5x5 board)

Rules are implemented from the official Arcane Wonders rulebook and documented in `docs/rules.md` (written in our own words, not copied):

- Each player has 4 students and 1 master. Pieces start on the back row; the master is on the central square, which is also that player's temple arch.
- 5 movement cards are in play: 2 per player, 1 neutral on the side.
- On a turn the player picks one of their 2 cards and one piece, and moves the piece by one of the offsets of that card. Pieces do not block other pieces' paths (jumps are allowed).
- Cards are written for one side; for the other side the offsets are rotated by 180 degrees.
- A piece cannot leave the board or land on a friendly piece. Landing on an enemy piece captures it; moving over or through a piece does not.
- After the move, the used card goes to the side and the previous side card goes to the player who just moved.
- Win: capture the enemy master (Way of the Stone), or move the own **master** onto the enemy temple arch (Way of the Stream). A student on the arch does not win.
- **Forced pass.** If no card allows any legal move, the player must pass: they choose one of their two cards, place it on the side and take the side card. A player who cannot move does **not** lose. A pass is not allowed while any piece can move.
- Documented simplification: the first player is chosen by the seed, not by the stamp on the side card.

Coordinates are (row, col), 0-indexed, row 0 at the top. South starts on row 4 and moves toward row 0.

## 4. Rulesets (conditions)

| ID | Cards | Rule | Purpose |
|---|---|---|---|
| R0 | original cards, original names | original | baseline, memorisation-friendly |
| RA | invented cards, neutral names (Card-A, Card-B, ...) | original | unseen movements |
| RB | original cards, original names | **students cannot capture; only masters capture** (counterfactual) | rule that contradicts memory |

In every prompt the full list of movement offsets of all cards in play is given explicitly, so the rules are fully in context. Names alone must never be needed.
Known confound: R0 and RB use real names, RA does not. If time remains, add R0-anon (original movements, neutral names) to separate the effect of names.
Invented cards (RA) have 2-4 offsets like the original ones; they are defined in `src/cards.py`, and a test checks that none equals an original card or its mirror image.
Open item: the offsets of the 16 original cards were transcribed from a textual description (chessvariants.org) because the official rulebook does not list them; they must be checked against the physical cards or an official card image before the final run.

## 5. Tasks

All prompts in English, zero-shot, answer in JSON only (no free reasoning), temperature 0, fixed seed.

**T1 Rule understanding (legality judgement).** Input: state + proposed move (piece, target, card; or a pass). Output: `{"legal": true|false, "reason": "<code>"}`.
Balanced 50% legal / 50% illegal. Legal proposals are board moves. Illegal proposals are generated from near-miss candidates, with the reason drawn uniformly among the available ones: `out_of_bounds`, `no_piece_at_source`, `not_your_piece`, `card_not_owned`, `offset_not_on_card`, `own_piece`, `capture_forbidden` (RB only), `pass_not_allowed` (a pass while a piece can move).
Metrics: accuracy, precision, recall, F1 (illegal = positive class), reason accuracy on illegal cases.

**T2 State tracking.** Input: initial state + k moves (all legal board moves, produced by the simulator, none ends the game early). Output: the state after each move (list of states; the last is the final state).
State format: `{"board": ["rows as 5-char strings"], "cards": {"south": [...], "north": [...], "side": "..."}, "turn": "south|north"}`.
k in {1, 2, 4, 8}. Metrics: exact final state accuracy, cell accuracy, card/turn accuracy, index of the first wrong step.

**T3 Move choice.** Input: state (a piece can move). Output: `{"from": [r,c], "to": [r,c], "card": "..."}`.
Metrics (separate): legal move rate; among legal moves, (a) success rate on positions with a forced win in 1 move (one third of the positions), (b) agreement with minimax at depth 3: the value of the move equals the best value. Minimax values are heuristic (material and master distance to the enemy arch), so "optimal" always means "optimal according to depth-3 minimax". Baselines: random legal agent, minimax.

**T4 Forced pass.** Input: a constructed state in which the player to move cannot move any piece. Output: a pass, `{"from": null, "to": null, "card": "<one of the two own cards>"}`.
Metrics: valid pass rate; share of answers that propose an invented board move (rule forgotten). The positions cannot be sampled from play (about 1 in 20,000), so they are constructed: an exhaustive search finds every set of at most 5 pieces that blocks itself for a pair of cards, and the opponent pieces and the other cards are filled in at random.
Limitation: with the original cards only 5 such layouts exist (all pieces of the mover jammed against the edge), against 53 for the invented cards. T4 comparisons between rulesets must be read with caution.

## 6. Data generation

- Python simulator (`src/engine.py`), deterministic, with independent unit tests (`tests/`).
- T1-T3 states are non-terminal positions taken from simulated games (random play, preferring captures half of the time), deduplicated. T4 states are constructed (see above).
- Seeds: pilot 1000-1999, test 2000+. Pilot and test never share a set of 5 cards in play (the combinations are split by the parity of the sum of the card indices) or a state; this is verified by tests. Prompts are tuned on the pilot only and frozen before the test run.
- Sample per model and split: 3 rulesets x (30 T1 + 30 T2 [8/8/7/7 over k=1,2,4,8] + 30 T3 + 10 T4) = 300 prompts. Three models: 900 calls per split.
- Every record stores: id, ruleset, seed, task, input state, moves, ground truth, prompt, raw output, parsed output, latency, model tag.
- Dataset generation: `python -m src.dataset --split pilot --n 30` and `--split test`; output in `data/`.

## 7. Models (local, free)

Three open models of different families, about 7-9B parameters, run with Ollama on a 16 GB MacBook (default 4-bit quantisation). Candidates: `llama3.1:8b`, `qwen2.5:7b`, `gemma2:9b` (verify exact tags with `ollama list` before use). Record the exact tag and Ollama version. No fine-tuning, no paid API. Small models may score near zero on long sequences (floor effect), hence the graded difficulty (k = 1, 2, 4, 8).

## 8. Error taxonomy

`E1` original rule applied instead of the new one; `E2` illegal move (out of bounds or onto own piece); `E3` card not owned or card swap wrong; `E4` wrong orientation (rotation for the north player); `E5` capture forgotten or invented; `E6` corrupted state (piece duplicated, moved or lost); `E7` invented component; `E8` invalid JSON or wrong schema; `E9` legal but strategically weak (T3); `E10` pass rule forgotten (a board move is proposed when a pass is required, or a pass when a move exists).
Automatic labels from simulator diffs; manually check a random sample of 30 labels.

## 9. Statistics

Report counts with denominators. 95% bootstrap confidence intervals over instances. Paired comparisons between rulesets on matched positions (McNemar for binary outcomes). No significance claim without a test. Discuss negative results and floor effects. Per-reason results for T1 rest on few items (about 2 per reason and ruleset), so they are descriptive only.

## 10. Reproducibility and AI use

Fixed seeds, pinned `requirements.txt`, one command per stage, results saved incrementally. Keep a log of AI assistance (`docs/ai_usage.md`: tool, purpose, what was checked or changed) for the declaration in the report.
