# Philosophical argument environment

A model gets an argument in English plus its fixed Lean 4 statement. It says VALID or INVALID and proves it: the statement itself, or its negation. Lean checks the proof. Reward is 1 if accepted, otherwise 0, with up to 4 attempts per episode.

## Setup

1. Install Lean through [elan](https://github.com/leanprover/elan). `lean-toolchain` pins version 4.24.0, and elan fetches it on first use. Mathlib is not needed.
2. Python 3.10 or later. There are no Python packages to install.
3. Run `python tests/test_checker.py`. Every test should pass, in about a minute.

## Difficulty test

```
OLLAMA_CONTEXT_LENGTH=32768 ollama serve     # the default context can cut long replies short
ollama pull qwen3.5:9b
python baseline.py --model qwen3.5:9b --samples 1
```

Any OpenAI-compatible server works: pass `--url`, and put the key in `API_KEY`. Results are saved after every episode in `results/`, and rerunning the command carries on where it stopped.

## Files

| File | Purpose |
|---|---|
| `data/tasks.json` | The 10 tasks: prose, premises, conclusion |
| `lean/Prelude.lean` | `Box`, `Dia`, `S4`, `S5` |
| `checker.py` | Compiles a submission, then has it verified, and returns the reward |
| `lean/Verify.lean` | Second pass: kernel re-check, exact statement, allowed axioms |
| `env.py` | Prompt, reply parsing, multi-attempt episode |
| `baseline.py` | Difficulty test against an existing model |
| `tests/reference.py` | Answer key. Never show this to the model |

## Tasks

| Topic | Valid | Invalid | What changes |
|---|---|---|---|
| Divine foreknowledge | T09 | T01 | Whether the foreknowledge is itself necessary |
| Identity | T02 | T07 | Whether both terms are rigid, or one is a description |
| Modal ontological argument | T06 | T03 | S5 or S4 |
| Knowability (Fitch) | T04 | T10 | Knowledge or belief |
| Consequence argument | T08 | T05 | Whether past and laws are fixed jointly or separately |

VALID means the conclusion follows from the premises as formalised, not that it is true. The formalisations were written by an AI. Have someone who knows modal logic read them before you publish results.

## Adding a task

Add an entry to `data/tasks.json`. In `tests/reference.py`, add a solution to `REFERENCE` and a proof to `CONSISTENT` that the premises can all be true together. Then update the count in `test_half_are_valid` and run the tests.

## Before you train

- **Sandbox it.** `checker.py` blocks commands that run code during compilation, but that is a word filter. Run it in a container with no network and no access to `tests/reference.py`.
- **Keep test tasks separate.** Hold out whole topics, not single tasks, because the two halves of a pair are nearly identical.
- **Ten tasks are for checking the pipeline.** They are far too few to train on.
