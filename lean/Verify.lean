import Lean
open Lean

/-!
Trusted second pass. Usage: lean --run Verify.lean <build dir> <task const> <valid|invalid>

Reads the compiled submission as data, sends every declaration in it through the kernel
again on top of the trusted `Phil` module, then checks that `submission` has exactly the
expected type and uses only the standard axioms. Runs none of the submission's code.
Prints one line: OK | TYPE | AXIOMS <names> | MISSING | KERNEL <msg>.
-/

def allowed : List Name := [``propext, ``Classical.choice, ``Quot.sound]

/-- One word saying whether the compiled submission proves the task. -/
def verdict (dir task side : String) : IO String := do
  initSearchPath (← findSysroot) [dir]
  let base ← importModules #[{ module := `Phil }] {} (trustLevel := 0)
  let (data, _) ← readModuleData (System.FilePath.mk dir / "Submission.olean")
  let mut consts : Std.HashMap Name ConstantInfo := {}
  for n in data.constNames, c in data.constants do
    if base.contains n then return s!"KERNEL redeclares {n}"
    consts := consts.insert n c
  let checked ← (base.replay consts).toBaseIO
  match checked with
  | .error e => return s!"KERNEL {(toString e).replace "\n" " "}"
  | .ok env =>
    let some c := env.find? `submission | return "MISSING"
    let stmt := mkConst (`Phil ++ task.toName)
    let expected := if side == "valid" then stmt else mkApp (mkConst ``Not) stmt
    unless c.type == expected do return "TYPE"
    let (_, s) := ((CollectAxioms.collect `submission).run env).run {}
    let bad := s.axioms.filter (!allowed.contains ·)
    if bad.isEmpty then return "OK"
    return s!"AXIOMS {", ".intercalate (bad.toList.map toString)}"

def main (args : List String) : IO UInt32 := do
  match args with
  | [dir, task, side] => IO.println (← verdict dir task side); return 0
  | _ => IO.eprintln "bad arguments"; return 2
