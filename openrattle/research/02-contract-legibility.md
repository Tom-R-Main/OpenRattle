# RFC 02: Contract Legibility & the "Pit of Success"

> **Upstream open question (`README.md`):** *"How can we make contracts legible to human readers that aren't familiar with AnTT? And how can we design the 'pit of success' for adopting formal methods?"*

## 1. Current State in the Codebase

Rattle's threat model (`rattle/docs/THREAT_MODEL.md`) places **human review of contracts and `specs/` squarely inside the TCB**: AnTT prevents invalid proofs in `proofs/`, but it does **not** prevent vacuous, misleading, or mis-scoped specifications. Today, `rattle/docs/THREAT_MODEL_DETAILS.md#contracts-that-mislead` documents **over 40 distinct ways** a contract can mean something completely different from what a Rust developer reads—with **zero compiler warnings**:

1. **Silent variable binding in patterns:** `Some LIMIT`, `Some 1u8`, `Some -1`, `Some Color::Red` (on `Option<&Color>`), `x∷[]` (missing spaces around `∷`), or a misspelled constructor after the first arm all silently bind a fresh wildcard variable matching *any* value.
2. **Silent vacuous equality:** `Cell`, `RefCell`, `Mutex`, `RwLock`, `OnceLock`, atomics, `Weak`, C function pointers, `Waker`s, and `None`-modeled `MaybeUninit`s have trivial/opaque models, so `result ≡ a` holds even if the function returns an unrelated cell `b`.
3. **AnTT mathematical surprises:** `-` is saturating subtraction on `ℕ` (`3 - 5 ≡ 0`), division by zero returns `0`, `^` is exponentiation (not XOR), signed integers require `ℤ` operators (`+ℤ`, `<ℤ`), and `--` after a tab does not start a comment.
4. **Type-domain mismatches:** In clauses, a struct's existential `(it : types.Tally) × ..` ignores `Tally`'s ghost invariant, a `u8` field quantified over can be `≥ 256`, and an empty enum `Void` has a model value so `types.Void → ⊥` is *false* (making an implication vacuously true!).
5. **Hidden contract overrides & weak defaults:**
   - `specs/Allows.antt` silently skips `main`, `async`, and `dyn` methods and numbers impls positionally (`impl-S-2`).
   - A `spec` ending in `requires run ensures` silently cancels `#![total]` / `#![never_panics]`.
   - `main`'s `always io` can invent phantom sessions in `own_calls` unless `Own`/`Kept` is used.
   - `rattle/tests/programs/variants.sh` demonstrates an OOM body (`vec::from_elem(0u8, !0); all.push(0)`) satisfying *any* `ensures`, even `#[total]`!
6. **No canonical resolved-contract printer:** As `rattle/docs/THREAT_MODEL_DETAILS.md#checking-what-a-contract-says` admits: *"No command prints what a clause resolves to, and an open goal repeats the clause's own text."* The only rigorous way today to audit a program's claim is manually writing a separate AnTT file proving `main-guarantee ≡ <handwritten claim>` by `refl` (as in `rattle/tests/programs/allowing/frugal/proofs/Guarantee.antt`), or running `antt-core --show` (`antt/docs/core-checker.md`) on raw AnTT core terms.
7. **Elaborator/tactic instability in specs:** `antt/docs/overview.md` warns that tactics (`search`), implicit arguments, instances, or `unfold` inside `specs/` or beneath axioms can resolve differently depending on library build order or cache state.

## 2. Technical Barriers & TCB / Soundness Checklist

- **Barrier 1 — Two-language cognitive gap (Rust surface vs cubical AnTT).**
  Readers fluent in Rust expect Rust lexical scoping, pattern-matching constants, wrapping/checked arithmetic, and `&&`/`||`/`==`. Clauses are raw AnTT (`rattle/logic/generated/src/Prelude.antt`), embedded inside Rust syntax with bespoke name-mangling (`T-Trait`, `types.window-LIMIT`, `x.old`/`x.new`).
- **Barrier 2 — Trustworthiness of any "pretty-printer" or spec summarizer.**
  An LLM-generated English summary of a contract is **untrusted** and easily fooled by homoglyphs, shadowed operators, or vacuous preconditions (`rattle/docs/THREAT_MODEL_DETAILS.md`). A trustworthy audit tool must operate on the **post-elaboration AnTT kernel term** (via `antt print --standalone` / `antt-core --show`), not the raw `.rt` source text!
- **Barrier 3 — Vacuity detection is undecidable in general, yet tractable for common bugs.**
  Checking whether a precondition `requires { P }` is satisfiable (non-vacuous) is undecidable in full dependent type theory, so a "pit of success" must combine **decidable syntactic/elaborated lints** (catching 90%+ of real traps) with **executable witness checks** (constructive inhabitance tests: prove `∃ args, P args` or run a property test).
- **Barrier 4 — Front-end miscompilation vs contract reading.**
  Even a crystal-clear contract only bounds the generated MIR (`rattle/compiler/lower/`, `rattle/compiler/elaborate/`). Without inspecting resolved method dispatch (see `rattle/tests/dialect/README.md#gotchas-in-lookup`) and resolved contract terms together, reviewers can misread which trait impl or constant a contract refers to.
- **Barrier 5 — Separating human-owned trust boundaries from agent-generated proofs.**
  As `mathwork/CLAUDE.md` demonstrates, verification fails socially when agents are allowed to silently edit specification files (`Statements/` or `specs/`) to make proofs pass. Rattle separates `src/` + `specs/` from `proofs/`, but contracts live inline in `src/*.rt` alongside implementation code, making PR diffs harder to review cleanly.

## 3. High-Leverage, Community-Feasible Steps (Without Frontier Models)

This is arguably the **single highest-leverage, most community-feasible** open question in OpenRattle: almost every improvement is pure static analysis, compiler diagnostics, or standalone auditing tooling that requires **no** frontier-model proof synthesis:

1. **`rattle audit-contracts` / Elaborated Contract Dumper & Linter (addresses Issue #24):**
   - Emit a deterministic, fully-qualified, macro-expanded, name-resolved representation of every contract (both at the `rattle/compiler/proving/statements/` level and via `antt-core --show` on the generated `crate.needs` / `main-guarantee`).
   - Implement **hard compiler warnings/errors** (opt-out only) for the exact catalog in `THREAT_MODEL_DETAILS.md#contracts-that-mislead`:
     - Any pattern binder whose identifier matches a `const`, `enum` variant, parameter, or `UPPER_CASE` convention (`Some LIMIT`, `Some Color::Red`, `Some 1u8`).
     - Any equality `≡` / `≢` whose operand type has an opaque/unit model (`Cell`, `Mutex`, `Atomic*`, `Waker`, `Weak`, C `fn` ptr).
     - Any tactic (`search`, `cc`), `unfold`, or implicit instance resolution inside `specs/` or `requires`/`ensures` (blocking the AnTT axiom-ambiguity hole from `antt/docs/overview.md`).
     - Any `.new` in a precondition, invariant, or starred clause (replacing the fragile text-only grep noted in `rattle/compiler/proving/statements/README.md` with a proper AST/elaborated check).
     - Any `spec` that silently drops `#![total]` or `#![never_panics]` without an explicit `#[partial]` / `#[may_panic]` marker.
     - Unicode confusables / non-ASCII identifiers in contracts outside an explicit allowlist of math operators (`≡`, `×`, `⊎`, `→`, `≤`, `≥`, `ℕ`, `ℤ`).
2. **Rust-flavored Spec Surface Subset (Pit of Success):**
   - Provide an opt-in, strictly typed Rust-expression spec syntax (`requires_rs { idx < self.len() && res == Some(LIMIT) }`) that desugars unambiguously into AnTT (`RattleGenerated.Prelude`) while forbidding raw AnTT pattern-binder footguns, silent saturating subtraction (requiring explicit `nat_sub` vs `int_sub`), and unchecked operators.
   - Keep full AnTT available for advanced mathematical specs (`specs/*.antt`), while 80% of everyday Rust contracts stay readable to any Rust engineer without AnTT fluency.
3. **Mandatory Non-Vacuity & Smoke-Execution Harness (addresses Issue #24 & Issue #31):**
   - Require (or provide a one-line macro `witness!`) a **non-vacuity witness** for every public `requires` clause: a concrete input proving `requires` is satisfiable (`∃ x, P x`) and a runnable test executing the compiled `NAME.verdict` binary so an immediately-OOMing/stack-overflowing binary (`variants.sh`) is caught automatically in CI.
4. **PR Spec-Diff Isolation (Mirroring `mathwork/CLAUDE.md` Rule 1):**
   - A lightweight CLI/GitHub Action (`openrattle spec-diff`) that extracts *only* signature + contract + `specs/` + `lemmas/` + `BUILD.bazel` (`axioms`, `unproved`) + `NAME.verdict.axioms` changes from a PR into a dedicated review artifact—so human reviewers never have to wade through `proofs/*.antt` or implementation churn, and CI blocks agent PRs that touch contracts without human approval.

## 4. Longer-Horizon Research & Lean 4 vs AnTT Prototyping

- **Lean 4 A/B prototype (`openrattle/lean/`):**
  - Mirror `mathwork/lean/`'s `Statements/` vs `Sanity/` split directly: in `openrattle/lean/OpenRattle/Statements/ContractModel.lean`, trusted definitions are isolated into a tiny, human-readable file and every structural property is sanity-checked in `OpenRattle/Sanity/ContractModel.lean` + `scripts/PrintAxioms.lean`.
  - **A/B Experiment (Lean 4 vs AnTT legibility & agent harness):** Take 5–10 representative specs from `rattle/examples/` (e.g., `exprc`, `zlib`, `vec`) and express their contract statements in (a) raw Rattle/AnTT, (b) the proposed Rust-flavored spec subset, and (c) pure Lean 4 `Statements/`. Measure human comprehension accuracy (can a Rust reviewer spot planted spec bugs like `Some LIMIT` or vacuous preconditions?) and smaller-model proof-generation pass rates (Issue #31).
- **Longer-horizon research:**
  - **Certified contract round-tripping:** Generate the human-readable spec view *from* the `antt-core`-checked kernel term via a verified/auditable decompiler, guaranteeing WYSIWYG ("What You Audit Is What Was Proved").
  - **Automated mutation testing of specifications:** Mutate function bodies (e.g., swap `<` to `<=`, return constant, drop a write) and check whether the contract still accepts the mutant—surfacing weak `ensures` clauses automatically.

## 5. Falsifiable Milestones

| Milestone | Verification Criterion |
|---|---|
| **M1 (Contract-Trap Corpus)** | Assemble a test suite of all 40+ misleading-contract patterns from `THREAT_MODEL_DETAILS.md#contracts-that-mislead` as negative test cases. |
| **M2 (Static + Elaborated Spec Linter)** | Build a linter catching ≥ 90% of the M1 corpus with < 5% false positives across `rattle/library/core`, `rattle/library/std`, and `rattle/examples/`. |
| **M3 (`openrattle spec-diff` & Non-Vacuity Gate)** | CI tool that extracts contract/spec/axiom diffs cleanly, verifies non-vacuity witnesses, and executes `NAME.verdict` to catch trivial-abort binaries (`variants.sh`). |
| **M4 (Rust-Surface Spec Subset)** | Prototype desugarer for Rust-like boolean/comparison/option contract expressions; validate with a blind human spec-bug-detection benchmark (Issue #24). |

## 6. Upstream Cross-References

- **Issue #24 (Spec review):** Directly addressed by M1–M4 (resolved-contract dumping, misleading-pattern linter, spec-diff isolation, and non-vacuity checks).
- **Issue #31 (Agent proof harnesses):** Agent harnesses become safe to run with non-frontier models *only* when the spec boundary is mechanically locked down (`spec-diff` + `PrintAxioms`-style audit + non-vacuity check), preventing agents from gaming contracts (`variants.sh`).
- **RFC 01 ([Effects](01-effects.md)) & RFC 05 ([Verified FFI](05-verified-ffi.md)):** Every misleading-contract bug is twice as dangerous on `extern` axioms, where a misleading `requires` silently assumes `False` (`THREAT_MODEL_DETAILS.md#with-foreign-code`).
