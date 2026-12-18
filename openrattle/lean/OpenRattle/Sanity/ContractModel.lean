import OpenRattle.Statements.ContractModel

/-!
# Sanity Theorems for the Contract Model (`Sanity/ContractModel.lean`)

Complete constructive sanity proofs validating the trusted definitions in
`OpenRattle/Statements/ContractModel.lean`. Every theorem here is audited by
`scripts/PrintAxioms.lean`.

Properties verified:
1. Effect-set lattice laws (reflexivity, transitivity, monotonicity of union/intersection, bottom/top).
2. Allowance hierarchy monotonicity (`noMore ≤ heapAborts ≤ allocations ≤ calling _ ≤ unrestricted`).
3. Termination discipline: well-formed `#[total]` contracts imply `#[never_panics]` and `NoSyscalls`.
4. Stack-bound algebra: associativity, monotonicity, and exact closed form over arbitrary call chains.
5. Trust-level lattice laws and the FFI hollowing-out theorem: introducing any `mirWithAxioms`
   dependency caps the composite verdict at `mirWithAxioms`.
6. Transitivity and abort-freedom preservation of `VerifiedCall`.
-/

namespace OpenRattle.ContractModel

-- ============================================================================
-- 1. Effect-set monotonicity and lattice laws
-- ============================================================================

theorem effectSet_subset_refl (a : EffectSet) : EffectSet.Subset a a :=
  fun _ h => h

theorem effectSet_subset_trans {a b c : EffectSet}
    (hab : EffectSet.Subset a b) (hbc : EffectSet.Subset b c) :
    EffectSet.Subset a c :=
  fun e ha => hbc e (hab e ha)

theorem effectSet_empty_subset (a : EffectSet) :
    EffectSet.Subset EffectSet.empty a :=
  fun _ h => False.elim h

theorem effectSet_subset_any (a : EffectSet) :
    EffectSet.Subset a EffectSet.any :=
  fun _ _ => trivial

theorem effectSet_union_mono {a₁ a₂ b₁ b₂ : EffectSet}
    (ha : EffectSet.Subset a₁ a₂) (hb : EffectSet.Subset b₁ b₂) :
    EffectSet.Subset (EffectSet.union a₁ b₁) (EffectSet.union a₂ b₂) := by
  intro e h
  cases h with
  | inl h₁ => exact Or.inl (ha e h₁)
  | inr h₂ => exact Or.inr (hb e h₂)

theorem effectSet_inter_subset_left (a b : EffectSet) :
    EffectSet.Subset (EffectSet.inter a b) a :=
  fun _ h => h.1

theorem effectSet_inter_subset_right (a b : EffectSet) :
    EffectSet.Subset (EffectSet.inter a b) b :=
  fun _ h => h.2

-- ============================================================================
-- 2. Allowance hierarchy monotonicity
-- ============================================================================

theorem allowance_le_permits {a b : Allowance} (h : Allowance.Le a b)
    (e : Effect) (he : a.permits e) : b.permits e :=
  h e he

theorem allowance_noMore_le (a : Allowance) : Allowance.Le .noMore a :=
  effectSet_empty_subset a.permits

theorem allowance_le_unrestricted (a : Allowance) : Allowance.Le a .unrestricted :=
  effectSet_subset_any a.permits

theorem allowance_heapAborts_le_allocations :
    Allowance.Le .heapAborts .allocations := by
  intro e h
  exact Or.inl h

theorem allowance_fallible_le_allocations :
    Allowance.Le .fallibleAllocations .allocations := by
  intro e h
  exact Or.inr h

theorem allowance_allocations_le_calling (names : List String) :
    Allowance.Le .allocations (.calling names) := by
  intro e h
  rcases h with h | h | h | h
  · exact Or.inl h
  · exact Or.inr (Or.inl h)
  · exact Or.inr (Or.inr (Or.inl h))
  · exact Or.inr (Or.inr (Or.inr (Or.inl h)))

theorem allowance_calling_mono {xs ys : List String} (hsub : ∀ s, s ∈ xs → s ∈ ys) :
    Allowance.Le (.calling xs) (.calling ys) := by
  intro e h
  rcases h with h | h | h | h | ⟨n, rfl, hn⟩
  · exact Or.inl h
  · exact Or.inr (Or.inl h)
  · exact Or.inr (Or.inr (Or.inl h))
  · exact Or.inr (Or.inr (Or.inr (Or.inl h)))
  · exact Or.inr (Or.inr (Or.inr (Or.inr ⟨n, rfl, hsub n hn⟩)))

-- ============================================================================
-- 3. Termination implies never-panics (for well-formed contracts)
-- ============================================================================

theorem total_implies_never_panics {c : Contract}
    (hwf : c.WellFormed) (htot : c.termination = .totalTerm) :
    c.NeverPanics :=
  (hwf htot).1

theorem total_implies_no_syscalls {c : Contract}
    (hwf : c.WellFormed) (htot : c.termination = .totalTerm) :
    c.NoSyscalls :=
  (hwf htot).2

theorem termination_le_trans {a b c : Termination}
    (hab : Termination.Le a b) (hbc : Termination.Le b c) :
    Termination.Le a c := by
  cases a <;> cases b <;> cases c <;> simp [Termination.Le] at hab hbc ⊢

-- ============================================================================
-- 4. Stack-bound composition over call chains
-- ============================================================================

theorem stackBound_le_refl (s : StackBound) : StackBound.Le s s := by
  cases s with
  | bounded n => exact Nat.le_refl n
  | unbounded => trivial

theorem stackBound_le_trans {a b c : StackBound}
    (hab : StackBound.Le a b) (hbc : StackBound.Le b c) :
    StackBound.Le a c := by
  cases a <;> cases b <;> cases c <;> simp [StackBound.Le] at hab hbc ⊢
  exact Nat.le_trans hab hbc

theorem stackBound_add_assoc (a b c : StackBound) :
    StackBound.add (StackBound.add a b) c = StackBound.add a (StackBound.add b c) := by
  cases a <;> cases b <;> cases c <;> simp [StackBound.add, Nat.add_assoc]

theorem stackBound_add_mono {a₁ a₂ b₁ b₂ : StackBound}
    (ha : StackBound.Le a₁ a₂) (hb : StackBound.Le b₁ b₂) :
    StackBound.Le (StackBound.add a₁ b₁) (StackBound.add a₂ b₂) := by
  cases a₁ <;> cases a₂ <;> cases b₁ <;> cases b₂
  · exact Nat.add_le_add ha hb
  · trivial
  · exact False.elim hb
  · trivial
  · trivial
  · trivial
  · trivial
  · trivial
  · exact False.elim ha
  · exact False.elim ha
  · exact False.elim ha
  · exact False.elim ha
  · trivial
  · trivial
  · trivial
  · trivial

theorem chainStackBound_bounded (frames : List Nat) (leaf : Nat) :
    chainStackBound frames (.bounded leaf) = .bounded (sumFrames frames + leaf) := by
  induction frames with
  | nil =>
      simp [chainStackBound, sumFrames]
  | cons f fs ih =>
      show StackBound.add (.bounded f) (chainStackBound fs (.bounded leaf)) =
        .bounded (f + sumFrames fs + leaf)
      rw [ih]
      simp [StackBound.add, Nat.add_assoc]

theorem stackBound_le_of_bounded_right {a : StackBound} {n : Nat}
    (h : StackBound.Le a (.bounded n)) : ∃ m, a = .bounded m ∧ m ≤ n := by
  cases a with
  | bounded m => exact ⟨m, rfl, h⟩
  | unbounded => exact False.elim h

-- ============================================================================
-- 5. Trust-level lattice monotonicity and FFI trust cap
-- ============================================================================

theorem trustLevel_le_refl (t : TrustLevel) : TrustLevel.Le t t :=
  Nat.le_refl t.rank

theorem trustLevel_le_trans {a b c : TrustLevel}
    (hab : TrustLevel.Le a b) (hbc : TrustLevel.Le b c) :
    TrustLevel.Le a c :=
  Nat.le_trans hab hbc

theorem trustLevel_meet_le_left (a b : TrustLevel) :
    TrustLevel.Le (TrustLevel.meet a b) a := by
  unfold TrustLevel.Le TrustLevel.meet
  split
  · exact Nat.le_refl _
  · rename_i h
    exact Nat.le_of_lt (Nat.gt_of_not_le h)

theorem trustLevel_meet_le_right (a b : TrustLevel) :
    TrustLevel.Le (TrustLevel.meet a b) b := by
  unfold TrustLevel.Le TrustLevel.meet
  split
  · assumption
  · exact Nat.le_refl _

theorem trustLevel_meet_mono {a₁ a₂ b₁ b₂ : TrustLevel}
    (ha : TrustLevel.Le a₁ a₂) (hb : TrustLevel.Le b₁ b₂) :
    TrustLevel.Le (TrustLevel.meet a₁ b₁) (TrustLevel.meet a₂ b₂) := by
  unfold TrustLevel.Le TrustLevel.meet at *
  split
  · split
    · exact ha
    · rename_i h₁ h₂
      exact Nat.le_trans h₁ hb
  · split
    · rename_i h₁ h₂
      exact Nat.le_trans (Nat.le_of_lt (Nat.gt_of_not_le h₁)) ha
    · exact hb

theorem trustLevel_le_meet {x a b : TrustLevel}
    (ha : TrustLevel.Le x a) (hb : TrustLevel.Le x b) :
    TrustLevel.Le x (TrustLevel.meet a b) := by
  unfold TrustLevel.Le TrustLevel.meet at *
  split
  · exact ha
  · exact hb

/-- Any dependency in a module list caps the composite trust level of the whole program. -/
theorem compositeTrust_le_mem {t : TrustLevel} {ts : List TrustLevel} (hmem : t ∈ ts) :
    TrustLevel.Le (compositeTrust ts) t := by
  induction ts with
  | nil =>
      cases hmem
  | cons x xs ih =>
      simp only [compositeTrust]
      cases hmem with
      | head =>
          exact trustLevel_meet_le_left t (compositeTrust xs)
      | tail _ htail =>
          exact trustLevel_le_trans (trustLevel_meet_le_right x (compositeTrust xs)) (ih htail)

/-- FFI hollowing-out sanity theorem (Open Question #05): if any crate in the dependency
    graph has trust `mirWithAxioms`, the composite program trust cannot exceed `mirWithAxioms`. -/
theorem ffi_caps_composite_trust {ts : List TrustLevel} (hffi : TrustLevel.mirWithAxioms ∈ ts) :
    TrustLevel.Le (compositeTrust ts) .mirWithAxioms :=
  compositeTrust_le_mem hffi

-- ============================================================================
-- 6. Compositional call transitivity and abort-freedom preservation
-- ============================================================================

/-- Calling `mid` from `caller` (overhead `f₁`) and `callee` from `mid` (overhead `f₂`)
    yields a valid composed call from `caller` to `callee` with total overhead `f₁ + f₂`. -/
theorem verifiedCall_trans {caller mid callee : Contract} {f₁ f₂ : Nat}
    (h₁ : VerifiedCall caller mid f₁) (h₂ : VerifiedCall mid callee f₂) :
    VerifiedCall caller callee (f₁ + f₂) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · exact effectSet_subset_trans h₂.effects_sub h₁.effects_sub
  · exact termination_le_trans h₂.term_compat h₁.term_compat
  · have hstep :
        StackBound.Le
          (StackBound.add (.bounded f₁) (StackBound.add (.bounded f₂) callee.stackBound))
          (StackBound.add (.bounded f₁) mid.stackBound) :=
      stackBound_add_mono (stackBound_le_refl (.bounded f₁)) h₂.stack_compat
    have hassoc :
        StackBound.add (.bounded (f₁ + f₂)) callee.stackBound =
          StackBound.add (.bounded f₁) (StackBound.add (.bounded f₂) callee.stackBound) := by
      simpa [StackBound.add] using (stackBound_add_assoc (.bounded f₁) (.bounded f₂) callee.stackBound)
    rw [hassoc]
    exact stackBound_le_trans hstep h₁.stack_compat
  · exact trustLevel_le_trans h₁.trust_compat h₂.trust_compat

/-- If a caller guarantees abort-freedom, every admissible callee is also abort-free. -/
theorem verifiedCall_callee_abortFree {caller callee : Contract} {f : Nat}
    (hcall : VerifiedCall caller callee f) (habort : caller.AbortFree) :
    callee.AbortFree := by
  rcases habort with ⟨hnp, hnh, ⟨n, hn⟩⟩
  refine ⟨?_, ?_, ?_⟩
  · intro hp
    exact hnp (hcall.effects_sub .panic hp)
  · intro hh
    exact hnh (hcall.effects_sub .heapAbort hh)
  · have hbound : StackBound.Le (StackBound.add (.bounded f) callee.stackBound) (.bounded n) := by
      simpa [hn] using hcall.stack_compat
    cases hcs : callee.stackBound with
    | bounded m => exact ⟨m, hcs⟩
    | unbounded =>
        rw [hcs] at hbound
        exact False.elim hbound

-- ============================================================================
-- 7. Non-vacuity witnesses (proving the predicates are jointly satisfiable)
-- ============================================================================

/-- Non-vacuity: there exists a `#[total]`, well-formed, abort-free contract. -/
theorem nonvacuous_total_abortFree_contract :
    ∃ c : Contract, c.termination = .totalTerm ∧ c.WellFormed ∧ c.AbortFree := by
  refine ⟨⟨.totalTerm, EffectSet.empty, .bounded 256, .recheckedCore⟩, rfl, ?_, ?_⟩
  · intro _
    refine ⟨?_, ?_⟩
    · intro h; exact h
    · intro _ _ h; exact h
  · refine ⟨?_, ?_, ⟨256, rfl⟩⟩
    · intro h; exact h
    · intro h; exact h

/-- Non-vacuity: there exists a concrete admissible `VerifiedCall` with non-zero local frame. -/
theorem nonvacuous_verifiedCall :
    ∃ (caller callee : Contract) (f : Nat),
      f > 0 ∧ caller.WellFormed ∧ callee.WellFormed ∧ VerifiedCall caller callee f := by
  let callee : Contract := ⟨.totalTerm, EffectSet.empty, .bounded 64, .recheckedCore⟩
  let caller : Contract := ⟨.totalTerm, EffectSet.empty, .bounded 128, .executableVerified⟩
  refine ⟨caller, callee, 64, by decide, ?_, ?_, ?_⟩
  · intro _; exact ⟨fun h => h, fun _ _ h => h⟩
  · intro _; exact ⟨fun h => h, fun _ _ h => h⟩
  · refine ⟨?_, ?_, ?_, ?_⟩
    · intro _ h; exact h
    · trivial
    · exact Nat.le_refl 128
    · exact Nat.le_succ 3

end OpenRattle.ContractModel
