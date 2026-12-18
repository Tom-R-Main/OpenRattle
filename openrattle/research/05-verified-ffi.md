# RFC 05: Compositional Verified FFI

> **Upstream open question (`README.md`):** *"Calls to C take their declared contract as an axiom, and no theorem covers the resulting executable. Is there a way we can easily compose theorems across languages?"*

## 1. Current State in the Codebase

Rattle already supports calling C (`unsafe extern "C"`), calling Rust (`extern "Rust"` with generated shims via `rattle shims`), exporting `extern "C" fn` callbacks/libraries (`rattle_exports` + `rattle_join`), and cross-crate Rattle linking (`extern "Rattle"` + `#[unsafe(defines(path))]`). However, **the moment a binary touches foreign C/Rust code, its end-to-end executable theorem collapses**:

1. **Verdict degrades from `IsVerified + IsCompiledFrom` to `IsVerifiedBeside` (MIR-only):**
   - `rattle/logic/foreign/README.md` (`IsVerifiedBeside`): A foreign function has no MIR—it is modeled as an arbitrary Choice Tree assumed to satisfy its declared contract as an **axiom** (`NAME.verdict.axioms`).
   - `rattle/docs/THREAT_MODEL_DETAILS.md#with-foreign-code`: *"These programs are only verified down to MIR, so we also trust the backend's handling of them, the linker, libc and everything else in the executable."*
   - Even `rattle` itself suffers from this exact limitation! Because `rattle/compiler/antt/src/facade.rt` calls AnTT (written in Rust) as foreign code, `rattle`'s own verdict is the weaker MIR-only verdict with ~140 axioms (`rattle/docs/THREAT_MODEL_DETAILS.md#what-the-compilers-own-proofs-say`).
2. **Exported libraries (`rattle_join`) get zero verdict at all:**
   - `rattle/compiler/backend/abi/ffi/README.md#a-library` and `rattle/docs/THREAT_MODEL_DETAILS.md`: *"A program that foreign code calls needs [`proved = False`]. `rattle_join` always makes one, and checks no proof, even if its crate doesn't say `proved = False`."*
   - `IsVerifiedBeside` also refuses any program containing an `extern "C" fn`, a C function pointer call, or an `asm fn` alongside foreign imports (`rattle/compiler/backend/abi/ffi/README.md#what-is-proved`).
3. **Unchecked ABI, layout, memory, and runtime assumptions:**
   - `rattle/compiler/backend/abi/ffi/adapters/src/plan.rt` generates calling-convention adapters, and `rattle link --image image` stitches Rattle onto a system-linked executable/shared object (`libc`, `pthreads`, `--foreign-stack` 100 KiB default).
   - Foreign code's own memory, threads, system calls, and C constructors (`.init_array`) are **invisible** to `IsVerifiedBeside`'s trace.
   - `rattle/logic/foreign/README.md` notes that C handle types (`&Opaque`) have no forgery protection from `unsafe` code; only `extern "Rust"` opaque types are protected.
   - Layout compatibility is checked by an unverified test list (`ffi/README.md`), and does not look behind raw pointers or `NonNull`.
4. **Precedent inside the repo for compositional linking:**
   - `extern "Rattle"` (`rattle/compiler/backend/abi/ffi/README.md#rattle`, used by `rattle/library/global/src/lib.rt`) already demonstrates **abstract specification + late discharge at verdict time**—without axioms!
   - `rattle/logic/assembly/` + `rattle/logic/routines/` + `rattle/compiler/backend/refinement/assembly/specs/Follows.antt` already demonstrate **linking machine-code routines into a verified Rattle executable while preserving the full `IsBuiltWithRoutines` executable theorem!**

## 2. Technical Barriers & TCB / Soundness Checklist

- **Barrier 1 — Semantic impedance mismatch at the ABI boundary (the "Multi-Language Linking" problem).**
  Rattle's backend theorem `IsCompiledFrom` (`rattle/compiler/backend/refinement/linux/specs/Executable.antt`) proves refinement down to `x86-model/x86-user` (x86-64 machine instructions + x86-TSO memory + Linux 6.18 syscalls). Foreign code proved in another verifier (CompCert C, VST, RefinedC, Lean/Sail, Aeneas, Verus, Coq/Rocq) produces theorems in *different* source logics, memory models, and proof assistants. Composing them *without* hollowing out the executable theorem requires a **common target-level semantic currency**—specifically, x86-64 machine code on `x86-model/x86-user` (following DimSum / CompCertM / DimSum-style multi-language compositional refinement)!
- **Barrier 2 — Shared runtime & libc entanglement.**
  Today, linking even a single pure C leaf function (e.g., `crc32` or `strlen`) forces the entire binary onto the **hosted runtime**: `libc` starts the process, Rattle threads become `pthreads`, `exit` runs C destructors concurrently, and `rust_deps` pulls in Rust's `std` (megabytes of unverified code, `ffi/README.md#building`). You cannot prove an executable theorem over all of `glibc` + Rust `std`.
- **Barrier 3 — Re-entrancy, callbacks, and foreign concurrency.**
  If foreign code only computes on passed buffers (no callbacks, no foreign threads, no foreign syscalls), it behaves almost identically to an `asm fn` (`rattle/logic/routines/`). Once foreign code can call back into Rattle (`extern "C" fn`), spawn pthreads, or mutate global state, the cross-language simulation relation must support **mutual open-module refinement** (re-entrant calls, shared x86-TSO store buffers, and stack-frame interleaving).
- **Barrier 4 — Cross-verifier proof transport (Lean / Coq / CompCert ↔ AnTT).**
  Even if a C library is verified in CompCert or VST (Rocq) or a Rust crate is verified in Aeneas (Lean 4), translating a whole proof into AnTT is nontrivial—although `antt/mathlib/` already proves Lean-to-AnTT proof-term translation works at Mathlib scale!
- **Barrier 5 — Axiom soundness hazards on unverified FFI boundaries.**
  As `rattle/docs/THREAT_MODEL_DETAILS.md#with-foreign-code` emphasizes, a single misleading clause (`Some LIMIT`, `.new` on borrowed return, missing `requires*` on `*mut u8`, wrong `repr(C)` layout) turns an FFI axiom into `False`, voiding memory safety of the *entire* Rattle codebase.

## 3. High-Leverage, Community-Feasible Steps (Without Frontier Models)

The single biggest architectural insight sitting right inside the Rattle repository is: **separate "pure/leaf foreign machine code" from "hosted libc FFI"!**

1. **Tier 1 — Verified Pure-C / Verified-Machine-Code Linking via `logic/routines` (No `libc`, Keeps Executable Theorem!):**
   - Notice that `rattle/logic/routines/` (`IsVerifiedWith` + `IsBuiltWithRoutines`) *already* links external x86-64 machine-code routines into a Rattle executable **without `libc`**, **without `rattle_join`**, and **while preserving the full x86-64 executable theorem**!
   - A small, self-contained C or Rust leaf function (e.g., compiled with CompCert or `rustc --emit=obj` with `#![no_std]`, no syscalls, SysV ABI) is literally an `asm fn` whose machine bytes come from an external compiler + a proof against `x86-model/x86` (in Lean or AnTT)!
   - **Concrete community deliverable:** Build a bridge tool (`rattle-extern-routine`) that takes a standalone SysV-ABI `.o` function + a machine-code proof certificate (in AnTT or translated from Lean `x86-model/x86`) and links it through the *existing* `logic/routines` / `compiler/backend/refinement/assembly/` pipeline—achieving **true end-to-end cross-language executable verification** for pure C/assembly/crypto libraries without rewriting Rattle's backend!
2. **Tier 2 — Hardened Axiom-Boundary Verification & Static Layout Checking for Hosted FFI:**
   - For real-world hosted FFI where C/Rust code is *not* formally verified, close the highest-severity accidental soundness traps today:
     - Generate C headers (`cbindgen`-style) and Rust shims (`rattle shims`) with **compile-time static assertions** (`_Static_assert(sizeof(...) == ... && offsetof(...) == ...)`) checking *every* `#[repr(C)]` struct, field offset, and enum discriminant—including behind raw pointers and `NonNull`!
     - Run the [RFC 02](02-contract-legibility.md) misleading-contract linter **strictly (deny-by-default)** on every `extern` block.
     - Automatically synthesize **runtime contract-checking wrappers** (fuzzable/testable in dev builds) that assert every `extern` function's `ensures` and non-aliasing invariants against real C/Rust execution!
3. **Tier 3 — Process-Isolated Verified IPC ("Sandboxed FFI"):**
   - When calling large unverified C/Rust libraries (e.g., parsers, TLS, compression, AnTT itself), put them in a **separate OS process** communicating over a pipe/socket/shared-memory ring buffer.
   - Rattle's existing `IsVerified` + `IsCompiledFrom` + `always io` theorem **remains 100% intact** on the verified Rattle process with **zero foreign axioms**—treating the unverified helper as an untrusted external world! (Connects to [RFC 08](08-scaling-verification.md).)
4. **Tier 4 — Verified `rattle_exports` for Rattle-as-a-Library:**
   - Allow `rattle_join` to run verification on the Rattle crate first (emitting a **library MIR theorem** + explicit caller-obligation checklist for the C host: valid ABI values, default FP mode, stack room, no `longjmp`/unwind) instead of forcing `proved = False` unconditionally.

## 4. Longer-Horizon Research & Lean 4 vs AnTT Prototyping

- **Lean 4 A/B prototype (`openrattle/lean/`):**
  - `openrattle/lean/OpenRattle/Statements/ContractModel.lean` models Rattle's 5-level `TrustLevel` lattice (`unproved < mirWithAxioms < mirVerified < executableVerified < recheckedCore`), and `OpenRattle/Sanity/ContractModel.lean` proves `ffi_caps_composite_trust`: introducing even one `mirWithAxioms` dependency caps the whole program's trust at `mirWithAxioms`.
  - **Next Lean 4 experiment:** Model **two-language compositional refinement** directly over `x86-model/x86/lean` (`X86`)! Since `x86-model/x86` is *already* in Lean 4 (the source of truth!), prototype linking a Rattle-like verified function with a tiny CompCert/hand-verified x86-64 C function through a shared **SysV-ABI x86-64 machine-level specification** (preserving `X86User.Correct`), proving the composite binary satisfies the end-to-end executable claim without any foreign axioms.
- **Longer-horizon research:**
  - **Cross-checker certificate exchange:** Leverage `antt/mathlib/`'s Lean-to-AnTT translation pipeline (or a minimal semantic interface in `x86-model/x86/antt`) so proofs produced in Lean 4 (e.g., Aeneas for Rust, or `x86-model` Lean proofs for C/asm) can discharge `extern` obligations directly in AnTT.
  - **Compositional open-module backend refinement (DimSum / CompCertM for Rattle):** Upgrade `rattle/compiler/backend/refinement/` from whole-program `IsCompiledFrom` to open-module refinement over a shared x86-64/Linux-ABI interaction semantics, supporting verified re-entrant callbacks (`extern "C" fn`) and linking verified Rattle objects with CompCert-compiled C objects.

## 5. Falsifiable Milestones

| Milestone | Verification Criterion |
|---|---|
| **M1 (ABI Layout & Axiom Hardening Tool)** | Generate C `_Static_assert` + Rust shim layout checks and deny-by-default misleading-clause checks for all `extern` blocks; test against `rattle/tests/programs/assuming` and `rattle/compiler/antt/src/facade.rt`. |
| **M2 (Lean 4 Machine-Level Linking Prototype)** | Using `x86-model/x86-demo` + `openrattle/lean/`, prove end-to-end `X86User.Correct` for a binary combining two independently verified functions across a SysV-ABI boundary. |
| **M3 (Axiom-Free C Leaf via `logic/routines`)** | Compile a pure C leaf function (e.g., CRC32 or SHA-256 block), prove its emitted x86-64 bytes against `logic/assembly` / `x86-model`, and link it into a Rattle binary with a full `IsBuiltWithRoutines` executable verdict (zero `NAME.verdict.axioms`). |
| **M4 (Checked `rattle_exports` Mode)** | Enable proved library builds under `rattle_join` that emit a verified crate theorem + generated C-caller precondition header instead of forcing `proved = False`. |

## 6. Upstream Cross-References

- **RFC 02 ([Contract Legibility](02-contract-legibility.md)) & Issue #24:** Hardening `NAME.verdict.axioms` against misleading clauses is urgent because a single bad FFI axiom voids memory safety.
- **RFC 09 ([Incremental Adoption](09-incremental-adoption.md)):** Verified `rattle_exports` (M4) and safe `extern "Rust"` / C boundaries are the primary vehicle for adopting Rattle inside existing Rust, JS, JVM, and .NET codebases.
- **RFC 08 ([Scaling Verification](08-scaling-verification.md)):** Process-isolated verified IPC turns unverified FFI into a formally bounded external-world interaction.
