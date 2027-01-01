"""Multi-attempt episode around the checker.

    env = ArgumentEnv(checker, "T01")
    messages = env.reset()
    messages, reward, done, info = env.step(model_reply)
"""
import re
from checker import ROOT, statement

PRELUDE = (ROOT / "lean" / "Prelude.lean").read_text(encoding="utf-8").strip()

SYSTEM = f"""You judge philosophical arguments in Lean 4.

You get an argument in English and its fixed formalisation, a Lean proposition. Decide whether the argument is valid, then prove your answer:
- VALID: prove the proposition.
- INVALID: prove its negation (`¬` in front of it), usually by building a small countermodel.

These definitions are available:
```lean
{PRELUDE}
```

Rules:
- Only core Lean 4 is available. Mathlib is not, so tactics such as `push_neg`, `use`, `aesop` and `tauto` do not exist.
- Send only the proof: a term, or a block starting with `by`. Do not write a `theorem` line; the environment adds it.
- `def` cannot appear inside a proof. Pass functions directly, or name them with `let` and give the type, as in Example 3. Without the type Lean often rejects the `let`.
- No `sorry`, axioms, imports, options or `#` commands.

End your reply with the verdict and one Lean block, exactly as in these three examples.

Example 1, for `∀ p q : Prop, (p → q) → p → q`:
VERDICT: VALID
```lean
by
  intro p q h hp
  exact h hp
```

Example 2, for `∀ p q : Prop, (p → q) → q → p`:
VERDICT: INVALID
```lean
by
  intro h
  exact h False True (fun _ => trivial) trivial
```

Example 3, for `∀ p q : Nat → Prop, (∃ n, p n) → (∃ n, q n) → ∃ n, p n ∧ q n`:
VERDICT: INVALID
```lean
by
  intro h
  let p : Nat → Prop := fun n => n = 0
  let q : Nat → Prop := fun n => n = 1
  have ⟨n, hp, hq⟩ := h p q ⟨0, rfl⟩ ⟨1, rfl⟩
  exact absurd (hp.symm.trans hq) (by decide)
```"""

VERDICT = re.compile(r"VERDICT:\W*(VALID|INVALID)\b", re.I)
HEADER = re.compile(r"\s*(?:theorem|lemma|example)\b.*?:=\s*", re.S)
BLOCK = re.compile(r"```(?:lean4?)?[ \t]*\n(.*?)```", re.S)

DEF = re.compile(r"^\s*def\b", re.M)
DEF_HINT = ("`def` cannot appear inside a proof: Lean ends the proof there, so errors about later lines may "
            "be misleading. Use `let` with a type instead, e.g. `let p : Nat → Prop := fun n => n = 0`.")


def parse(reply):
    """(side, proof) from the model's reply, or (None, reason)."""
    reply = reply.split("</think>")[-1]
    verdicts, blocks = VERDICT.findall(reply), BLOCK.findall(reply)
    if not verdicts:
        return None, "Missing the line `VERDICT: VALID` or `VERDICT: INVALID`."
    if not blocks:
        return None, "Missing the ```lean code block with the proof."
    # Models often repeat the theorem line. Dropping it is safe: the checker supplies the
    # statement itself, so nothing written there can change what has to be proved.
    return verdicts[-1].lower(), HEADER.sub("", blocks[-1], count=1) if HEADER.match(blocks[-1]) else blocks[-1]


class ArgumentEnv:
    def __init__(self, checker, task_id, max_attempts=4):
        self.checker, self.task_id, self.max_attempts = checker, task_id, max_attempts

    def reset(self):
        task = self.checker.tasks[self.task_id]
        self.attempt, self.done = 0, False
        self.messages = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Argument: {task['prose']}\n\n```lean\ndef Phil.{task['id']} : Prop :=\n"
                                        f"  {statement(task)}\n```"}]
        return self.messages

    def step(self, reply):
        if self.done:
            raise RuntimeError("Episode is over; call reset().")
        self.attempt += 1
        side, proof = parse(reply)
        if side is None:
            info = {"status": "malformed", "feedback": proof, "side": None, "reward": 0.0, "seconds": 0.0}
        else:
            info = {**self.checker.check(self.task_id, side, proof).dict(), "side": side}
            # Lean never names `def` as the problem; it complains about the lines around it.
            if info["status"] == "lean_error" and DEF.search(proof):
                info["feedback"] = DEF_HINT + "\n" + info["feedback"]
        info["attempt"] = self.attempt
        self.done = info["reward"] == 1.0 or self.attempt >= self.max_attempts
        self.messages.append({"role": "assistant", "content": reply.split("</think>")[-1].strip()})
        if not self.done:
            left = self.max_attempts - self.attempt
            self.messages.append({"role": "user", "content":
                f"Not accepted.\n{info['feedback']}\n\nYou may change your verdict. Attempts left: {left}."})
        return self.messages, info["reward"], self.done, info
