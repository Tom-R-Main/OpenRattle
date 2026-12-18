# OpenRattle Technical Research Roadmap

This directory contains OpenRattle's systematic technical research roadmap for all **10 open questions** listed in upstream Rattle's [`README.md`](../../README.md#open-questions).

Every RFC is grounded in **verified repository paths** across `rattle/`, `antt/`, and `x86-model/`, follows `mathwork`'s **barrier-checklist + falsifiable-milestone** discipline, and is explicitly framed around our real-world resource constraint:

> **Key Framing — No Unreleased Frontier Models:** Upstream Rattle and AnTT were built and audited using Anthropic's internal frontier models. OpenRattle's roadmap deliberately separates **(a) high-leverage engineering & verification wins achievable today** by human contributors + open/available coding models from **(b) longer-horizon research**, and uses a **zero-dependency Lean 4 prototyping scaffold** ([`openrattle/lean/`](../lean/README.md)) to validate metatheory in ~2 seconds before touching 13M+ LOC of Rattle/AnTT.

---

## Ranked Priority Matrix (Start Here!)

Ranked by **Community Leverage × Open-Model Feasibility ÷ Effort**, recommending the execution order that maximizes stability, trust, and real-world adoption first:

| Priority | RFC | Open Question | Effort | Community Leverage | Open-Model Feasibility | Why This Rank? |
|---:|---|---|---|---|---|---|
| **P0 (1)** | [02-contract-legibility.md](02-contract-legibility.md) | **Contract legibility & "pit of success"** | Low–Med | **Critical** | **Very High** | Pure static analysis, elaborated-contract dumping (`antt-core --show`), non-vacuity checks, and `spec-diff` PR isolation. Immediately closes 40+ documented misleading-contract traps (`THREAT_MODEL_DETAILS.md`) and makes **Issue #24** & **Issue #31** agent harnesses safe! |
| **P0 (2)** | [10-toolchain-and-packages.md](10-toolchain-and-packages.md) | **Toolchain, non-Bazel builds & packages** | Med | **Critical** | **Very High** | Pure systems engineering: reproducible builds (**Issue #13**), standalone `Rattle.toml` driver with JSON goal output (**Issue #31**), `TODO(crate-ids)` fix, Windows reserved/illegal filename fix (**Issue #42**: `con.rs`, `Names/Con.antt`, `pushout_iso*.antt`) plus `third_party/` symlink handling, and content-addressed caching without stale-cache holes. Unblocks every contributor! |
| **P1 (3)** | [01-effects.md](01-effects.md) | **Surface effect system** | Low–Med | **High** | **High** | Stage 1 is pure front-end sugar (`with [...]`) lowering to *existing* `Allowed.antt` / `Mode.antt` combinators + replacing fragile stringly-typed `specs/Allows.antt`—zero `rattle/logic/` rewrite required! |
| **P1 (4)** | [09-incremental-adoption.md](09-incremental-adoption.md) | **Incremental adoption (Rust, JS, JVM, .NET)** | Med | **Very High** | **High** | Unlocking proved `rattle_exports` (`#[never_panics]` C-ABI libraries), a Cargo `build.rs` bridge (`rattle-build`), `rustc`-vs-`rattle` dialect differential testing, and checked JS/Panama/.NET bindings lets real projects adopt Rattle one critical crate at a time. |
| **P1 (5)** | [03-resource-bounds.md](03-resource-bounds.md) | **Abort-freedom (stack & heap bounds)** | Med–High | **High** | **Med–High** | Decoupling **MIR call-depth proofs** from a **post-codegen x86-64 frame-size certificate** gives real stack-overflow freedom *without* immediately rewriting O3 refinement proofs, closing the `variants.sh` vacuity loophole and unblocking kernel work! |
| **P2 (6)** | [05-verified-ffi.md](05-verified-ffi.md) | **Compositional verified FFI** | Med–High | **High** | **Medium** | Near-term wins: static C/Rust layout assertions + deny-by-default axiom linting, plus linking pure C leaf `.o` functions through the *existing* `logic/routines` (`IsBuiltWithRoutines`) pipeline with zero `libc` and zero axioms! |
| **P2 (7)** | [07-more-targets.md](07-more-targets.md) | **More targets (ARM64, RISC-V, macOS, Windows)** | High | **High** | **Medium** | Clear two-tier split: Tier-2 MIR-verified `aarch64-darwin` (building on **PR #3** arm64 Mach-O) + macOS AnTT immediately unblocks Apple Silicon developers; `riscv64-linux` (via Sail → Lean 4) is the most tractable second Tier-1 executable-verified target. |
| **P2 (8)** | [08-scaling-verification.md](08-scaling-verification.md) | **Scaling to distributed systems** | Med–High | **High** | **Medium** | `AnyWorld.antt` *already* exists! Composing pure `#[total]` protocol cores + `always io` UDP/WAL shells under a single AnTT `ClusterCompose` library yields verified multi-node executables with zero compiler backend changes. |
| **P3 (9)** | [06-kernel-development.md](06-kernel-development.md) | **High-assurance kernel development** | High | **Med–High** | **Low–Med** | `x86-model/x86` *already boots Linux* and `Target.antt` already has freestanding capability flags! Start with `x86_64-freestanding` + COM1/x2APIC booting on `x86-run` and verified non-ABI trap stubs in Lean 4, after RFC 03 stack bounds land. |
| **P3 (10)** | [04-liveness-and-constant-time.md](04-liveness-and-constant-time.md) | **Liveness & constant-time / side channels** | High | **Med–High** | **Low–Med** | Full O3 CT preservation and coinductive `□◇` liveness are deep research; start surgically with **constant-time `asm fn` crypto primitives** (bypassing O3!) and **epoch-liveness** patterns for servers. |

---

## Dependency & Sequencing Graph

```mermaid
flowchart TD
    Q2["02: Contract Legibility (P0)"] --> Q1["01: Surface Effects (P1)"]
    Q2 --> Q5["05: Verified FFI (P2)"]
    Q10["10: Toolchain & Packages (P0)"] --> Q9["09: Incremental Adoption (P1)"]
    Q10 --> Q7["07: More Targets (P2)"]
    Q1 --> Q3["03: Resource Bounds (P1)"]
    Q5 --> Q9
    Q3 --> Q6["06: Kernel Development (P3)"]
    Q7 --> Q6
    Q3 --> Q4["04: Liveness & Constant-Time (P3)"]
    Q2 --> Q8["08: Distributed Systems (P2)"]
    Q4 --> Q8
```

---

## Recommended 90-Day Execution Wave (Community + Available Models)

1. **Wave 1 — Trust & Usability Foundation (P0):**
   - Ship the **40-trap misleading-contract corpus & linter** + `openrattle spec-diff` ([RFC 02](02-contract-legibility.md), Issue #24).
   - Fix **O3 multi-thread reproducibility** (Issue #13), **Windows reserved/illegal filenames (`con.rs`, `Names/Con.antt`, `pushout_iso*.antt`)** (Issue #42) + `third_party/` symlink materialization, and ship a **standalone `Rattle.toml` verifier** with JSON goal output ([RFC 10](10-toolchain-and-packages.md), Issue #31).
2. **Wave 2 — Ergonomics, Adoption & Abort-Freedom (P1):**
   - Land `with [...]` effect sugar + AST-resolved allowances ([RFC 01](01-effects.md)).
   - Enable **proved `rattle_exports` (`#[never_panics]`)** + Cargo `rattle-build` bridge + Panama/N-API/.NET checked wrappers ([RFC 09](09-incremental-adoption.md)).
   - Ship the **post-codegen x86-64 frame-size stack certificate checker** ([RFC 03](03-resource-bounds.md)).
3. **Wave 3 — Multi-Target, Multi-Language & Multi-Node Horizons (P2 → P3):**
   - Integrate Tier-2 `aarch64-darwin` (**PR #3**) and prototype `riscv64` in Lean 4 ([RFC 07](07-more-targets.md)).
   - Ship the first axiom-free C leaf via `logic/routines` ([RFC 05](05-verified-ffi.md)) and the first verified 2-node UDP KV store over `AnyWorld.antt` ([RFC 08](08-scaling-verification.md)).
   - Boot a verified `#![no_std]` Rattle kernel on `x86-model/x86-run` ([RFC 06](06-kernel-development.md)) and add architectural constant-time proofs to `logic/assembly` ([RFC 04](04-liveness-and-constant-time.md)).

---

## Lean 4 vs AnTT Prototyping Discipline

Every RFC above includes a concrete **Lean 4 A/B prototype** under [`openrattle/lean/`](../lean/README.md):

- **Baseline already built and verified (`lake build` + clean `PrintAxioms.lean`):**
  - [`OpenRattle/Statements/ContractModel.lean`](../lean/OpenRattle/Statements/ContractModel.lean) — human-owned trusted definitions for `Effect`, `EffectSet`, `Allowance`, `Termination`, `StackBound`, `TrustLevel`, and compositional `VerifiedCall`.
  - [`OpenRattle/Sanity/ContractModel.lean`](../lean/OpenRattle/Sanity/ContractModel.lean) — 33 sorry-free sanity theorems (only `[propext]` or zero axioms), including `allowance_le_permits`, `total_implies_never_panics`, `chainStackBound_bounded`, `ffi_caps_composite_trust`, `verifiedCall_trans`, and `verifiedCall_callee_abortFree`.
  - [`scripts/PrintAxioms.lean`](../lean/scripts/PrintAxioms.lean) — automated axiom audit mirroring `mathwork/lean/scripts/PrintAxioms.lean`.

**Rule of thumb for contributors:** Prototype new contract semantics, type rules, and composition theorems in `openrattle/lean/` first (2-second rebuilds, independent Lean checkers, strong open-model Lean 4 performance). Port to AnTT (`rattle/logic/`) only after the definitions survive sanity proofs and counterexample stress-testing.

---

## Upstream PR & Issue Cross-Reference Index

| Upstream Reference | Covered In |
|---|---|
| **PR #3** (arm64 Mach-O) | [07-more-targets.md](07-more-targets.md), [09-incremental-adoption.md](09-incremental-adoption.md), [10-toolchain-and-packages.md](10-toolchain-and-packages.md) |
| **Issue #13** (Reproducible builds) | [10-toolchain-and-packages.md](10-toolchain-and-packages.md) |
| **Issue #24** (Spec review & legibility) | [02-contract-legibility.md](02-contract-legibility.md), [01-effects.md](01-effects.md), [05-verified-ffi.md](05-verified-ffi.md) |
| **Issue #31** (Agent proof harnesses) | [02-contract-legibility.md](02-contract-legibility.md), [08-scaling-verification.md](08-scaling-verification.md), [10-toolchain-and-packages.md](10-toolchain-and-packages.md) |
| **Issue #42** (Windows checkout: `CON` & `*` filenames) | [07-more-targets.md](07-more-targets.md), [10-toolchain-and-packages.md](10-toolchain-and-packages.md) |
