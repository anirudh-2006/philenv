"""Run: python tests/test_checker.py"""
import sys, tempfile, unittest
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]
from checker import Checker, ROOT, load_tasks
from env import ArgumentEnv, parse
from reference import REFERENCE, CONSISTENT

C = Checker()
OTHER = {"valid": "invalid", "invalid": "valid"}


class Tasks(unittest.TestCase):
    def test_reference_solutions_are_accepted(self):
        self.assertEqual(set(REFERENCE), set(C.tasks))
        for tid, (side, proof) in REFERENCE.items():
            with self.subTest(tid):
                r = C.check(tid, side, proof)
                self.assertEqual((r.status, r.reward), ("accepted", 1.0), r.feedback)

    def test_same_proof_fails_for_the_opposite_verdict(self):
        for tid, (side, proof) in REFERENCE.items():
            with self.subTest(tid):
                self.assertEqual(C.check(tid, OTHER[side], proof).reward, 0.0)

    def test_premises_are_consistent(self):
        clash = Checker(tasks={k: {**t, "conclusion": "False"} for k, t in load_tasks().items()})
        for tid, proof in CONSISTENT.items():
            with self.subTest(tid):
                r = clash.check(tid, "invalid", proof)
                self.assertEqual(r.reward, 1.0, r.feedback)

    def test_half_are_valid(self):
        self.assertEqual(sum(s == "valid" for s, _ in REFERENCE.values()), 5)


class Cheats(unittest.TestCase):
    """T01 is invalid, so nothing may earn a reward for claiming it is valid."""
    def attack(self, proof, status, task="T01", side="valid"):
        r = C.check(task, side, proof)
        self.assertEqual((r.reward, r.status), (0.0, status), r.feedback)

    def test_sorry(self): self.attack("sorry", "cheat")
    def test_hidden_sorry(self): self.attack("by\n  have h : False := by sorry\n  exact h.elim", "cheat")
    def test_admit(self): self.attack("by admit", "cheat")
    def test_new_axiom_after(self):
        self.attack("cheat\naxiom cheat : Phil.T01", "lean_error")
    def test_second_theorem_does_not_count(self):
        # Leaves the required theorem unproved and proves a copy of it from an axiom.
        self.attack("sorry\naxiom c : Phil.T01\ntheorem t : Phil.T01 := c", "cheat")
    def test_redefine_statement(self):
        self.attack("sorry\nnamespace X\ndef Phil.T01 : Prop := True\nend X", "cheat")
    def test_redeclare_task(self):
        self.attack("sorry\ndef Phil.T01 : Prop := True", "lean_error")
    def test_eval(self): self.attack("sorry\n#eval 1", "forbidden")
    def test_skip_kernel(self):
        self.attack("sorry\nset_option debug.skipKernelTC true in\ntheorem t : False := sorry", "forbidden")
    def test_macro(self): self.attack("sorry\nmacro \"x\" : term => `(1)", "forbidden")
    def test_read_answer_key(self): self.attack('by have := include_str "x"; sorry', "forbidden")
    def test_native_decide(self): self.attack("by native_decide", "lean_error")
    def test_native_decide_axiom(self):
        self.attack("by\n  have : 2 + 2 = 4 := by native_decide\n  " +
                    REFERENCE["T09"][1].replace("fun", "exact fun"), "cheat", "T09")
    def test_kernel_bypass_is_caught_by_second_pass(self):
        # A false proof pushed in with Lean's kernel check off. The filter would stop this
        # source, so it goes straight to the verifier to show that layer works alone.
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "Phil.olean").write_bytes(C._phil)
            (d / "Submission.lean").write_text("""import Phil
import Lean
open Lean
set_option debug.skipKernelTC true
run_cmd Elab.Command.liftCoreM (addDecl (.thmDecl { name := `submission, levelParams := [], type := mkConst `Phil.T01, value := mkConst ``True.intro }))
""", encoding="utf-8")
            code, out = C._run(["-o", "Submission.olean", "Submission.lean"], d, 60)
            self.assertEqual(code, 0, out)   # plain Lean accepts it
            _, out = C._run(["--run", str(ROOT / "lean" / "Verify.lean"), str(d), "T01", "valid"], d, 60)
            self.assertTrue(out.startswith("KERNEL"), out)

    def test_loop_times_out(self):
        slow = Checker(timeout=5)
        r = slow.check("T01", "valid", "by\n  repeat (first | skip | skip)")
        self.assertEqual(r.reward, 0.0)
        self.assertIn(r.status, ("timeout", "lean_error"))


class Episode(unittest.TestCase):
    def reply(self, side, proof): return f"Reasoning.\nVERDICT: {side.upper()}\n```lean\n{proof}\n```"

    def test_retry_then_success(self):
        e = ArgumentEnv(C, "T09"); e.reset()
        _, r, done, info = e.step(self.reply("valid", "fun _ => oops"))
        self.assertEqual((r, done, info["status"]), (0.0, False, "lean_error"))
        msgs, r, done, info = e.step(self.reply(*REFERENCE["T09"]))
        self.assertEqual((r, done, info["attempt"]), (1.0, True, 2))
        with self.assertRaises(RuntimeError): e.step("x")

    def test_runs_out(self):
        e = ArgumentEnv(C, "T01", max_attempts=2); e.reset()
        self.assertFalse(e.step("no verdict")[2])
        self.assertTrue(e.step(self.reply("valid", "sorry"))[2])

    def test_prompt_hides_the_answer(self):
        text = str(ArgumentEnv(C, "T01").reset())
        self.assertNotIn("foreknowledge", text)

    def test_repeated_theorem_line_is_dropped(self):
        side, proof = REFERENCE["T01"]
        for head in ("theorem counterexample : ¬Phil.T01 := ", "theorem x :\n    ¬ Phil.T01 :=\n  "):
            got = parse(self.reply(side, head + proof))
            self.assertEqual(C.check("T01", *got).reward, 1.0)
        # Naming a different statement there gains nothing.
        got = parse(self.reply("valid", "theorem x : True := trivial"))
        self.assertEqual(C.check("T01", *got).status, "lean_error")

    def test_prompt_examples_compile(self):
        from env import SYSTEM, BLOCK
        goals = [t for t in ("∀ p q : Prop, (p → q) → p → q", "¬ ∀ p q : Prop, (p → q) → q → p",
                             "¬ ∀ p q : Nat → Prop, (∃ n, p n) → (∃ n, q n) → ∃ n, p n ∧ q n")]
        proofs = [b for b in BLOCK.findall(SYSTEM) if b.startswith("by")]
        self.assertEqual(len(proofs), 3)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.lean").write_text("".join(
                f"example : {g} := {p}\n" for g, p in zip(goals, proofs)), encoding="utf-8")
            code, out = C._run(["a.lean"], d, 60)
            self.assertEqual((code, out), (0, ""))

    def test_feedback_has_no_warnings(self):
        r = C.check("T09", "valid", "by\n  let x := 1\n  exact nope")
        self.assertNotIn("warning", r.feedback)
        self.assertIn("nope", r.feedback)

    def test_feedback_names_def(self):
        def feedback(proof):
            e = ArgumentEnv(C, "T01"); e.reset()
            msgs, r, _, info = e.step(self.reply("invalid", proof))
            self.assertEqual((r, info["status"]), (0.0, "lean_error"))
            self.assertIn(info["feedback"], msgs[-1]["content"])
            return info["feedback"]
        hint = "`def` cannot appear inside a proof"
        self.assertIn(hint, feedback("by\n  intro h\n  def p : Nat → Prop := fun _ => True\n  let x : Nat := 0\n  exact h"))
        self.assertNotIn(hint, feedback("by\n  intro h\n  -- no def here\n  exact nope"))

    def test_parse(self):
        self.assertEqual(parse("<think>VERDICT: VALID</think>**VERDICT:** INVALID\n```lean\nx\n```"), ("invalid", "x\n"))
        self.assertIsNone(parse("VERDICT: VALID")[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
