# Philosophical argument environment

An RL environment. A model gets a philosophical argument in English plus its fixed Lean 4 statement, says VALID or INVALID, and proves it (the statement or its negation). Lean checks the proof. Reward is 1 if accepted, else 0, with up to 4 attempts per episode. README.md describes the files and the tasks.

## Commands

- Tests: `python3 tests/test_checker.py` (all 27 must pass; about a minute)
- Model server, in its own terminal: `OLLAMA_CONTEXT_LENGTH=32768 ollama serve` (quit the Ollama menu bar app first)
- Difficulty test: `caffeinate -i python3 baseline.py --model qwen3.5:9b --samples 1`
- Two tasks only: add `--tasks T09,T01`

The difficulty test can take hours on this Mac (M4 Air, 16 GB). Ask before starting a full run.

## State on 1 January 2027

- All 27 tests pass. The code is in a private GitHub repo, `anirudh-2006/philenv`.
- First full run on the current prompt (qwen3.5:9b, 1 episode per task, 4 for T01), in `results/`: valid tasks solved in 4 of 5 episodes (T02, T06, T08, T09; not T04), invalid tasks in 0 of 8 (T01, T03, T05, T07, T10).
- The first verdict was right in 12 of 13 episodes. T04 was called INVALID on all 4 attempts.
- Main problem: refutations. Correct countermodels appeared in T01, T03 and T07 but never became an accepted proof.
- Older results came from earlier prompts and are not comparable: `~/philenv_v1/results` and the two `results_2026-12-29_*` folders.
- Next: make some invalid tasks solvable, for example with easier countermodel tasks, then retest with more samples.
- Not ready for training. Still needed: the formalisation review, many more tasks with whole topics held out, a container for the checker, and a trainer with a GPU.

## Decisions

- The task is proving or refuting fixed arguments, not translating English into Lean and not finding hidden premises.
- Tasks come in near-identical pairs, one valid and one invalid, so topic alone gives nothing away.
- Reward is plain 0/1. Add partial credit only if models almost never succeed, and then only for progress Lean can check, such as fixed intermediate lemmas.
- Modal logic first. Core Lean only, no Mathlib.
- If a model solves nearly all tasks or none, change the tasks before training.

## Rules

- Never put anything from `tests/reference.py` in a prompt, in feedback to the model, or in training data.
- Do not loosen `checker.py` or `lean/Verify.lean` to make a submission pass. Any change to them needs a test showing that cheats still score 0.
- If the prompt, parser, feedback or tasks change, move the old `results/` aside first. `baseline.py` skips finished episodes, so old and new results would mix.
- When a model fails, read its replies in `results/*.jsonl` before blaming the model. The environment may be at fault.
- Report sample sizes. One or two episodes prove nothing.

## Open issues

- Nobody who knows modal logic has checked the formalisations yet. T05 and T08 (the consequence argument) need it most.
- The checker filters words; it is not a sandbox. Run it in a container before training.
- Prove-or-refute with Lean feedback is not new: Mistral trained Leanstral 1.5 that way. The new part would have to be the philosophical pairs and whether training on them carries over to other reasoning.

## Working with Anirudh

- Be direct and brief.
- When correcting code he wrote, list the errors and let him fix them.
- He tracks projects in Notion under "Context Hub". If Notion is connected, read this project's page there first, and add a dated log line when something is decided or finished.
