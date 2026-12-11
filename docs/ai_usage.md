# AI usage log

This file records how AI tools were used in this project. It is written for transparency; the student is
responsible for all content and can explain every part of it.

## Tools

| Tool | Used for |
|---|---|
| ChatGPT | At the very beginning: explaining the assignment (Track 7) and how to start. |
| Claude (Anthropic), through Claude Code / the Claude app | Everything below. |

## What the assistant did

- **Design.** Discussed the choice of game (Onitama), the three rulesets (R0, RA, RB), the four tasks, the
  metrics, the error taxonomy and the experimental protocol (`docs/protocol.md`).
- **Code.** Wrote the first versions of the simulator, card definitions, dataset generator, minimax reference
  agent, prompts, strict JSON parser, Ollama client and resumable runner, the evaluation and analysis scripts,
  and the unit tests (98 tests at the time of the final run).
- **Rules.** The pass rule and other details were corrected after the student read the official rulebook.
  The 16 original cards were verified by the assistant against two open-source implementations of the game.
- **Analysis.** Computed the tables and figures from the stored results, found the reasons behind the illegal
  moves, and drafted the report (`paper/report.tex`) and the README.
- **Error-label check.** Went through the 30 sampled cases of `results/analysis/manual_check.md` and filled in
  an assessment for each (29 labels judged correct, 1 spurious E5).

## What the student did

- Read the official Onitama rulebook to understand the game, and decided the direction of the project.
- Set up the repository and the local environment, installed Ollama and the models, and ran all experiments
  (pilot and test) on a personal laptop, following the instructions prepared with the assistant.
- Re-checked the results and re-checked all 30 sampled error labels (see the report, Section 4): confirmed
  29 correct and 1 spurious E5; four first disagreements were resolved on review.
- Reads and revises the report before submission; will present and discuss the project.

## Limits of the AI-generated parts

- AI-written code was tested (unit tests, oracle answers scoring 100%, an independent validator) but
  could still contain mistakes; the main limitations are listed in the report.
- Statements about the models' behaviour come from the stored results and can be recomputed with
  `python -m src.evaluate` and `python -m src.analysis`.
