# RFC 01: Surface Effect System

> **Upstream open question (`README.md`):** *"Contracts can say which system calls a function makes and whether it may panic or fail to terminate, but each statement has its own mechanism. Can we unify these with an effect system in the surface language?"*

## 1. Current State in the Codebase

Rattle already has a surprisingly expressive **semantic** effect layer in AnTT, but its **surface syntax** is split across at least six separate, partially incompatible mechanisms:

| Surface mechanism | Where defined / desugared | Semantic target |
|---|---|---|
| `#[never_panics]`, `#[total]`, `#[partial]`, `#![total]`, `#![never_panics]` | `rattle/compiler/proving/statements/README.md`, `rattle/compiler/proving/descriptions/` | Desugared to `partial` / `total_if` triples with `panics_only_if (bounds-panic call)` and `bounds-end call` (`rattle/logic/descriptions/src/Mode.antt`). |
| `total_if { T }`, `panics_only_if { K }` | `rattle/compiler/proving/statements/README.md` | Not desugared via `descriptions`; handled directly by the statement generator and prover. |
| `#[unconfined]` and unconfined crates (`#![dialect(Rust)]` / `.rs` root) | `rattle/compiler/resolve/src/definitions.rt`, `rattle/logic/README.md` | Encoded as **signature-level permissions** (exiting and unlogged IO), distinct from triple effect predicates. |
| `spec { λ run. limited_to (λ _ _. E) this-clauses run }` | `rattle/logic/generated/src/Prelude/Allowed.antt`, `rattle/logic/descriptions/src/Mode.antt` | Intersects `clauses.allows` via `both_over` / `in_both` over `Effects = Builtin → Type 𝓁` (`panics`, `system_calls`, `call_named`, `call_on`, `spawns`, `futexes`, `maps_pages`, `unmaps_pages`, `runs_out_of_heap`). Provisional. |
| Crate-wide `specs/Allows.antt` (`Allowance`) | `rattle/logic/descriptions/src/Mode.antt` (`no_more`, `heap_aborts`, `fallible_allocations`, `allocations`, `calling`, `unrestricted`) | Path-prefix table checked by `-effects` / `-allowed` goals; skips `main`, `async`, foreign, `dyn` methods, and functions with IO contracts (`rattle/compiler/proving/statements/README.md`). Provisional. |
| `requires io`, `always io`, `ensures io` | `rattle/logic/descriptions/src/Io/`, `rattle/library/std/specs/System/Io.antt` | Starred separation-logic clauses owning session 0 of the syscall log. Explicitly documented in `rattle/logic/README.md` as *"a placeholder for a design that is still to come."* |

Key concrete facts from `rattle/logic/semantics/denotation/src/Operations.antt` and `rattle/logic/guarantees/src/Limit.antt`:
- `Builtin` enumerates `abort AbortKind`, `on_world Request`, `reserve Room`, `spawn Invocation ℕ`, and `system_call String (List Value)`.
- Only `main`'s limit reaches the executable theorem `IsVerified` / `IsCompiledFrom` (`rattle/compiler/backend/refinement/linux/lemmas/Limit.antt`), and even there it covers only system calls, panics, and heap aborts—not `maps_pages`, `spawns`, or `futexes`, and not runtime-internal calls (`sysinfo`, `getrlimit`, `mremap`, `madvise`, `pwritev2` for panic reports).
- A limited caller cannot call any function whose exported triple uses an unlimited fold (such as default `Drop` impls or plain-clause functions without a limit), causing an all-or-nothing friction cliff (`rattle/logic/README.md`).

## 2. Technical Barriers & TCB / Soundness Checklist

Before designing a surface effect system, any proposal must clear five barriers:

- **Barrier 1 — Three orthogonal semantic axes cannot be naively flattened.**
  1. *Operation permissions* (`Effects = Builtin → Type 𝓁`): first-order/predicate filter on individual `Builtin` steps (what a call may *attempt*).
  2. *Termination & debt/liveness accounts* (`total`, `total_if`, `acquiring`, `releasing`, `partial_triple` in `rattle/logic/generated/src/Prelude/{Acquiring,Locks}.antt`): relational/well-founded obligations over fair schedules and lock levels.
  3. *Trace/session ownership* (`requires/always/ensures io`, `File`/`StdinSession`): separation-logic resources governing *which* syscalls happened and in what order.
  Collapsing all three into a single syntactic row without preserving their semantic separation would break `rattle/logic/contracts/` adequacy (`IsAdequate`).
- **Barrier 2 — Generic polymorphism and `dyn` erasure.**
  Today `bounds-panic`, `bounds-end`, and `m-allows` are synthesized ad-hoc per trait bound (`rattle/compiler/proving/statements/README.md`), and `dyn Trait` erases effect polymorphism into a fixed contract at coercion time. A surface effect system needs effect polymorphism (`fn map<E>(f: impl Fn() with E) with E`) that lowers cleanly into Rattle's existing single-compilation-of-generics model (`rattle/compiler/backend/abi/tables/`) without adding runtime witness overhead.
- **Barrier 3 — TCB expansion in the untrusted front end.**
  Because Rattle's front end (`rattle/compiler/resolve/`, `typeck/`, `proving/statements/`) is **trusted** (`rattle/docs/THREAT_MODEL.md`), any complex effect inference or implicit effect defaulting (like `unconfined_by_default` in `.rs` roots) risks silently weakening contracts (`rattle/docs/THREAT_MODEL_DETAILS.md#contracts-that-mislead`).
- **Barrier 4 — Backward compatibility with `#[dialect(Rust)]` and `std`.**
  Existing `library/core` and `library/std` rely on `specs/Allows.antt` (`fallible_allocations` for `Global`) and `#[unconfined]` on IO primitives. Changing the underlying logic (`rattle/logic/`) triggers a full compiler rebuild (`rattle/logic/README.md`).
- **Barrier 5 — Interaction with `reserve Room` (stack/table/type overflows).**
  `Operations.antt` includes `reserve : Room → Builtin`, yet `Allowed.antt` cannot ban `reserve` (`rattle/logic/README.md`). Unifying effects must leave a clean slot for resource bounds (see [RFC 03](03-resource-bounds.md)).

## 3. High-Leverage, Community-Feasible Steps (Without Frontier Models)

Because we do not have Anthropic's unreleased frontier models to simultaneously refactor 180k+ lines of AnTT logic and the compiler's proof generator, the highest-leverage path is **surface unification over the existing AnTT semantics first**:

1. **Pure surface sugar (`with [...]` effect clauses) compiling to existing `limited_to` + `total_if` + `panics_only_if`:**
   - Define a small, explicit surface grammar, e.g.:
     ```rattle
     fn parse(buf: &[u8]) -> Result<Msg, Err>
         with !panic, !heap_abort, !io, total
     ```
     that desugars deterministically in `rattle/compiler/proving/statements/` to the exact existing `Mode.antt` / `Allowed.antt` combinators (`in_both`, `all_but`, `panics_only_if`, `total_if`).
   - *Why community-feasible:* Zero changes to `rattle/logic/` or `rattle/compiler/backend/`. A human engineer + standard coding models can implement the parser/desugarer and verify every lowered AnTT statement with `antt-core --show` and golden tests.
2. **Replace `specs/Allows.antt` string-prefix matching with module-level attributes (`#![allow_effects(...)]`):**
   - `specs/Allows.antt` currently matches paths by fragile strings (`"vec::impl-Vec-T-A"`, numbered impls `impl-S-2`) that silently mis-target items (`rattle/docs/THREAT_MODEL_DETAILS.md`). Moving allowances into AST attributes resolved by `rattle/compiler/resolve/` eliminates an entire class of misleading contracts while emitting the exact same `Allowance` lattice.
3. **Audit & standardize `library/core` and `library/std` effect annotations:**
   - Several std functions (`spawn`, `join`, `Box::pin`) currently lack limits (`rattle/library/std/README.md`), blocking effect-limited callers. Cataloguing and annotating them is straightforward, mechanically checkable work.
4. **Effect-diff linter in CI (`openrattle` tooling):**
   - Build a standalone checker (paired with [RFC 02](02-contract-legibility.md)) that prints the resolved effect set of every public function in a crate so a `spec` clause cannot silently cancel `#![total]` or `#![never_panics]`.

## 4. Longer-Horizon Research & Lean 4 vs AnTT Prototyping

- **Lean 4 A/B prototype (`openrattle/lean/`):**
  - `openrattle/lean/OpenRattle/Statements/ContractModel.lean` already models Rattle's `Effect`, `EffectSet`, `Allowance`, `Termination`, and `VerifiedCall` subsumption, with zero-axiom sanity theorems in `OpenRattle/Sanity/ContractModel.lean` (`allowance_le_permits`, `allowance_allocations_le_calling`, `total_implies_never_panics`, `total_implies_no_syscalls`, `verifiedCall_trans`).
  - **Next Lean 4 experiment:** Extend `ContractModel.lean` with **effect-polymorphic higher-order functions** (effect variables `ε`, bounded quantification `ε ⊆ E`, and `dyn` existential erasure) and prove effect soundness + principal effect inference in ~300 LOC of pure Lean 4 before touching `rattle/compiler/proving/statements/`.
- **Longer-horizon AnTT research:**
  - Replace the placeholder `requires/always/ensures io` with **capability-indexed algebraic effect sessions** so multi-threaded IO and passed `File` handles compose without restricting contracts to single-threaded session 0 (`rattle/logic/README.md`).
  - Carry `maps_pages`, `spawns`, and `futexes` limits through `rattle/compiler/backend/refinement/linux/lemmas/Limit.antt` into `IsCompiledFrom`.

## 5. Falsifiable Milestones

| Milestone | Verification Criterion |
|---|---|
| **M1 (Lean 4 prototype)** | Formalize effect polymorphism (`∀ ε ⊆ E`) + trait-bound effect propagation in `openrattle/lean/`, prove monotonicity & compositionality with `lake build` + clean `PrintAxioms.lean`. |
| **M2 (Desugaring RFC + Golden Tests)** | Implement `with [...]` surface syntax lowering to existing `Allowed.antt` / `Mode.antt` terms; verify 100% behavioral equivalence on `rattle/tests/programs/allowing/` with zero `rattle/logic/` edits. |
| **M3 (Eliminate stringly-typed `Allows.antt`)** | Replace string-prefix lookup in `rattle/compiler/proving/statements/` with resolved item IDs; add regression tests proving renamed/reordered impls cannot silently escape limits. |
| **M4 (IO Capability Unification)** | Prototype multi-threaded session-typed IO effects in Lean 4, then port to `rattle/logic/descriptions/src/Io/`. |

## 6. Upstream Cross-References

- **Issue #24 (spec review):** Misleading interactions between `spec`, `#![total]`, `#![never_panics]`, and `specs/Allows.antt` directly motivate unifying effect syntax with readable, canonical resolved output (see [RFC 02](02-contract-legibility.md)).
- **RFC 03 ([Resource Bounds](03-resource-bounds.md)):** `runs_out_of_heap` is already in `Allowed.antt`; stack/table/type bounds should plug into the same surface `with [...]` / resource-effect lattice.
