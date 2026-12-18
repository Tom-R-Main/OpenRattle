# RFC 09: Incremental Adoption in Rust, JS, JVM, and .NET Ecosystems

> **Upstream open question (`README.md`):** *"How can we make it easy to incrementally adopt Rattle within an existing Rust crate graph as well as from other language ecosystems, like JavaScript, the JVM, and .NET?"*

## 1. Current State in the Codebase

Rattle already contains a remarkable—and underappreciated—foundation for **incremental Rust adoption**, plus rough FFI hooks for foreign hosts, yet substantial practical friction blocks real-world adoption inside existing Cargo workspaces or managed-runtime ecosystems:

### A. Inside Rust: The Rust Dialect (`#![dialect(Rust)]` and `.rs` files)
- **What works today (`rattle/tests/dialect/README.md`, `rattle/docs/GUIDE.md`, `rattle/docs/REFERENCE.md`):**
  - Any `.rs` file (or `.rt` module with `#![dialect(Rust)]`) automatically enables 12 desugaring settings (`rattle/compiler/resolve/src/collect/options.rt`, `rattle/compiler/types/src/settings.rt`): `implicit_drop`, `implicit_unconditional`, `checked_operations` (arithmetic/indexing panic rather than generating goals), `lossy_casts`, `unsized_syntax`, `loose_comparisons` (`std::lang::rust`), `unconfined_by_default`, and Rust 2015/2018/2021/2024 edition temporary-drop rules.
  - Plain Rattle modules (`.rt` with contracts and proofs) and Rust-dialect modules (`.rs` with zero contracts) can live side-by-side inside the **same crate** and call each other! Moving a single hot/critical function from `.rs` to `.rt` lets Rattle verify the rest of the crate against that function's contract (`rattle/docs/REFERENCE.md`).
  - `extern "Rust"` (`rattle/compiler/backend/abi/ffi/README.md#rust`) + `rattle shims` allows a Rattle binary to call into existing `rustc`-compiled crates with rustc-checked signatures.
- **Concrete adoption blockers in Rust today (`rattle/tests/dialect/README.md`, `rattle/docs/GUIDE.md`):**
  1. **Missing Rust language features:** No procedural macros (`serde_derive`, `thiserror`, `tokio::main`, `clap`), no `build.rs` build scripts, no `include_bytes!`, no `union`, no `static mut`, no `repr(packed)`, no `core::arch`, no `Command`.
  2. **Silent method-lookup divergences (`rattle/tests/dialect/README.md#gotchas-in-lookup`):** Over 35 subtle cases where Rattle resolves a different trait/inherent method than `rustc` (because `str`/`[T]`/`dyn` aren't true unsized types, `Deref` doesn't imply `DerefStr`/`DerefSlice`, and `std` differs from Rust's `std`)—with **zero compiler warnings**!
  3. **Bazel-only Cargo impedance:** Existing Rust repos use `Cargo.toml` / `Cargo.lock` / `crates.io`, whereas Rattle expects `BUILD.bazel` (`rattle_library`, `rust_deps`) and cannot drop into `cargo build` (see [RFC 10](10-toolchain-and-packages.md)).
  4. **Inverted dependency direction:** Today it is easier for a Rattle `main` to call a Rust crate (`extern "Rust"`) than for an existing Rust binary (`cargo build`) to call a verified Rattle library—because `rattle_exports` + `rattle_join` **forces `proved = False` and skips all proof checking** (`rattle/docs/THREAT_MODEL_DETAILS.md`)!

### B. From JS (Node/Bun/Deno/Browser), JVM, and .NET
- **What exists today (`rattle/compiler/backend/abi/ffi/README.md#a-library`):**
  - `rattle_exports` + `rattle_join` can produce a C-ABI shared library (`.so`, linked with `-z nodelete`, custom `.init_array` runtime init, own heap per `.so`, borrowed stacks for foreign threads).
  - **What is completely missing:**
    - **No verified `.so` / library verdict:** `rattle_join` strips proofs (`proved = False`)!
    - **No WebAssembly (`wasm32`) target** (the universal incremental adoption path for JS/TS browsers, Node/Deno/Cloudflare Workers, and even Wasmtime inside JVM/.NET!).
    - **No binding generators** (N-API / Node-FFI, JNI / Java Panama FFM `MemorySegment`, .NET P/Invoke / `LibraryImport` wrappers) and **no ABI contract wrappers** (marshaling strings/slices/errors safely without leaking Rattle's non-null slice invariant or panicking the host JVM/V8 process via `SIGILL`!).
    - **Fatal panic semantics (`SIGILL` abort):** A single Rattle panic kills the entire Node.js, JVM, or .NET host process immediately (`rattle/docs/GUIDE.md#panics-abort`), which is unacceptable in a managed-runtime plugin unless **every exported entrypoint is proved `#[never_panics]`**!

## 2. Technical Barriers & TCB / Soundness Checklist

- **Barrier 1 — `rattle_join` / shared-library verdicts drop proof checking.**
  Until a Rattle shared library or static library (`.a`/`.so`/`.dylib`) can be built **with proofs enabled** (producing a verified crate/library theorem + explicit ABI precondition contract for host callers), incremental "drop a verified Rattle component into an existing Rust/JS/JVM/.NET app" has **zero formal guarantee**! (Directly coupled to [RFC 05](05-verified-ffi.md) M4.)
- **Barrier 2 — Abort-on-panic vs host-process survivability.**
  Managed runtimes (V8, JVM, CLR) and Rust servers expect recoverable `Result`/exceptions across FFI—not `SIGILL` process termination. **Hidden strength of Rattle:** Rattle *can prove `#[never_panics]`* on every exported FFI entrypoint! Making `#[never_panics]` + `#[no_heap_abort]` ([RFC 03](03-resource-bounds.md)) the **default requirement** for exported host-callable libraries turns Rattle's lack of unwinding into a *feature* ("proved never to crash the host VM").
- **Barrier 3 — `#[dialect(Rust)]` semantic drift & macro-expansion gap.**
  Because Rattle has no proc-macro engine (`rattle/docs/GUIDE.md`), crates relying on `#[derive(Serialize, Deserialize)]` or `#[derive(Clone, Debug)]` with custom derives fail to compile out of the box. Furthermore, silent lookup gotchas (`rattle/tests/dialect/README.md#gotchas-in-lookup`) risk verifying a *different* behavior than `rustc` compiled!
- **Barrier 4 — Cross-runtime memory ownership & GC/lifetimes.**
  JS, JVM, and .NET are garbage-collected and move objects in memory; Rattle expects non-null aligned slices (`rattle/compiler/backend/abi/ffi/README.md#c`) and single-heap ownership (`-z nodelete`, separate allocator per `.so`). Crossing the boundary safely requires either **copy-in/copy-out value buffers** (flat byte slices / Arrow / Protobuf / JSON) or **opaque arena handles** (`extern "C"` handle + explicit `free`).
- **Barrier 5 — Single-target bottleneck (`x86_64-linux` only).**
  JS/JVM/.NET developers overwhelmingly develop on macOS ARM64 and Windows x64, and deploy on Linux x64/ARM64 and browsers (WASM). Without at least Tier-2 `aarch64-darwin` (PR #3) and `wasm32` targets ([RFC 07](07-more-targets.md)), ecosystem adoption stalls at the developer laptop.

## 3. High-Leverage, Community-Feasible Steps (Without Frontier Models)

This area has **massive adoption leverage** and consists almost entirely of clean compiler/CLI/binding-generator engineering well within reach of human contributors + standard coding models:

1. **Step 1 — "Verified Core, Existing Host" Pattern (`#[never_panics]` + Proved `rattle_exports`):**
   - Fix `rattle_join` / `rattle_exports` so exported C-ABI libraries run full MIR verification (`IsVerified`-style library verdict!) and require (or lint for) `#[never_panics]` + `#[no_heap_abort]` on every `#[unsafe(no_mangle)] pub extern "C" fn` export.
   - Generate a machine-readable **ABI manifest (`exports.abi.json`)** listing every exported symbol, its exact C signature, `#[repr(C)]` layouts, `requires` preconditions (in human-readable form via [RFC 02](02-contract-legibility.md)), and trust level (`executableVerified` vs `mirVerified`).
2. **Step 2 — Cargo-First Bridge (`cargo-rattle` / `rattle-bindgen`) for Existing Rust Workspaces:**
   - Provide a Cargo `build.rs` helper crate (`rattle-build`) that invokes `rattle` on a verified sub-crate (`crates/parser-verified/`), verifies its proofs (failing `cargo build` if proofs fail!), links the verified library via C-ABI / `extern "Rust"` boundary, and generates a safe Rust wrapper crate—so an existing 500-crate Cargo workspace can adopt Rattle **one critical crate at a time** (parser, crypto, consensus core, allocator) without migrating to Bazel!
   - Add an **expanded-macro import mode** (`cargo expand` → checked-in `.rs` / `.rt` snapshot) to bridge `proc_macro` crates (`serde`, `thiserror`) cleanly without embedding a full `rustc` proc-macro server inside Rattle!
3. **Step 3 — Dual-Compile Differential Tester (`rustc` vs `rattle --dialect=Rust`):**
   - Because `rattle/tests/dialect/README.md#gotchas-in-lookup` lists 35+ subtle lookup divergences, build a small CLI check (`openrattle dialect-check`) that compiles a `.rs` crate with *both* `rustc` and `rattle` and runs its `#[test]` suite on both, immediately catching method-resolution drift before anyone relies on a dialect migration!
4. **Step 4 — Zero-Overhead Polyglot Bindings from `exports.abi.json` (JS / JVM / .NET):**
   - Generate thin, idiomatic, **runtime-checked boundary wrappers** directly from `exports.abi.json`:
     - **JavaScript / TypeScript:** Node.js N-API / Bun FFI / Deno FFI bindings (and later WebAssembly JS glue once a Tier-2 `wasm32` backend exists).
     - **JVM (Java 22+ / Kotlin):** Project Panama Foreign Function & Memory API (`java.lang.foreign.Linker` + `MemorySegment`)—zero JNI C boilerplate, fast off-heap byte buffers!
     - **.NET (C# / F#):** `[LibraryImport]` P/Invoke source generators with `ReadOnlySpan<byte>` / `Span<byte>` pinning and safe `SafeHandle` wrappers for opaque Rattle handles.
   - Crucially, every generated wrapper validates the Rattle export's **ABI preconditions** (non-null slices, valid enum tags, UTF-8 validity) *before* crossing into Rattle, turning the host's unverified callers into defense-in-depth checked boundaries!

## 4. Longer-Horizon Research & Lean 4 vs AnTT Prototyping

- **Lean 4 A/B prototype (`openrattle/lean/`):**
  - Model **boundary-checked incremental verification** in `openrattle/lean/OpenRattle/Statements/`: extend `ContractModel.lean` with a `CheckedBoundary` wrapper (a host-side runtime check `checkPre : Input → Bool` guarding a `VerifiedLibrary` with `requires P`) and prove the **Boundary Soundness Lemma**:
    > *If `checkPre x = true → P x` and the exported library is proved `NeverPanics ∧ HeapAbortFree` under `P`, then calling the wrapper from ANY untrusted host (JS/JVM/.NET/unverified Rust) never triggers UB or host-crashing `SIGILL`!*
  - Prototype **incremental crate-graph trust propagation** (extending `compositeTrust` in `ContractModel.lean` from whole-program meet to **per-boundary blame tracking**, showing which invariants survive when crate `A` is verified and crate `B` is unverified Rust).
- **Longer-horizon research:**
  - **Verified WebAssembly (`wasm32`) Backend:** A `wasm32` backend (verified against a formal WebAssembly semantics like WasmCert-Coq / WasmCert-Lean!) would simultaneously unlock **sandboxed, formally verified Rattle modules running inside JS browsers, Node/Deno, JVM (Chicory/Wasmtime), and .NET (Wasmtime)** with a single target!
  - **Contract-preserving `rustc` ↔ `rattle` dual-source subset:** Formalize a clean subset of `.rs` where Rattle's front-end lowering is proved (or differentially certified) to match `rustc` MIR, eliminating the dialect lookup gotchas permanently.

## 5. Falsifiable Milestones

| Milestone | Verification Criterion |
|---|---|
| **M1 (Proved `rattle_exports` + `exports.abi.json`)** | Verify a `#[never_panics]` Rattle library (e.g., `rattle/examples/zlib` or a JSON/varint parser) *with proofs enabled*, emitting a C-ABI `.so` + `exports.abi.json` without `proved = False`. |
| **M2 (Cargo `rattle-build` Bridge Demo)** | Build a standard `cargo test` Rust workspace that embeds and invokes the M1 verified Rattle library via `build.rs`, failing `cargo build` if a proof in the Rattle crate is broken. |
| **M3 (Polyglot FFI Demo: Node/Bun + Java Panama + .NET)** | Generate checked FFI wrappers from `exports.abi.json` for JS (Node/Bun), JVM (Java 22 Panama), and .NET (`LibraryImport`), with integration tests verifying non-null/enum precondition guards and zero `SIGILL` crashes under fuzzing. |
| **M4 (`openrattle dialect-check` Differential Suite)** | Automated `rustc` vs `rattle` differential test harness covering all known lookup gotchas in `rattle/tests/dialect/README.md`, reporting actionable warnings on divergence. |

## 6. Upstream Cross-References

- **RFC 05 ([Verified FFI](05-verified-ffi.md)):** Shares M1 (`rattle_exports` with proofs) and ABI layout static assertions.
- **RFC 07 ([More Targets](07-more-targets.md)) & PR #3:** `aarch64-darwin` (PR #3) and `wasm32` are force multipliers for JS/JVM/.NET and Rust developer adoption.
- **RFC 10 ([Toolchain & Packages](10-toolchain-and-packages.md)):** Non-Bazel builds and package distribution are essential so Cargo, npm, Maven, and NuGet users do not have to install Bazel to consume a verified Rattle crate.
