# RFC 03: Abort-Freedom with Stack & Heap Resource Bounds

> **Upstream open question (`README.md`):** *"Rattle's semantics model stack and heap overflows but currently don't provide a mechanism to rule them out. How should resource bounds look in contracts and get passed to the optimizing backend?"*

## 1. Current State in the Codebase

This is the single most striking caveat in Rattle's entire threat model (`rattle/docs/THREAT_MODEL.md`, `rattle/docs/THREAT_MODEL_DETAILS.md`, `rattle/compiler/backend/refinement/DETAILS.md`):

> *"The compiler's theorem allows a stack overflow at any call, even when the stack has room. So an executable that reports one at once satisfies it. There is no way to state or prove a program's stack requirements."*

Inspecting the exact semantics and backend files reveals *why* this gap exists across four distinct abort sources:

1. **Stack overflow (`Room.for_frame`, `Room.for_scope`):**
   - In `rattle/logic/semantics/denotation/src/Operations.antt`, `Builtin.reserve : Room → Builtin` allows non-deterministic abort for `for_frame`, `for_tables`, and `for_scope size`.
   - `rattle/compiler/backend/refinement/behavior/src/Behavior.antt` and `Budget.antt` intentionally erase exact stack sizes between MIR and x86-64 because frame sizes vary drastically across backends:
     - `rattle/compiler/backend/README.md` notes that a proved dev build took **3x** more stack than an unproved dev build, and a proved baseline build **>10x** more, while O3 can overflow at recursion depth ~100 because specialized functions reserve frame space for all branches!
     - `rattle/compiler/backend/passes/optimize/src/waves/measure.rt` computes a heuristic frame estimate (`src/checks/`), but *"a limit on its frame is only a heuristic"* and is not reflected in `IsCompiledFrom`.
   - On x86-64 Linux, `rattle/compiler/backend/refinement/DETAILS.md` documents that hitting a guard page is treated as a crash, so the backend inserts explicit stack checks that die with `SIGTRAP`, and `vDSO __vdso_clock_gettime` is assumed to use `≤ 4088` bytes of stack.
2. **Heap overflow (`AbortKind.heap_overflow`):**
   - Partially addressable *today*! `rattle/logic/generated/src/Prelude/Allowed.antt` defines `runs_out_of_heap`, and `rattle/tests/programs/allowing/frugal/` demonstrates ruling out `heap_overflow` by using `try_` allocation methods (`try_push`, `Box::try_new_in`) and banning `runs_out_of_heap` in `main`'s limit (`rattle/logic/guarantees/src/Limit.antt`).
   - **However**, even with `runs_out_of_heap` banned, an allocator is still permitted to return `Err` arbitrarily (`rattle/library/std/README.md`), and `IsCompiledFrom` only bounds memory/mappings/threads as *cumulative totals over the whole run*, not high-water marks (`rattle/compiler/backend/refinement/DETAILS.md`). Meanwhile, `x86-model/x86-user/lean/X86User/Linux/Mm/Allocator.lean` (`Allocator.grantingUpTo`) *already* models a kernel allocator guaranteed to grant requests within explicit page/commit/map-count bounds!
3. **Witness-table overflow (`Room.for_tables`, `table_space`):**
   - Because Rattle compiles generic functions without mandatory monomorphization (`rattle/compiler/backend/abi/tables/`), executables reserve a fixed 256 MiB address-space region (`table_space`) for runtime witness/layout tables, which are never freed (`rattle/docs/REFERENCE.md`). `IsCompiledFrom` allows `table_overflow` at any table creation.
4. **Type-depth / layout overflow (`type_overflow`, `--max-type-depth`):**
   - Generic recursion can construct arbitrarily nested types at runtime; exceeding `max_type_depth` (default 128) or `target.max_type_size` aborts with `type_overflow` (`rattle/logic/guarantees/README.md`), and `CompilationConfig` parameterizes `IsVerified`.

## 2. Technical Barriers & TCB / Soundness Checklist

- **Barrier 1 — Optimization transforms frame sizes unpredictably.**
  In `rattle/compiler/backend/passes/optimize/`, `inline`, `specialize`, `split`, `promote`, and `codegen/optimizing/` register allocation/spilling change per-function stack frame size *after* MIR verification. If a source contract states a concrete byte bound (`stack ≤ 4096`), either:
  - the backend must be **constrained** to emit frames fitting a compiled budget (failing compilation if it spills too much), OR
  - MIR contracts prove a **parametric/symbolic** bound (e.g., call-depth + local-size formula) and the backend emits a **machine-checked certificate** proving the compiled call graph's concrete x86-64 frame sum fits `ulimit -s` / `stack_size`!
- **Barrier 2 — Higher-order calls, `dyn Trait`, closures, and mutual recursion.**
  Compositional stack bounding over direct, non-recursive call graphs is linear algebra; indirect calls (`fn`, `dyn Trait`, closures) require stack bounds in function/trait types (just like `CallsEnd` / `CallsNeverPanic` in `rattle/compiler/proving/statements/README.md`), and recursive functions require a recursion-depth bound in `requires` (reusing the termination measure!).
- **Barrier 3 — Non-monomorphized generics & `table_overflow` / `type_overflow`.**
  A function with `#[no_runtime_tables]` (or a whole-program O3 build where every reachable generic is specialized) can eliminate `Room.for_tables` and `type_overflow` entirely—whereas open shared generics fundamentally require bounding the number of distinct dynamic type instantiations.
- **Barrier 4 — Heap high-water mark vs total-allocation refinement.**
  In `rattle/compiler/backend/refinement/DETAILS.md`, `IsCompiledFrom` currently permits an executable to never unmap pages or keep 2 ended threads cached. Proving heap-allocation *success* (not just abort-freedom via `try_*`) requires strengthening the allocator/backend refinement to track **live peak memory** and connecting it to `x86-user`'s `Allocator.grantingUpTo`.
- **Barrier 5 — Rewriting `IsCompiledFrom` and O3 refinement proofs.**
  Changing `Behavior.antt` and `rattle/compiler/backend/codegen/optimizing/`'s refinement proofs is a massive AnTT engineering effort. Any incremental design must avoid invalidating the existing O3 proofs until a validated contract interface exists.

## 3. High-Leverage, Community-Feasible Steps (Without Frontier Models)

A brilliant structural insight unlocks **real stack-overflow-freedom guarantees today without rewriting the O3 backend proofs**: **decouple symbolic call-depth verification (MIR) from concrete frame-size certification (post-codegen)!**

1. **Stage 1 — Post-Codegen Certified Stack Bound Checker (Binary/MIR-level, Zero Backend Proof Rewrite!):**
   - For non-recursive (or bounded-recursion) programs with no indirect recursion:
     - Read the actual emitted frame sizes from `rattle/compiler/backend/codegen/{baseline,quick,optimizing}/` (every prologue already computes an exact constant `sub rsp, frame_bytes` + stack-check threshold!).
     - Combine with the call graph (or MIR-proved recursion-depth bounds for `#[total]` functions) to compute a worst-case stack usage bound `W` bytes.
     - Emit a small, independently checkable certificate showing `W + thread_overhead + vdso_max(4088) ≤ stack_size`!
   - *Why community-feasible:* Directly checks the compiled x86-64 frames emitted by the *existing* backend; catches O3 inlining/spilling regressions at compile time (turning silent runtime `SIGTRAP` into a build error) without needing a frontier model to re-prove O3 register allocation.
2. **Stage 2 — Surface `#[stack_bound(B)]` / `#[no_heap_abort]` Contract Sugar:**
   - Standardize the existing `frugal` pattern (`runs_out_of_heap` ban + `try_*` APIs) into an ergonomic attribute `#[no_heap_abort]` (building on [RFC 01](01-effects.md)).
   - Add an optional `recursion_depth { D }` annotation (reusing `proofs/Invariants.antt`'s existing termination measure `f-size`!) so MIR proofs already establish a bound on dynamic call depth.
3. **Stage 3 — Monomorphization-Complete ("Static Tables") Mode for O3 Whole-Program Builds:**
   - In `whole_program = True` builds (where `passes/optimize/` already specializes reachable generics), add a check verifying that zero runtime `for_tables` / `type_overflow` sites remain reachable, immediately eliminating two of the four abort classes for embedded/kernel/critical binaries (connecting directly to [RFC 06](06-kernel-development.md)).
4. **Stage 4 — Wire `Allocator.grantingUpTo` from `x86-user` into a Small Demo Benchmark:**
   - Prototype an end-to-end "guaranteed no OOM" proof on a small `rattle/examples/` binary (e.g., `exprc` or a fixed-arena `zlib` decompressor using `library/arena/` or `library/bump/`) where heap usage is statically bounded by input length.

## 4. Longer-Horizon Research & Lean 4 vs AnTT Prototyping

- **Lean 4 A/B prototype (`openrattle/lean/`):**
  - `openrattle/lean/OpenRattle/Statements/ContractModel.lean` already introduces `StackBound` (`bounded (bytes : Nat) | unbounded`), `StackBound.add`, `Contract.AbortFree`, and `VerifiedCall.stack_compat`.
  - `openrattle/lean/OpenRattle/Sanity/ContractModel.lean` already proves:
    - `stackBound_add_assoc`, `stackBound_add_mono`,
    - `chainStackBound_bounded`: any call chain with frame overheads `frames` ending in `bounded leaf` has exact bound `bounded (sumFrames frames + leaf)`,
    - `verifiedCall_callee_abortFree`: abort-freedom (`NeverPanics ∧ HeapAbortFree ∧ StackBounded`) propagates compositionally through `VerifiedCall`.
  - **Next Lean 4 experiment:** Extend `ContractModel.lean` with **parametric frame-cost polynomials** (`FrameCost = Nat → Nat`, parameterized by a backend-supplied per-function frame map `φ : FnId → Nat`) and prove a **decoupled refinement theorem**:
    > *If MIR proves `DepthBound f d` and the backend certifies `∀ g ∈ reachable(f), frameSize(g) ≤ φ(g)` and `evalBound(d, φ) + overhead ≤ stack_limit`, then the compiled x86-64 machine never executes `SIGTRAP` stack overflow!*
  - This directly tests the two-stage architecture in Lean 4 (~200 LOC) before proposing any change to `rattle/compiler/backend/refinement/behavior/src/Budget.antt`.
- **Longer-horizon AnTT research:**
  - Integrate **CompCert-style certified stack-usage preservation** (cf. Carbonneaux et al. / CompCert `Stacking` stack-bound proofs) into `rattle/compiler/backend/refinement/function/` so `IsCompiledFrom` rules out `SIGTRAP` unconditionally when `budget ≤ stack_size`.
  - Extend MIR contracts with **amortized / live-memory potential** (cf. RaML / Iris time & space credits) so `Heap` and `Arena` allocators prove concrete peak-memory bounds without banning `Vec` growth.

## 5. Falsifiable Milestones

| Milestone | Verification Criterion |
|---|---|
| **M1 (Lean 4 Decoupled Bound Theorem)** | Prove the parametric MIR-depth + backend-frame-certificate composition theorem in `openrattle/lean/` (`lake build` + clean `PrintAxioms.lean`). |
| **M2 (Static Frame & Call-Graph Analyzer)** | Build a standalone post-codegen analyzer over Rattle's emitted objects/x86-64 functions that computes exact worst-case stack bounds for non-recursive binaries (`exprc`, `zlib`) and fails CI if bounds exceed `stack_size`. |
| **M3 (`#[no_heap_abort]` + Static-Tables Gate)** | Verify a non-trivial arena-backed binary (`zlib` or `exprc`) has zero reachable `heap_overflow`, `for_tables`, and `type_overflow` aborts in `whole_program = True` mode. |
| **M4 (Verified `IsCompiledFrom` Stack Clause)** | Extend `rattle/compiler/backend/refinement/behavior/src/Budget.antt` + baseline backend proof first (smallest backend!) to eliminate spurious stack overflow from `IsCompiledFrom` when a certified bound holds. |

## 6. Upstream Cross-References

- **RFC 01 ([Effects](01-effects.md)):** `runs_out_of_heap` is already an `Effect`; `stack_overflow` / `table_overflow` / `type_overflow` naturally join the unified effect/resource surface.
- **RFC 06 ([Kernel Development](06-kernel-development.md)):** Kernel code (with tiny fixed 4–16 KiB kernel stacks and no virtual-memory demand growth) *cannot* accept a theorem that allows stack overflow at any call; M2–M4 are hard prerequisites for verified kernel development.
- **RFC 02 ([Contract Legibility](02-contract-legibility.md)):** Closing the `variants.sh` OOM/stack-overflow vacuity loophole directly makes contracts far more trustworthy to human reviewers.
