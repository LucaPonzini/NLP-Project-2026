# Rules, States and Moves: small open LLMs on Onitama

NLP exam project, Track 7 (*Rules, States and Moves: LLMs and Board Games*), A.Y. 2026/27.
Reference paper: Gui et al., *LogicGame: Benchmarking Rule-Based Reasoning Abilities of Large Language Models*, Findings of ACL 2025.

We test whether small open-weight LLMs (8-14B, run locally with Ollama, no paid services) can apply the rules of
**Onitama** described in natural language, track the state over several moves and choose moves, under three rulesets:

| Ruleset | Cards | Rules |
|---|---|---|
| R0 | the 16 original cards | original rules |
| RA | 16 invented cards with neutral names (`Card-A`..`Card-P`) | original rules |
| RB | the 16 original cards | counterfactual: only masters can capture |

Four tasks, all scored against a deterministic simulator (the ground truth):
T1 legality judgement, T2 state tracking after k = 1, 2, 4, 8 moves, T3 move choice (scored against depth-3 minimax),
T4 forced pass. The report is in `report.pdf`; the source is in `paper/report.tex`.

## Repository layout

| Path | Content |
|---|---|
| `src/cards.py`, `rules.py` | the cards and the three rulesets |
| `src/game.py`, `engine.py` | state, moves, legality checks, simulator (ground truth) |
| `src/agents.py` | minimax reference agent and random baselines |
| `src/dataset.py` | seeded dataset generator for T1-T4 (`data/pilot.jsonl`, `data/test.jsonl`) |
| `src/prompts.py`, `parsing.py`, `llm.py`, `run.py` | prompts, strict JSON parsing, Ollama client, resumable runner |
| `src/evaluate.py` | scoring and error taxonomy E1-E11 |
| `src/analysis.py`, `e2_breakdown.py`, `manual_check.py` | tables, figures, illegal-move breakdown, sheet for the manual label check |
| `tests/` | unit tests (`python -m pytest`) |
| `data/` | generated datasets (reproducible from the seeds) |
| `results/` | raw answers (`*.jsonl`), scores, tables and figures of the final test run |
| `results_v2/` | pilot rerun of T2 after the prompt clarification |
| `docs/` | `protocol.md` (experimental protocol), `rules.md` (rules used), `ai_usage.md` (AI use log) |

## Reproduce from a clean clone

Requirements: Python 3.10+ and, to query models, [Ollama](https://ollama.com) running locally.
Tested on a 16 GB MacBook.

```bash
git clone https://github.com/LucaPonzini/NLP-Project-2026.git
cd NLP-Project-2026
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install matplotlib          # only for src.analysis (figures)
python -m pytest -q             # all tests must pass
```

The ground truth and the datasets need no model:

```bash
python -m src.dataset --split test --n 50     # writes data/test.jsonl (480 items)
```

### Run the models (needs Ollama; about 4 hours in total for the four runs below)

```bash
ollama pull llama3.1:8b
ollama pull gemma2:9b
ollama pull qwen2.5:14b

python -m src.run --split test --model llama3.1:8b  --repr grid
python -m src.run --split test --model gemma2:9b    --repr grid
python -m src.run --split test --model qwen2.5:14b  --repr grid
python -m src.run --split test --model llama3.1:8b  --repr json
```

Decoding is greedy (temperature 0, seed 0, JSON mode, context 4096). Every answer is saved as soon as it arrives;
if a run is interrupted, launch the same command again and it resumes where it stopped.
Use `--dry-run` to see what would be asked without calling a model.

### Score and analyse

```bash
python -m src.evaluate --split test --results results/test_*.jsonl --out results/scored_test.jsonl
python -m src.analysis --scored results/scored_test.jsonl --raw results/test_*.jsonl --out results/analysis
python -m src.e2_breakdown --split test --results results/test_*.jsonl
python -m src.manual_check --split test --scored results/scored_test.jsonl --results results/test_*.jsonl
```

The evaluation does not call any model, so it can be repeated on the stored answers
(`results/test_*.jsonl`) to check the numbers in the report without Ollama.

## Notes and limitations

- The 16 original cards were checked against two independent open-source implementations; not against physical cards.
- One greedy run per model: no variance across seeds; small local models only; see the Limitations section of the report.
- Prompts were tuned on the pilot split (disjoint card sets) and frozen before the test run.
