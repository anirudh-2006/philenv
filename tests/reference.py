"""Answer key. Keep this away from the model: never put it in a prompt or the training data.

Each entry is (correct verdict, a proof Lean accepts). `CONSISTENT` proves that the task's
premises can all be true together, so no argument is valid merely because its premises clash.
"""

REFERENCE = {
    "T01": ("invalid", """by
  intro h
  have : false = true := h Bool (fun _ _ => True) (· = true) (· = true) true
    (fun _ _ k => k) rfl false trivial
  cases this"""),
    "T02": ("valid", """by
  intro W Obj R hes pho w _ rh rp e v _
  exact (rh v w).trans (e.trans (rp w v))"""),
    "T03": ("invalid", """by
  intro h
  have : true = false := h Bool (fun a b => a = true ∨ b = false) (· = false) true
    ⟨fun w => by cases w <;> simp, by intro u v w; cases u <;> cases v <;> cases w <;> simp⟩
    ⟨false, Or.inr rfl, fun v r => by cases v <;> simp_all⟩
  cases this"""),
    "T04": ("valid", """by
  intro W R K w fact dist know p hp
  apply Classical.byContradiction
  intro hn
  obtain ⟨v, _, hk⟩ := know (fun u => p u ∧ ¬ K p u) ⟨hp, hn⟩
  have ⟨h1, h2⟩ := dist p (fun u => ¬ K p u) v hk
  exact fact _ v h2 h1"""),
    # Worlds: 0 = actual, 1 = the past holds but not the laws, 2 = the reverse.
    # A proposition is fixed when it follows from the past alone or from the laws alone.
    "T05": ("invalid", """by
  intro h
  let past : Fin 3 → Prop := fun v => v ≠ 2
  let laws : Fin 3 → Prop := fun v => v ≠ 1
  have := h (Fin 3) (fun _ _ => True)
    (fun p _ => (∀ v, past v → p v) ∨ (∀ v, laws v → p v)) past laws (· = 0) 0
    ⟨fun _ => trivial, fun _ => trivial, fun _ _ => trivial⟩
    (fun p hp => hp.elim (fun k => k 0 (by simp [past])) (fun k => k 0 (by simp [laws])))
    (fun p q hp hpq => hp.imp (fun k v x => hpq v trivial (k v x)) (fun k v x => hpq v trivial (k v x)))
    (Or.inl fun _ x => x) (Or.inr fun _ x => x)
    (by intro v _ ⟨a, b⟩; revert v; simp only [past, laws]; decide)
  rcases this with k | k
  · exact absurd (k 1 (by simp [past])) (by decide)
  · exact absurd (k 2 (by simp [laws])) (by decide)"""),
    "T06": ("valid", """by
  intro W R G w s5 ⟨v, r, hv⟩
  exact hv w (s5.symm r)"""),
    "T07": ("invalid", """by
  intro h
  have : true = false := h Bool Bool (fun _ _ => True) (fun _ => true) (fun v => v) true
    ⟨fun _ => trivial, fun _ => trivial, fun _ _ => trivial⟩ (fun _ _ => rfl) rfl false trivial
  cases this"""),
    "T08": ("valid", """by
  intro W R Fixed P L A w _ _ closed hPL ent
  exact closed _ _ hPL ent"""),
    "T09": ("valid", "fun _ _ _ _ _ h k v r => h v r (k v r)"),
    "T10": ("invalid", """by
  intro h
  have : true = false := h Bool (fun _ _ => True) (fun _ v => v = false) true
    (fun _ _ _ b => ⟨b, b⟩) (fun _ _ => ⟨false, trivial, rfl⟩) (fun _ => True) trivial
  cases this"""),
}

_S5 = "⟨fun _ => trivial, fun _ => trivial, fun _ _ => trivial⟩"
_ALL, _T = "(fun _ _ => True)", "(fun _ => True)"
CONSISTENT = {
    "T01": f"fun h => h Unit {_ALL} {_T} {_T} () (fun _ _ x => x) trivial",
    "T02": f"fun h => h Unit Unit {_ALL} id id () {_S5} (fun _ _ => rfl) (fun _ _ => rfl) rfl",
    "T03": f"fun h => h Unit {_ALL} {_T} () ⟨fun _ => trivial, fun _ _ => trivial⟩ ⟨(), trivial, fun _ _ => trivial⟩",
    "T04": f"fun h => h Unit {_ALL} (fun p v => p v) () (fun _ _ x => x) (fun _ _ _ x => x) (fun _ x => ⟨(), trivial, x⟩)",
    "T05": f"fun h => h Unit {_ALL} (fun p v => p v) {_T} {_T} {_T} () {_S5} (fun _ x => x) (fun _ _ x k => k () trivial x) trivial trivial (fun _ _ _ => trivial)",
    "T06": f"fun h => h Unit {_ALL} {_T} () {_S5} ⟨(), trivial, fun _ _ => trivial⟩",
    "T07": f"fun h => h Unit Unit {_ALL} id id () {_S5} (fun _ _ => rfl) rfl",
    "T08": f"fun h => h Unit {_ALL} (fun p v => p v) {_T} {_T} {_T} () {_S5} (fun _ x => x) (fun _ _ x k => k () trivial x) ⟨trivial, trivial⟩ (fun _ _ _ => trivial)",
    "T09": f"fun h => h Unit {_ALL} {_T} {_T} () (fun _ _ x => x) (fun _ _ => trivial)",
    "T10": f"fun h => h Unit {_ALL} (fun p v => p v) () (fun _ _ _ x => x) (fun _ x => ⟨(), trivial, x⟩)",
}
