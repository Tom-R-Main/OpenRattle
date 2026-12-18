# RFC 07: Multi-Target Architectures & Operating Systems

> **Upstream open question (`README.md`):** *"How should library crates be proven across multiple target architectures and operating systems? We currently only support x86-64 Linux with no glibc."*

## 1. Current State in the Codebase

Rattle's **front end and program logic** were thoughtfully designed to be target-parametric from the start, while its **compiler backend, standard library, and machine model** are currently single-target (`x86_64-linux`, no glibc):

### A. What is ALREADY target-parameterized
- **Every contract and proof takes `⦃this_target : ThisTarget⦄` (`rattle/logic/specs/src/ThisTarget.antt`):**
  - `Target` (`rattle/logic/semantics/language/src/Target.antt`) already abstracts `pointer_size` (`bits32 | bits64`), `pointer_align`, `int_max_align`, `endianness` (`little_endian | big_endian`), `max_atomic_size`, `has_fetch`, `page_size`, and OS capabilities (`has_system_calls`, `has_mapping`, `has_threads`, `has_thread_locals`).
  - By default (without `#![targets("x86_64-linux")]`), a crate's proof obligations must hold for **both 32-bit and 64-bit `usize`** (`rattle/docs/REFERENCE.md`), and `rattle/logic/contracts/tests/` tests theorems across 32-bit little-endian, 64-bit little-endian, and 64-bit big-endian targets (`rattle/logic/README.md`).
  - `rattle/logic/README.md` explicitly notes: *"The logic knows no system call by name, but for a panic's `report`... A crate states the calls that it makes, and the link checks them against the host's table."*
- **Upstream community momentum (PR #3 & Issue #42):**
  - **PR #3 (arm64 Mach-O):** Community work is already underway exploring ARM64 / macOS Mach-O code generation and linking—proving real demand for Apple Silicon (`aarch64-darwin`) and ARM64 Linux (`aarch64-linux`)!
  - **Issue #42 (Windows checkout):** Checking out the repo on Windows fails on reserved device names (`antt/crates/antt-refiner/src/con.rs`, `antt/mathlib/third_party/mathlib/src/Names/Con.antt` -> `CON`) and illegal wildcard characters (`pushout_iso*.antt` containing `*`); separately, tracked symlinks into `third_party/` also hurt Windows ergonomics, and Linux-specific assumptions dominate Bazel/AnTT (`antt/docs/overview.md`: *"Verdicts are vouched for on x86-64 Linux builds... On macOS AnTT compiles, but is untested, and has neither the cache, the watch on memory nor the proved kernel."*).

### B. Where x86-64 Linux is hardcoded today
1. **Standard library (`library/core`, `library/std`, `library/os`):**
   - `rattle/logic/README.md`: *"`core` needs 64 bits, so today every program that uses it does."*
   - `rattle/logic/linux/` (`calls`, `signatures`, `table`, `host`, `inputs`, `descriptors`) and `rattle/library/std/src/os/` + `generate-linux.sh` hardcode Linux 6.18 syscall numbers, errno conventions (`-1` to `-4095`), `futex`, `mmap`, `clone`, and ELF `auxv`/argv loading.
2. **Backend codegen, assembler, object format, linker, and runtime (`rattle/compiler/backend/`):**
   - `backend/x86/` (assembler, encoder, instructions, x86 machine theory).
   - `backend/codegen/{baseline,quick,optimizing}/` emit x86-64 instructions directly.
   - `backend/object/` and `backend/link/` emit static/PIE Linux ELF64 executables directly; `backend/runtime/` embeds x86-64 Linux syscall stubs (`sysinfo`, `getrlimit`, `rt_sigaction`, `mmap`, `clone`, `futex`, `exit_group`).
   - `backend/refinement/` (`x86/`, `linux/`, `model/`) proves refinement exclusively against `x86-model/x86` + `x86-model/x86-user` (Linux 6.18 + x86-TSO)!
3. **Weak memory model assumptions (`rattle/logic/README.md`):**
   - Crucial subtlety! `rattle/logic/README.md` warns:
     - `Relaxed` atomics currently behave like acquire/release (`rattle/docs/GUIDE.md`).
     - *"No theorem says that `SeqCst` accesses are sequentially consistent, or that x86's usual mapping stays within the machine... The global view orders some accesses that would otherwise race, such as `SeqCst` updates of different sizes. So a backend can't drop an unused `SeqCst` access, or assume that C++'s mappings hold on other processors."*
   - Moving from x86-TSO to **ARMv8 / RISC-V weak memory** (`LDAR`/`STLR`, `DMB ISH`, `ldaxr`/`stlxr` or LSE atomics) requires explicit memory-model verification so `backend/refinement/threads/` stays sound!
4. **Target-conditional compilation (`#[cfg(...)]`) in `.rt` files:**
   - `rattle/tests/dialect/README.md#conditions`: A `.rt` file currently permits *only* `#[cfg(test)]`—no `#[cfg(target_arch = ...)]` or `#[cfg(target_os = ...)]`—to prevent conditional compilation from silently altering contracts!

## 2. Technical Barriers & TCB / Soundness Checklist

- **Barrier 1 — Target-specific OS syscall/ABI surfaces vs portable library contracts.**
  On Linux, Rattle makes raw syscalls directly with **no glibc**. On **macOS (Darwin / PR #3)** and **Windows**, raw syscall numbers are *not* a stable ABI—Apple explicitly requires linking `libSystem.dylib` (Mach/BSD wrappers) and Windows requires `ntdll.dll`/`kernel32.dll`! That creates a fundamental tension with Rattle's zero-libc threat model: on macOS/Windows, either you trust `libSystem`/`kernel32` as an explicit OS-interface boundary (just like `x86-user`'s `Linux.kernel`!), or you are limited to MIR-only verdicts until an OS ABI model exists.
- **Barrier 2 — Machine-model replication cost (x86-model is huge).**
  `x86-model` represents enormous effort (Intel/AMD manuals, XED opcode tables, chip-quirk profiles, Lean + AnTT dual implementation). Writing an ARM64 (`aarch64`) or RISC-V (`rv64gc`) formal model from scratch would block multi-target progress for years—**unless we leverage existing formal ISA models (Sail ARMv8 / Sail RISC-V, L3, Lean-Sail)**!
- **Barrier 3 — Weak memory soundness (TSO → ARMv8 / RVWMO).**
  Rattle's backend refinement `backend/refinement/threads/` uses an x86-TSO store-buffer machine (`x86-model/x86/lean/X86/Theory/Ex86.lean`). ARM64 and RISC-V allow store-load *and* store-store/load-load reordering without barriers; verifying a backend for ARM64/RISC-V requires updating the thread-refinement memory model to a weaker operational/axiomatic model (e.g., Promising / RC11 / ARMv8-POP).
- **Barrier 4 — Target-parameterized crate verification (`#![targets(...)]`) without combinatorial proof explosion.**
  If a library supports 4 targets (`x86_64-linux`, `aarch64-linux`, `aarch64-darwin`, `riscv64-linux`), proving the library once *parametrically* over `ThisTarget` (plus an abstract OS trait/capability interface!) is vastly cleaner than re-proving per target—provided `#[cfg(target_...)]` is replaced by **target-trait modules** checked across all declared targets.
- **Barrier 5 — Host portability of AnTT and Bazel (Issue #42, macOS).**
  Cross-compiling *to* ARM64/RISC-V is distinct from running `rattle` and `antt` *on* macOS/Windows/ARM64 hosts. Today AnTT's cache, memory watch, and proved kernel are Linux-only (`antt/docs/overview.md`), and Windows checkouts fail on `CON` / `*` filenames (Issue #42) as well as tracked `third_party/` symlinks.

## 3. High-Leverage, Community-Feasible Steps (Without Frontier Models)

A clear **two-tier roadmap** separates fast, high-value community engineering (Tier A: unverified/MIR-verified multi-target backends & host portability) from formal machine-model verification (Tier B: full executable refinement):

1. **Tier A1 — Formalize the `Target` + `Platform` Separation in `rattle/library/`:**
   - Decouple `library/std` from `library/std/src/os/linux` via an explicit **`Platform` abstraction layer** (analogous to `x86-model/x86-user`'s `Machine/Interface.lean` + `Kernel`!).
   - Allow library crates to declare `#![targets("any64")]` (parametric over any 64-bit little-endian target with `has_system_calls`) so pure libraries (`vec`, `zlib`, `exprc`, parsers, crypto) are **proven once for all 64-bit targets** with zero target-specific `#[cfg]`!
   - Generalize `asm fn`'s `for "x86-64-v3"` clause (`rattle/logic/assembly/`) to support **multi-architecture dispatch**: `for "x86-64-v3" { ... } for "aarch64-v8.2" { ... }` with a single shared Rattle reference body!
2. **Tier A2 — Support Tier-2 Unverified / MIR-Verified Backends (Building on PR #3 arm64 Mach-O):**
   - Explicitly distinguish **Target Verification Tiers** (mirroring `TrustLevel` in `openrattle/lean/`):
     - **Tier 1 (Executable-Verified):** `x86_64-linux` (today), and next **`riscv64-linux`** (simplest ISA to formally verify!) + **`aarch64-linux`** (raw Linux syscalls, no `libSystem`!).
     - **Tier 2 (MIR-Verified, Trusted Backend):** **`aarch64-darwin` (PR #3 Mach-O)**, `x86_64-darwin`, `wasm32-wasi`, `x86_64-windows` — full Rattle MIR safety & functional correctness (`IsVerified`), compiled via an unverified/tested backend (just like `IsVerifiedBeside` today), clearly labeled in the verdict!
   - Why this is huge for community adoption: contributors on Apple Silicon Macs (PR #3) can develop, prove, and run native ARM64 binaries locally with MIR verification, then run CI on x86-64 Linux for Tier-1 executable verdicts!
3. **Tier A3 — Fix Cross-Platform Host Friction (Issue #42 & macOS AnTT):**
   - Rename Windows-incompatible filenames (`con.rs`, `Names/Con.antt`, `pushout_iso*.antt`, Issue #42) and provide a materialized-copy option for tracked `third_party/` symlinks + `.gitattributes` LF rules (PR #40) for Windows.
   - Port AnTT's file-cache and `antt-core` memory-limit guards to macOS (`antt/docs/overview.md`), enabling native Apple Silicon proof checking.
4. **Tier B1 — Next Verified Target: `riscv64-linux` (Smallest ISA) or `aarch64-linux` (Highest Demand):**
   - **RISC-V (`rv64gc-linux`)** has an order-of-magnitude smaller instruction set than x86-64, a clean official **Sail formal model** (translatable to Lean 4!), and raw Linux syscalls—making it the most tractable *second* Tier-1 executable-verified target for an open-source team without frontier models!
   - **ARM64 Linux (`aarch64-linux`)** reuses `rattle/logic/linux/`'s syscall table directly (only syscall numbers + `aarch64` ABI register mapping change), whereas `aarch64-darwin` (PR #3) also needs a Mach-O loader + `libSystem` OS specification.

## 4. Longer-Horizon Research & Lean 4 vs AnTT Prototyping

- **Lean 4 A/B prototype (`openrattle/lean/`):**
  - **Target-Parametric Platform Interface:** Extend `openrattle/lean/OpenRattle/Statements/ContractModel.lean` with a Lean 4 mirror of `Target` (`bits32/bits64`, `endianness`, `osCaps`) and `TargetTier` (`tier1Executable | tier2MirOnly`), proving that a library verified parametrically over `Target` instantiates soundly to every target whose OS capability flags satisfy the library's requirements.
  - **Sail → Lean 4 RISC-V / ARM64 ISA Model:** Leverage existing open-source Sail-to-Lean4 backends (`sail-riscv` → Lean 4) to obtain a formally tested `rv64gc` processor model in Lean 4 at a fraction of `x86-model`'s manual effort, and prototype a `riscv-demo` counterpart to `x86-model/x86-demo`!
- **Longer-horizon research:**
  - **Target-independent backend IR & verified instruction selection:** Factor `rattle/compiler/backend/codegen/{baseline,optimizing}/` into a shared target-independent low-level IR + per-architecture verified instruction selector / register allocator (following CompCert's `Linear`/`Mach` architecture) so adding a new ISA does not duplicate the entire `passes/optimize/` and `refinement/threads/` proof stack.
  - **Weak-memory backend refinement (`ARMv8` / `RVWMO`):** Prove an RC11/Promising-to-ARMv8/RVWMO compilation theorem in AnTT covering Rattle's MIR atomics (`rattle/logic/semantics/denotation/src/Operations.antt`).

## 5. Falsifiable Milestones

| Milestone | Verification Criterion |
|---|---|
| **M1 (Target Tiering & `any64` Library Contracts)** | Document and enforce Tier-1 (`IsBuiltFrom`) vs Tier-2 (`IsVerified` MIR-only) verdicts in CLI/verdict output; verify `library/core` / `exprc` contracts compile cleanly under `#![targets("any64")]`. |
| **M2 (PR #3 `aarch64-darwin` Tier-2 Support + macOS AnTT)** | Land/integrate native ARM64 Mach-O codegen (PR #3) with explicit Tier-2 MIR-verified verdicts and working macOS AnTT cache; resolve Issue #42 Windows checkout filename blockers (`CON` / `*`) and `third_party/` symlink friction. |
| **M3 (RISC-V Lean 4 `riscv-demo` Prototype)** | Import or author a minimal `rv64gc` ISA subset in Lean 4 (`openrattle/lean/` or sibling model) and prove an end-to-end `exprc`-style compiler theorem matching `x86-model/x86-demo`. |
| **M4 (Shared Backend IR + First Verified `rv64gc-linux` Baseline)** | Factor target-independent lowering in `rattle/compiler/backend/codegen/baseline/` and prove baseline refinement for `rv64gc-linux` on a non-trivial Rattle program. |

## 6. Upstream Cross-References

- **PR #3 (arm64 Mach-O):** Directly anchors M2 (`aarch64-darwin` Tier-2 backend & Mach-O linker); highlights the distinction between Mach-O + `libSystem` vs raw-syscall `aarch64-linux` / `riscv64-linux`.
- **Issue #42 (Windows checkout):** Anchors M2 host portability (eliminating reserved `CON` and wildcard `*` filename failures on Windows alongside `third_party/` symlink handling, and documenting supported host vs target triples).
- **RFC 06 ([Kernel Development](06-kernel-development.md)):** Adding `x86_64-freestanding` is the lowest-cost multi-target exercise because it reuses `backend/x86` while exercising `Target.antt`'s OS capability flags.
- **RFC 10 ([Toolchain & Packages](10-toolchain-and-packages.md)):** Multi-target builds require clean cross-compilation flags and host-independent Bazel/non-Bazel toolchains.
