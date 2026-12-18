# OpenRattle Lean 4 A/B Prototyping Scaffold

A zero-dependency pure Lean 4 Lake project pinned to `leanprover/lean4:v4.35.0`.

## Purpose

Rattle's full logic (`rattle/logic/`), compiler (`rattle/compiler/`), and AnTT proof assistant (`antt/`) total millions of lines of code and require expensive full rebuilds whenever the trusted logic changes (`rattle/logic/README.md`). Meanwhile, open-source contributors and non-frontier models benefit from a fast, zero-dependency metatheory sandbox where proposed designs for Rattle's 10 open questions can be formalized, stress-tested, and A/B-compared against AnTT before porting into `rattle/logic/`.

This scaffold follows the trust-boundary discipline of `mathwork/lean/`:

1. **Human-owned trusted definitions** live exclusively in `OpenRattle/Statements/`. Do not edit `Statements/` silently: changing a definition changes the meaning of every theorem built on it.
2. **Sanity proofs** live in `OpenRattle/Sanity/` and prove structural invariants of the definitions (monotonicity, compositionality, impossibility/cap theorems) to catch vacuous or buggy specifications early.
3. **Axiom audit** lives in `scripts/PrintAxioms.lean`. Every theorem must depend only on standard Lean axioms (`propext`, `Classical.choice`, `Quot.sound`) or zero axioms — never `sorryAx`, `Lean.ofReduceBool`, `native_decide`, `bv_decide`, `unsafe`, `@[extern]`, `implemented_by`, or custom axioms.

## Build & Verify

```bash
cd openrattle/lean
lake build
lake env lean scripts/PrintAxioms.lean
```

Because this project has **zero external dependencies** (no Mathlib download required), a cold build completes in a few seconds on any machine with Lean `v4.35.0` installed via `elan`.

## Layout

| Path | Role |
|---|---|
| `lean-toolchain` | Pins `leanprover/lean4:v4.35.0` (matches locally installed toolchain and `lake comparator` support). |
| `lakefile.toml` | Pure Lean 4 Lake package definition (`OpenRattle`). |
| `OpenRattle.lean` | Root library entrypoint. |
| `OpenRattle/Statements/ContractModel.lean` | Human-owned trusted calculus modeling Rattle's `Effect` / `EffectSet` / `Allowance` (`rattle/logic/descriptions/src/Mode.antt`), `Termination`, proposed `StackBound` (RFC #03), `TrustLevel` ladder (`rattle/docs/THREAT_MODEL_DETAILS.md`), and compositional `VerifiedCall`. |
| `OpenRattle/Sanity/ContractModel.lean` | Sorry-free, zero-custom-axiom sanity proofs covering effect monotonicity, allowance ordering, `#[total]` → `#[never_panics]` + `NoSyscalls`, stack-bound call-chain algebra, FFI trust-level capping (`ffi_caps_composite_trust`), and `VerifiedCall` transitivity & abort-freedom preservation. |
| `scripts/PrintAxioms.lean` | Prints `#print axioms` for every sanity theorem to verify zero hidden axioms or holes. |

## Hygiene Rules

Forbidden anywhere under `openrattle/lean/`:
- `sorry`, `admit`
- `native_decide`, `decide +native`, `bv_decide`
- custom `axiom`, `opaque`, `@[extern]`, `implemented_by`, `unsafe`
- `set_option maxHeartbeats 0`

## Trust Model Mapping (`ContractModel.TrustLevel` vs OpenRattle Ledger)

`OpenRattle.ContractModel.TrustLevel` is a **5-rung Rattle compilation-pipeline model** (`unproved < mirWithAxioms < mirVerified < executableVerified < recheckedCore`), which is distinct from OpenRattle's **6-rung operational ledger ladder** (`OPENRATTLE.md`):

| `ContractModel.TrustLevel` (Rattle artifact verdict) | Nearest OpenRattle Ledger Rung(s) | Notes |
|---|---|---|
| `unproved` | `unproved` / `local-check` | No proof verdict (`proved = False`, `--unproved`, `rattle_join`). |
| `mirWithAxioms` | `fast-kernel` / `fresh-cache-fast` (with `NAME.verdict.axioms`) | Foreign-code MIR verdict only; backend/linker/libc unverified. |
| `mirVerified` | `fast-kernel` / `fresh-cache-fast` | Pure MIR verdict without backend refinement. |
| `executableVerified` | `fast-kernel` / `fresh-cache-fast` | Full `IsBuiltFrom` executable verdict via `rattle` (`kernels/judge`). |
| `recheckedCore` | `verified-kernel-aeneas` | Rechecked via Linux `antt-core` (`kernels/proved`, second check; Lean proof unpublished). |
| *(N/A — Lean 4 artifacts only)* | `lean-checked` | Applies exclusively to Lean 4 developments (`openrattle/lean/`, `x86-model/`), **not** Rattle `.rt` binaries. |

## Lean 4 vs AnTT A/B Workflow

When prototyping a solution to any of the 10 open questions in `openrattle/research/`:
1. **Model the core calculus in `openrattle/lean/`** (under a new `OpenRattle/Statements/<Topic>.lean` + `OpenRattle/Sanity/<Topic>.lean`), prove adequacy/compositionality lemmas, and audit with `PrintAxioms.lean`.
2. **Test counterexamples and edge cases** in Lean 4 (where independent checkers like `leanchecker` and `nanoda` exist, and rebuilds take ~2s).
3. **Port the validated design into AnTT** under `rattle/logic/` (or a standalone `rattle_logic` crate) once the definitions survive sanity checks and barrier analysis.
