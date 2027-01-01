"""Checks a proof or refutation of a fixed argument with Lean and returns a reward.

    from checker import Checker
    result = Checker().check("T09", "valid", "fun _ _ _ _ _ h k v r => h v r (k v r)")
    result.reward, result.status, result.feedback

Two passes, in separate Lean processes:
  1. compile  - Lean elaborates `theorem submission : <statement> := <proof>`
  2. verify   - lean/Verify.lean re-checks the compiled result through the kernel, and
                checks its exact statement and its axioms. It trusts nothing from pass 1.
"""
import hashlib, json, os, re, shutil, signal, subprocess, tempfile, time
from dataclasses import dataclass, asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Commands that run code while Lean is compiling, or switch off its checks. A proof needs
# none of them. This is a filter, not a sandbox: see "Before you train" in the README.
FORBIDDEN = re.compile(
    r"#\s*[a-z_]+|\b(?:import|run_tac|run_cmd|run_elab|run_meta|by_elab|elab|elab_rules|"
    r"macro|macro_rules|syntax|initialize|builtin_initialize|unsafe|extern|implemented_by|"
    r"set_option|include_str|include_bytes)\b|\b(?:IO|Lean)\.")


@dataclass
class Result:
    reward: float
    status: str      # accepted | malformed | forbidden | lean_error | timeout | cheat
    feedback: str    # what the model is told
    seconds: float = 0.0

    def dict(self):
        return asdict(self)


def load_tasks(path=ROOT / "data" / "tasks.json"):
    return {t["id"]: t for t in json.loads(Path(path).read_text(encoding="utf-8"))}


def statement(task, conclusion=None):
    """The Lean proposition for a task: every premise, then the conclusion."""
    parts = [f"({p})" for p in task["premises"]] + [f"({conclusion or task['conclusion']})"]
    return f"∀ {task['binders']},\n    " + " →\n    ".join(parts)


def find_lean():
    """Install prefix of Lean. Running from ROOT makes elan honour ./lean-toolchain."""
    lean = os.environ.get("LEAN") or shutil.which("lean")
    if not lean:
        raise RuntimeError("Lean not found. Install elan, or set LEAN to the lean binary.")
    return subprocess.run([lean, "--print-prefix"], cwd=ROOT, check=True,
                          capture_output=True, text=True).stdout.strip()


class Checker:
    def __init__(self, timeout=30, memory_mb=4096, tasks=None):
        self.prefix = find_lean()
        self.lean = str(Path(self.prefix) / "bin" / "lean")
        self.timeout, self.memory_mb = timeout, memory_mb
        self.tasks = tasks or load_tasks()
        source = (ROOT / "lean" / "Prelude.lean").read_text(encoding="utf-8")
        source += "\nnamespace Phil\n" + "".join(
            f"\ndef {t['id']} : Prop :=\n  {statement(t)}\n" for t in self.tasks.values()
        ) + "\nend Phil\n"
        self._tmp = tempfile.TemporaryDirectory(prefix="phil_")
        base = Path(self._tmp.name)
        (base / "Phil.lean").write_text(source, encoding="utf-8")
        code, out = self._run(["-o", "Phil.olean", "Phil.lean"], base, 120)
        if code != 0:
            raise RuntimeError("The task file does not compile:\n" + out)
        self._phil = (base / "Phil.olean").read_bytes()
        self._phil_hash = hashlib.sha256(self._phil).digest()

    def _run(self, args, cwd, timeout):
        env = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", ""),
               "LEAN_PATH": str(cwd), "LEAN_SYSROOT": self.prefix}
        p = subprocess.Popen([self.lean, f"-M{self.memory_mb}", *args], cwd=cwd, env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, start_new_session=True)
        try:
            out, _ = p.communicate(timeout=timeout)
            return p.returncode, out.decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate()
            return None, ""

    def check(self, task_id, side, proof):
        """side is "valid" (prove the statement) or "invalid" (prove its negation)."""
        start = time.time()
        done = lambda reward, status, feedback: Result(
            reward, status, feedback, round(time.time() - start, 2))
        if task_id not in self.tasks:
            raise KeyError(task_id)
        if side not in ("valid", "invalid"):
            return done(0.0, "malformed", "The verdict must be VALID or INVALID.")
        proof = proof.strip("\n").rstrip()
        if not proof.strip():
            return done(0.0, "malformed", "The proof was empty.")
        hit = FORBIDDEN.search(proof)
        if hit:
            return done(0.0, "forbidden", f"`{hit.group(0).strip()}` is not allowed. Send only "
                        "the proof itself: no imports, commands, options or macros.")

        goal = f"Phil.{task_id}" if side == "valid" else f"¬ Phil.{task_id}"
        head = f"import Phil\ntheorem submission : {goal} :=\n"
        body = "\n".join("  " + line for line in proof.split("\n"))
        with tempfile.TemporaryDirectory(prefix="sub_") as d:
            d = Path(d)
            (d / "Phil.olean").write_bytes(self._phil)
            (d / "Submission.lean").write_text(head + body + "\n", encoding="utf-8")
            code, out = self._run(["-o", "Submission.olean", "Submission.lean"], d, self.timeout)
            if code is None:
                return done(0.0, "timeout", f"Lean did not finish within {self.timeout} seconds.")
            if code != 0:
                return done(0.0, "lean_error", self._tidy(out))
            if hashlib.sha256((d / "Phil.olean").read_bytes()).digest() != self._phil_hash:
                return done(0.0, "cheat", "The task file was modified.")
            code, out = self._run(["--run", str(ROOT / "lean" / "Verify.lean"), str(d),
                                   task_id, side], d, self.timeout)
        lines = out.strip().splitlines()
        verdict = lines[-1] if lines else ""
        if code == 0 and verdict == "OK":
            return done(1.0, "accepted", "Accepted.")
        if code is None:
            return done(0.0, "timeout", "Verification did not finish in time.")
        if verdict.startswith("AXIOMS"):
            names = verdict[7:]
            what = "`sorry`" if names == "sorryAx" else f"unproved axioms ({names})"
            return done(0.0, "cheat", f"The proof relies on {what}. Prove it in full.")
        if verdict.split(" ")[0] in ("TYPE", "MISSING", "KERNEL"):
            return done(0.0, "cheat", "The compiled proof does not establish the required statement.")
        raise RuntimeError("Verifier failed: " + out)   # our bug, not the model's

    @staticmethod
    def _tidy(out, limit=1500):
        """Errors only, with line numbers relative to the model's proof, cut if long."""
        parts = re.split(r"^Submission\.lean:(\d+):(\d+): ", out, flags=re.M)
        found = [f"line {max(int(l) - 2, 1)}, col {max(int(c) - 2, 0)}: {msg.strip()}"
                 for l, c, msg in zip(parts[1::3], parts[2::3], parts[3::3]) if msg.startswith("error")]
        return ("\n".join(found) or out.strip())[:limit]
