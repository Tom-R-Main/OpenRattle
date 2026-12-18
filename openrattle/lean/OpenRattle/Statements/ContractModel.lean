/-!
# OpenRattle Trusted Contract Calculus (`Statements/ContractModel.lean`)

**Trust boundary (human-owned).** Following `mathwork/lean/Mathwork/Statements/`, this file
contains **definitions only** (no proofs, no tactics, no axioms). Any change here changes
the meaning of every sanity theorem and A/B prototype built on top of it.

This small zero-dependency Lean 4 model mirrors the core semantic objects of Rattle's
contract system so that proposed extensions (unified effects, stack/heap resource bounds,
verified FFI composition, multi-target trust accounting) can be prototyped and sanity-checked
in seconds before touching Rattle's AnTT logic (`rattle/logic/`).

Codebase correspondence:
- `Effect` / `EffectSet` / `Allowance` ↔ `rattle/logic/generated/src/Prelude/Allowed.antt`,
  `rattle/logic/descriptions/src/Mode.antt`, `rattle/logic/semantics/denotation/src/Operations.antt`
- `StackBound` ↔ open question #03 (`rattle/compiler/backend/refinement/DETAILS.md`,
  `rattle/logic/semantics/denotation/src/Operations.antt` `Room.for_frame`)
- `TrustLevel` ↔ `rattle/docs/THREAT_MODEL_DETAILS.md` and `antt/docs/overview.md`
  (`proved = False` < verdict with foreign axioms < MIR `IsVerified` < `IsCompiledFrom` < `antt-core` recheck)
-/

namespace OpenRattle.ContractModel

/-- Primitive effects modeled by Rattle's triple `Allows` predicate
    (`rattle/logic/generated/src/Prelude/Allowed.antt`). -/
inductive Effect where
  | panic
  | heapAbort
  | mapPages
  | unmapPages
  | spawn
  | futex
  | syscall (name : String)
  deriving DecidableEq, Repr

/-- An effect permission set (`Effects = Builtin → Type 𝓁` in `rattle/logic/descriptions/src/Mode.antt`). -/
abbrev EffectSet := Effect → Prop

/-- Permits no effects at all (`no_effects`). -/
def EffectSet.empty : EffectSet := fun _ => False

/-- Permits every effect (`any_effects`). -/
def EffectSet.any : EffectSet := fun _ => True

/-- Union of two effect sets (`a ∪ b`). -/
def EffectSet.union (a b : EffectSet) : EffectSet := fun e => a e ∨ b e

/-- Intersection of two effect sets (`in_both a b`, used by `limited_to`). -/
def EffectSet.inter (a b : EffectSet) : EffectSet := fun e => a e ∧ b e

/-- Subsumption order: `a ⊆ b` means every effect permitted by `a` is permitted by `b`. -/
def EffectSet.Subset (a b : EffectSet) : Prop := ∀ e, a e → b e

/-- `panics_only_if P`: permits everything except panics, which require `P`. -/
def EffectSet.panicsOnlyIf (P : Prop) : EffectSet
  | .panic => P
  | _ => True

/-- Predicate stating that `e` is a blocking/external system call. -/
def Effect.isSyscall : Effect → Prop
  | .syscall _ => True
  | _ => False

/-- Coarse crate/module allowance hierarchy (`Allowance` in `rattle/logic/descriptions/src/Mode.antt`,
    used in `specs/Allows.antt`). -/
inductive Allowance where
  | noMore
  | heapAborts
  | fallibleAllocations
  | allocations
  | calling (names : List String)
  | unrestricted
  deriving DecidableEq, Repr

/-- Maps an `Allowance` to the `EffectSet` it permits (beyond trait bounds and panic clauses). -/
def Allowance.permits : Allowance → EffectSet
  | .noMore => EffectSet.empty
  | .heapAborts => fun e => e = .heapAbort
  | .fallibleAllocations => fun e =>
      e = .mapPages ∨ e = .unmapPages ∨ e = .futex
  | .allocations => fun e =>
      e = .heapAbort ∨ e = .mapPages ∨ e = .unmapPages ∨ e = .futex
  | .calling names => fun e =>
      e = .heapAbort ∨ e = .mapPages ∨ e = .unmapPages ∨ e = .futex ∨
      ∃ n, e = .syscall n ∧ n ∈ names
  | .unrestricted => EffectSet.any

/-- Structural order on `Allowance`: `a ≤ b` iff every effect permitted by `a` is permitted by `b`. -/
def Allowance.Le (a b : Allowance) : Prop :=
  EffectSet.Subset a.permits b.permits

/-- Termination guarantee of a contract (`partial` vs `total` in `rattle/compiler/proving/statements/README.md`). -/
inductive Termination where
  | partialTerm
  | totalTerm
  deriving DecidableEq, Repr

/-- Order on termination: `totalTerm` is strictly stronger than `partialTerm`. -/
def Termination.Le : Termination → Termination → Prop
  | .partialTerm, .partialTerm => True
  | .totalTerm, .partialTerm => True
  | .totalTerm, .totalTerm => True
  | .partialTerm, .totalTerm => False

/-- Stack resource bound in bytes (open question #03: absent from Rattle today, where
    `IsCompiledFrom` permits stack overflow at any call). -/
inductive StackBound where
  | bounded (bytes : Nat)
  | unbounded
  deriving DecidableEq, Repr

/-- Additive composition of stack bounds across nested call frames. -/
def StackBound.add : StackBound → StackBound → StackBound
  | .bounded a, .bounded b => .bounded (a + b)
  | _, _ => .unbounded

/-- Order on stack bounds: `a ≤ b` means `a` requires no more stack than `b`. -/
def StackBound.Le : StackBound → StackBound → Prop
  | .bounded a, .bounded b => a ≤ b
  | .bounded _, .unbounded => True
  | .unbounded, .unbounded => True
  | .unbounded, .bounded _ => False

/-- End-to-end Rattle compilation-pipeline trust level, ordered from weakest (`0`) to
    strongest (`4`), mirroring `rattle/docs/THREAT_MODEL_DETAILS.md` and `antt/docs/overview.md`.

    Note: This 5-rung domain model tracks a Rattle compilation verdict's trust boundary and is
    distinct from OpenRattle's 6-rung operational ledger ladder (`unproved < local-check <
    fast-kernel < fresh-cache-fast < verified-kernel-aeneas < lean-checked` in `OPENRATTLE.md`;
    see `openrattle/lean/README.md` for the explicit mapping). -/
inductive TrustLevel where
  /-- Built with `proved = False`, `rattle build --unproved`, or `rattle_join`. -/
  | unproved
  /-- MIR verdict with foreign-code axioms (`IsVerifiedBeside`, `NAME.verdict.axioms`);
      backend/linker/libc are trusted unverified. -/
  | mirWithAxioms
  /-- Pure MIR verdict (`IsVerified`) without backend refinement proof. -/
  | mirVerified
  /-- Full executable verdict (`IsVerified` + `IsCompiledFrom` / `IsBuiltFrom`) via `rattle`. -/
  | executableVerified
  /-- Rechecked via `antt-core`'s Aeneas-proved slow kernel (`kernels/proved`, a second check
      rather than an independent one per `antt/docs/core-checker.md`; Lean proof unpublished)
      plus verified bootstrap backend. -/
  | recheckedCore
  deriving DecidableEq, Repr

/-- Numeric rank of a `TrustLevel` for linear lattice operations. -/
def TrustLevel.rank : TrustLevel → Nat
  | .unproved => 0
  | .mirWithAxioms => 1
  | .mirVerified => 2
  | .executableVerified => 3
  | .recheckedCore => 4

/-- Lattice order on trust levels: `a ≤ b` means `b` is at least as trustworthy as `a`. -/
def TrustLevel.Le (a b : TrustLevel) : Prop := a.rank ≤ b.rank

/-- Lattice meet (weakest link): composing two verified components yields the lower trust level. -/
def TrustLevel.meet (a b : TrustLevel) : TrustLevel :=
  if a.rank ≤ b.rank then a else b

/-- Unified surface contract prototype combining Rattle's scattered mechanisms:
    termination (`#[total]`), effects (`#[never_panics]`, `limited_to`, `specs/Allows.antt`),
    proposed stack bounds (Q3), and verification trust level (Q5 / Q10). -/
structure Contract where
  termination : Termination
  effects : EffectSet
  stackBound : StackBound
  trust : TrustLevel

/-- A contract guarantees never-panicking iff `.panic` is excluded from its effect set. -/
def Contract.NeverPanics (c : Contract) : Prop :=
  ¬ c.effects .panic

/-- A contract guarantees heap-abort freedom iff `.heapAbort` is excluded from its effect set. -/
def Contract.HeapAbortFree (c : Contract) : Prop :=
  ¬ c.effects .heapAbort

/-- A contract guarantees stack-abort freedom iff it carries a finite byte bound. -/
def Contract.StackBounded (c : Contract) : Prop :=
  ∃ n, c.stackBound = .bounded n

/-- A contract does no blocking syscalls. -/
def Contract.NoSyscalls (c : Contract) : Prop :=
  ∀ e, e.isSyscall → ¬ c.effects e

/-- Well-formedness of a pure-Rattle contract: matching `rattle/docs/GUIDE.md`, a `#[total]`
    pure-Rattle contract never panics and performs no potentially-blocking system calls.
    (Note: per `rattle/docs/REFERENCE.md:134`, `extern` foreign functions can declare `#[total]`
    axiomatic contracts outside this pure-Rattle rule and are tracked separately at
    `TrustLevel.mirWithAxioms`.) -/
def Contract.WellFormed (c : Contract) : Prop :=
  c.termination = .totalTerm → c.NeverPanics ∧ c.NoSyscalls

/-- Abort-freedom (open question #03 target): no panics, no heap aborts, and a finite stack bound. -/
def Contract.AbortFree (c : Contract) : Prop :=
  c.NeverPanics ∧ c.HeapAbortFree ∧ c.StackBounded

/-- Compositional call admissibility: `caller` (with local frame overhead `localFrame` bytes)
    may call `callee` while preserving effects, termination, stack bounds, and trust accounting. -/
structure VerifiedCall (caller callee : Contract) (localFrame : Nat) : Prop where
  effects_sub : EffectSet.Subset callee.effects caller.effects
  term_compat : Termination.Le callee.termination caller.termination
  stack_compat : StackBound.Le (StackBound.add (.bounded localFrame) callee.stackBound) caller.stackBound
  trust_compat : TrustLevel.Le caller.trust callee.trust

/-- Composed trust level of a module graph (meet over all dependencies; empty list yields
    `.recheckedCore`, the top identity element of the `TrustLevel.meet` semilattice). -/
def compositeTrust : List TrustLevel → TrustLevel
  | [] => .recheckedCore
  | t :: ts => TrustLevel.meet t (compositeTrust ts)

/-- Total stack bound required along a sequential call chain of frame overheads ending in `leaf`. -/
def chainStackBound (frames : List Nat) (leaf : StackBound) : StackBound :=
  frames.foldr (fun f acc => StackBound.add (.bounded f) acc) leaf

/-- Sum of natural numbers in a list (total frame overhead along a call chain). -/
def sumFrames : List Nat → Nat
  | [] => 0
  | f :: fs => f + sumFrames fs

end OpenRattle.ContractModel
