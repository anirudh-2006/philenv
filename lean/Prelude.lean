/-- `Box R p` at world `w`: `p` holds at every world accessible from `w`. -/
def Box {W : Type} (R : W → W → Prop) (p : W → Prop) : W → Prop :=
  fun w => ∀ v, R w v → p v

/-- `Dia R p` at world `w`: `p` holds at some world accessible from `w`. -/
def Dia {W : Type} (R : W → W → Prop) (p : W → Prop) : W → Prop :=
  fun w => ∃ v, R w v ∧ p v

/-- S4: accessibility is reflexive and transitive. -/
structure S4 {W : Type} (R : W → W → Prop) : Prop where
  refl  : ∀ w, R w w
  trans : ∀ {u v w}, R u v → R v w → R u w

/-- S5: accessibility is an equivalence relation. -/
structure S5 {W : Type} (R : W → W → Prop) : Prop where
  refl  : ∀ w, R w w
  symm  : ∀ {u v}, R u v → R v u
  trans : ∀ {u v w}, R u v → R v w → R u w
