# AnTT vs Lean 4: Rosetta Stone & A/B Protocol

AnTT and Lean 4 share many library naming conventions (AnTT's `lib` follows
Lean's core and `mathlib/` translates ~230k Lean Mathlib theorems), but their
**foundational type theory, unfolding semantics, tactic model, numeric kernel,
and trust tooling are fundamentally different**. Lean 4 muscle memory produces
syntax and proof-architecture errors in AnTT unless mapped explicitly.

---

## 1. Foundational type theory

| Aspect | AnTT (Predicative Cartesian Cubical TT) | Lean 4 (CIC + Quotient + Proof-Irrelevant `Prop`) |
|---|---|---|
| Core theory | Sterling's Cartesian cubical TT + cooltt cofibrations/extension types + V types + Cavallo–Harper indexed HITs (`antt/docs/kernel/theory.md`) | Calculus of Inductive Constructions with impredicative, proof-irrelevant `Prop` (`Sort 0`) |
| Equality | **Path type** `x ≡ y` (function from interval `𝕀` with fixed endpoints), plus `Id` with exact `J` | Inductive `Eq` in `Prop` with `Eq.rec`; UIP / Axiom K hold for `Prop` |
| Interval & Kan ops | Interval `𝕀` (`0, 1`), cofibrations `𝔽` (`∧`, `∨`, `⊥`, `⊤`), `coe`, `hcom`, `com` (`fcoe`/`tcoe` at data, `cap` in universes). No reversal `~ i` or connections `i ∧ j` on `𝕀` | None |
| Universes | Predicative prenex `Type ℓ`, **no cumulativity**, **no `Prop` universe** | `Sort 0 = Prop` (impredicative), `Type u = Sort (u+1)` (predicative), **no cumulativity** (`ULift`/`PLift`) |
| Propositions & Sets | Homotopy levels: `IsProp A := (x y : A) → x ≡ y`, `IsSet A := (x y : A) → IsProp (x ≡ y)`. Truncation `∥ A ∥₁`, `∨₁` | Built-in `Prop` (definitional proof irrelevance for every `p q : P`) |
| Definitional irrelevance | Absent in general, **except** η at empty data types (no index, no constructor, e.g., `⊥` and `¬ A`): any two elements are definitionally equal (`refl`) | Universal for all `Prop` terms |
| Univalence & FunExt | **Computing univalence** (V-types + formal composites); `fun_ext h = λ i x. h x i` is a library definition (no axiom!) | `funext` follows from `Quot.sound`; univalence is incompatible with `Prop` UIP |
| Quotients & HITs | Native higher inductive types (`data` with path constructors) | `Quot` primitive with `Quot.sound` axiom |
| Classical axioms | Opt-in per project/crate: `Prim.Axiom.lem` (propositions), `Prim.Axiom.ac` (sets; implies `lem` at every level). Univalence refutes naive unrestricted AC; consistency of `lem`/`ac` with AnTT's full cubical rules is **expected, not proved** | Standard 3 axioms: `propext`, `Classical.choice`, `Quot.sound` (audited via `#print axioms`) |
| Kernel termination/positivity | **Neither kernel checks termination, positivity, or coverage**: functions arrive as eliminators and the signature grammar enforces strict positivity | Kernel checks inductive positivity; elaborator compiles structural/WF recursion to recursors |

---

## 2. Syntax & core constructs Rosetta Stone

| Lean 4 | AnTT | Notes |
|---|---|---|
| `theorem f` / `def f` / `example` | `f : T` followed by clauses `f x = ...` | Every declaration must be named; no `example` |
| `∀ x : A, B` / `->` | `(x : A) → B` / `→` | Unicode `→` required |
| `fun x => e` | `λ x. e` | Dot `.`, not `=>` or `→` |
| `a + b`, `[1, 2]` | `a + b`, `[ 1, 2 ]` | **Mandatory spaces** around operators (`a+b` is one identifier!) and inside `[ ... ]` |
| `=`, `rfl`, `Eq.symm`, `Eq.trans`, `congrArg`, `funext` | `≡`, `refl`, `sym`, `p ∙ q`, `ap f p`, `fun_ext` | Must import from `std.Path`; no matching on `refl` |
| `∧`, `∨`, `∃ x, P x`, `True`, `False`, `≠` | `×`, `⊎` (or `∨₁`), `(x : A) × P x` (or `∥ ... ∥₁`), `Unit {0}` (`tt`), `⊥`, `≢` | `×` is **flat** (`A × B × C` has `.0`, `.1`, `.2`); `∧`/`∨` are for cofibrations `𝔽`! |
| `p.1`, `p.2`, `⟨a, b⟩` | `p.0`, `p.1`, `(a, b)` | 0-indexed projections; tuple nesting must match type |
| `match e with \| ...` | clauses on LHS, or `elim e [ p ↦ a \| q ↦ b ]` | `elim e [...]` does NOT refine goal unless using `elim [...]` or `elim e as (λ x. M x) [...]` |
| `if c then a else b` | `cond c a b` (`std.Bool`) or `ite d a b` (`Dec`) | `Bool` is not a proposition (`b ≡ true`) |
| `n + 1` in pattern | `suc n` (and `zero`, never `0`) | No as-patterns (`n@(suc m)`) or dot patterns |
| `(e : T)` type ascription | `let x : T = e in ...` | No inline type ascription |
| `f (x := e)` / `@f` | `f {x = e}` | Bare braces `{0}` hold universe levels only |
| `[Monoid A]` / `instance` | `⦃m : Monoid A⦄` / `instance abbrev` | No coercions |
| `variable` / `section` | `mod _ {A : Type 0} (f : A → A) where` | Indented block |
| `import Foo` / `open Foo` | `from Foo use a, ◌+◌` / `use Foo` | Nothing imported by default; operators (`◌+◌`) & constructors must be imported |
| `private` / default public | Private by default; `pub` exports | Visible only below declaration |
| `sorry` / `admit` | `?` or `?name` (needs `--allow-holes`) | `_` asks AnTT to infer, NOT a hole |
| `axiom` | `axiom f : T` (refused unless in `"axioms"` / `--allow-axioms`) | Verdict becomes `accepted:with-axioms` |
| `#check` / `#eval` / `#reduce` | `antt type FILE NAME` / `antt info FILE:L:C` / `antt nf FILE NAME` | CLI commands; `nf` kernel-verifies its result |
| `termination_by` | Structural recursion only; else fuel or `WellFounded.fix` | Recurse directly on pattern subterm (not via `let`) |

---

## 3. Controlled unfolding (Gratzer et al. vs Lean 4 reducibility)

AnTT implements **controlled unfolding** (Gratzer, Sterling, Angiuli, Coquand &
Birkedal, *"Controlling unfolding in type theory"*) directly in the cubical
cofibration layer via proposition symbols `Υ_p : 𝔽` with a well-founded partial
order `p ≤ ψ` (`antt/docs/kernel/theory.md` C9–C10).

| Concept | AnTT | Lean 4 |
|---|---|---|
| Default visibility of a `def` | **Shut (opaque) everywhere**, even in its own file! `f x` compares by arguments | Semireducible (unfolds during elaboration/kernel conversion unless marked otherwise) |
| Local unfolding in a proof | `unfolding f g` on line directly below signature (body only, never signature), or `unfold f in e` for one term | `unfold f`, `dsimp [f]`, `simp [f]` inside `by` script |
| Always-unfolding alias | `abbrev f : T` (and `abbrev pub f` for specs/type-valued fns/instances) | `abbrev` / `@[reducible]` |
| Opt-in cross-module unfolding | `unfoldable pub f : T` (callers may write `unfolding f`) | Default `def` (unless `@[irreducible]` or `opaque`) |
| Permanently abstract | Plain `pub f : T` (callers use lemmas only, cannot `unfolding f`) | `opaque` (banned in `mathwork` because bodies are hidden!) or `@[irreducible]` |

**Practical payoff & trap**: Shut-by-default keeps conversion fast and prevents
unification blowups (`_` solves cheaply when `f` stays folded). However, to
`omega`, `grind`, and `simp`, a shut definition is an uninterpreted symbol—
listing `simp f` opens **nothing**. In Rattle `specs/Lib.antt`, mark small
specs `abbrev pub`; for large specs that hit `ResourceLimit`, switch to
`unfoldable pub` and prove explicit equation lemmas.

---

## 4. Bidirectional tactic terms vs Lean 4 `by` scripts

AnTT has **no tactic state, no `by` blocks, and no metaprogramming in AnTT**.
Tactics are **terms** checked bidirectionally against the expected goal type:

| Goal | AnTT tactic term | Lean 4 `by` counterpart | Key difference |
|---|---|---|---|
| Linear arithmetic on native `ℕ` | `omega` / `omega (h1, h2)` | `by omega` | AnTT `omega` multiplies products out; **no `linarith` or `ring` tactic** (use verified solvers in `lib/solver`) |
| Equations + arithmetic + cases | `grind` / `grind_qf` | `by grind` | AnTT `grind` takes bare lemmas; `grind_qf` takes applied lemmas and gives counterexample models when it fails (unless under `only`) |
| Rewrite once / repeatedly | `rw (a, ← b) t` / `simp (a, b) t` | `rw [a, ← b]; exact t` / `simp only [a, b]` | AnTT `simp` uses **ONLY** its listed rules/rulesets (like Lean's `simp only`!), never a global `@[simp]` attribute |
| Congruence / constructor disjointness | `cc` | `by congr` / `congrArg` / `by injection` | Also separates distinct constructors |
| Proof search / backward chaining | `search L` | `by aesop` / `by solve_by_elim` | Never invents witnesses safely—write data witnesses yourself |
| Homotopy levels | `hlevel` / `hlevel le_prop` | N/A (`Prop` irrelevance) | Proves `IsProp`, `IsSet`, `Discrete` |
| Monotonicity rewriting (`≤`) | `grw (le_trans, h) t` | `by gcongr` | Rewrites under relations |
| Try sequentially | `first_of (assumption, omega)` | `first \| assumption \| omega` | Put cheap tactics first |
| Restrict context | `grind only (a, b)` | `grind only [a, b]` | Works on `omega`, `grind`, `grind_qf`, `cc`, `search`, `hlevel` (not `rw`/`simp`/`grw`) |
| Tactic budget | `grind ... steps 50000` | `set_option maxHeartbeats` | Only raise `steps n`; below default drops last strategies |
| Kernel computation | `refl` (closed native terms) | `decide +kernel` / `rfl` | AnTT has **no** `native_decide` or `bv_decide` |
| Induction | **None** — write recursive clauses + pass IH to tactic | `induction x with ...` | Every tactic in AnTT is non-inductive |

---

## 5. `Prim.Native.Nat` vs `std.Nat` vs Lean 4 `Nat`

Lean 4 has **one** `Nat` (unary inductive `zero | succ`, with special-cased GMP
kernel reduction and `@[extern]` compiled runtime). AnTT has **two distinct
types**:

| Property | `Prim.Native.Nat` (Rattle clauses & programs) | `std.Nat` (unary) | Lean 4 `Nat` |
|---|---|---|---|
| Arithmetic tactics | `omega` and `grind` work | **No** `omega`/`grind` | `omega`, `grind`, `linarith` |
| Definitional reduction | Closed terms compute (`2 * 3 + 1 ≡ 7` by `refl` via `num-bigint`); **`n + 0`, `n + 1`, `suc m + n` are STUCK!** | `n + 0` and `n + suc m` reduce; `0 + n` stuck; large numerals slow | `n + 0` and `n + succ m` reduce; closed numerals fast in kernel |
| Pattern matching | `zero` and `suc n` (never `n + 1` in index!) | `zero` and `suc n` | `0` and `n + 1` |
| Bridging `i + 1` vs `suc i` | Not definitionally equal! Join via `grind`, `omega`, `ap f omega`, or `simp unary_clauses` (`native.Numerals`) | N/A | Definitionally equal |
| List ops | `native.List` (`length`, `take`, `drop`, `get_elem?`, `get_or`) | `std.List` (unary `length`—incompatible with Rattle clauses!) | `List` (single `Nat`) |

---

## 6. Trusted base, escape hatches, and second kernels

### Forbidden escape-hatch mapping (`mathwork` discipline ↔ AnTT / Rattle)

| Failure mode | Lean 4 (`mathwork/scripts/check.sh`) | AnTT / Rattle (`scripts/rattle-gates.sh`) |
|---|---|---|
| Unfinished proof | `sorry`, `admit` | `?`, `?name`, `{! ... !}`, `--allow-holes` |
| Skipped verification | N/A | `proved = False`, `unproved = [...]`, `rattle_join`, `rattle build --unproved` |
| Unchecked native/SAT oracle | `native_decide`, `decide +native` (`+native`), `bv_decide` | Unaudited native extensions / host plugins; `--define checked=take` |
| Hidden body / FFI escape | `opaque`, `@[extern]`, `implemented_by`, `unsafe` | `extern` FFI blocks (contract becomes axiom); `rattle` MIR-only foreign verdict |
| Custom assumptions | `axiom` outside `{propext, Classical.choice, Quot.sound}` | `axiom` decls, non-empty `"axioms"` in `antt-project.json` or `BUILD.bazel`, custom axioms with inferred tactics/implicits/instances |
| Unbounded resources | `maxHeartbeats 0` | Raised `--step-limit` hiding non-structural blowups (Rattle fixes 50M limit) |
| Stale cache / unlinked state | Stale `.olean` without clean `lake build` | Warm `$ANTT_CACHE_DIR`, `--interfaces` without `--recheck-links`, unlinked `rattle_library` |

### Second-kernel comparison

| Aspect | AnTT (`antt-core`) | Lean 4 (`lake comparator` / `nanoda`) |
|---|---|---|
| Main kernel | `kernels/judge` (~17,238 LOC Rust + ~8,233 wire, unverified, days old) | Lean C++ kernel (~5,850 LOC, ~20,000 w/ runtime, unverified) |
| Second kernel | `antt-core` runs `kernels/proved` (~16,574 LOC; Charon+Aeneas translated to Lean and proved sound for its own rules, axiom-free; **proof unpublished**, **Linux-only**). `--kernel both` runs both kernels | 25+ external checkers (e.g., `nanoda`, `lean4checker`), invoked via `lake comparator` (needs `Challenge.lean` + `comparator.json`) or `lake check` (`--inadvisably-no-sandbox` on macOS) |
| Audit command | `FRESH=$(mktemp -d) && ANTT_CACHE_DIR="$FRESH" antt check src && antt-core --kernel both --show NAME "$FRESH"` (note: do **not** pass `--no-cache` when populating `$FRESH`, as `--no-cache` writes 0 cache entries) + `antt print --standalone FILE NAME` | `lake build` + `lake env lean scripts/PrintAxioms.lean \| python3 scripts/check_axioms.py ...` + `lake comparator` |
| What still stays trusted | Elaborator (term-to-text correspondence -> inspect `antt-core --show` / `antt print --standalone`), `num-bigint`, Charon/Aeneas + Lean kernel, `census.rs` | Elaborator (inspect `#print` / `Statements/`), C++ runtime, Lean's 3 standard axioms |

---

## 7. Running clean Lean 4 vs AnTT A/B experiments

When benchmarking or comparing proof engineering between Lean 4 (e.g.,
`x86-model` on Lean `v4.33.1`, or `mathwork` on Lean `v4.35.0` + Mathlib) and
AnTT, enforce **six fairness invariants** so numbers are scientifically valid:

1. **Human-owned spec parity**: Write the exact same mathematical definitions
   in a minimal human-reviewed `Statements.lean` and `specs/Lib.antt`. Inspect
   the elaborated core statement on both sides (`#print TheoremName` in Lean;
   `antt print --standalone FILE NAME` and `antt-core --show NAME` in AnTT).
   Watch for `ℕ` subtraction saturation, `n / 0 = 0`, and `IsProp` vs `Prop`
   encoding differences.
2. **Axiom parity**: Declare upfront whether the run is **constructive** (zero
   axioms on both sides) or **classical** (Lean `{propext, Classical.choice,
   Quot.sound}` vs AnTT `Prim.Axiom.lem`/`ac`—noting that `antt-core`'s
   published soundness claim gives no model under axioms!). Ban `native_decide`,
   `bv_decide`, `sorry`, `?`, and `proved = False` on both sides.
3. **Cold-cache vs warm-cache separation**:
   - **AnTT cold**: fresh empty absolute `ANTT_CACHE_DIR=/tmp/ab-empty` + `antt check --no-cache src` (or fresh folder without `--no-cache` if subsequently feeding `antt-core`). Never reuse a warm cache across trials.
   - **Lean 4 cold**: `lake clean` (or clean `.lake/build/lib` for the target package, keeping Mathlib `.olean` cache fixed and documented) + `lake build Target`.
   - Measure **elaboration + main kernel** separately from **second-kernel recheck** (`antt-core --kernel proved` vs `lake comparator` / `lean4checker`).
4. **Compute & machine parity**: Pin OS/kernel, CPU model, RAM limit
   (`--process-memory` in AnTT), thread count (`-j N` in AnTT vs `lake -j`),
   and note platform asymmetry explicitly (AnTT's `kernels/proved` and cache
   run on Linux x86-64 only; macOS Lean runs cannot be directly compared to
   macOS AnTT without flagging that AnTT lacks cache/proved-kernel on macOS).
5. **No hidden solver asymmetry**: If Lean uses `decide +kernel`, compare
   against AnTT closed-term `refl` (kernel evaluation), NOT against unverified
   external scripts. If AnTT uses `omega`/`grind`, compare against Lean
   `omega`/`grind`/`linarith`—and note where AnTT needs `lib/solver` reification.
6. **Mandatory experiment metadata**: Record in every report:
   - Exact toolchains (`lean --version`, `antt` git commit + `rustc -Vv`, `Cargo.lock` status)
   - Exact command lines, wall-clock time (median of >=3 cold runs), peak RSS
   - Axiom audit output (`#print axioms` vs `antt-core --show` / `antt report`)
   - Explicit trust level (`fresh-cache-fast` / `verified-kernel-aeneas` / `lean-checked`)
