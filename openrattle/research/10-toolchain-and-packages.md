# RFC 10: Toolchain Ergonomics, Reproducible Builds & Package Management

> **Upstream open question (`README.md`):** *"Rattle currently assumes a monorepo-like setup driven by Bazel and doesn't provide any package registry."*

## 1. Current State in the Codebase

Inspecting `rattle/bazel/`, `rattle/MODULE.bazel`, `rattle/bootstrap/`, `rattle/compiler/cli/`, and `antt/docs/` exposes the exact build, caching, reproducibility, and packaging bottlenecks today:

1. **Bazel monorepo assumption (`rattle/bazel/rules.bzl`, `rattle/MODULE.bazel`, `rattle/docs/REFERENCE.md`):**
   - Every verified build (`rattle_library`, `rattle_binary`, `rattle_test`) is orchestrated by Bazel (`rattle/bazel/{rules,proofs,checked,foreign,limits,logic,dev}.bzl`).
   - External modules (`rattle/tests/outside/`) must copy `.bazelversion` and re-check the entire Rattle logic and standard library proofs from scratch (`rattle/docs/REFERENCE.md`: *"Each module checks the logic and the library's proofs again"*).
   - **Flat crate-name collision bug (`rattle/bazel/rules.bzl` lines 18–19):**
     ```python
     # A crate is identified by its target's name alone, so two crates in one program can't share one.
     # TODO(crate-ids): give each crate an id apart from its name.
     ```
     This makes diamond dependencies or multi-version package graphs impossible without manual renaming!
   - Non-Bazel `rattle build` (`rattle/docs/GUIDE.md`, `rattle/compiler/backend/README.md`) **only supports `--unproved`** (zero proof checking, zero guarantees), though it already supports fast `--incremental` and `--watch` modes!
2. **Cache soundness & reproducibility hazards (Issue #13 & `THREAT_MODEL_DETAILS.md`):**
   - **Stale AnTT caches (`antt/docs/overview.md`, `rattle/docs/THREAT_MODEL.md`):** 21 of AnTT's 31 historical false-statement incidents came from the cache/stale interfaces! For a verdict of record, `antt/docs/overview.md` mandates `--no-cache` or a clean `ANTT_CACHE_DIR`.
   - **Non-deterministic O3 builds (`rattle/compiler/backend/passes/optimize/README.md`):** *"O3's passes have read what a worker's earlier function left in their tables, which gave different but correct code from one build to the next, and more such bugs may remain. `--threads 1` fixes the order."*
   - **Machine-dependent dev builds (`rattle/docs/THREAT_MODEL_DETAILS.md`):** *"A dev build optimizes the library only if the address space has room for O3's tables, so its bytes depend on the machine's limits."*
   - **Unverified/stale artifacts on failed builds (`rattle/docs/REFERENCE.md`):** `NAME.verdict` and `bazel-bin/PACKAGE/NAME` can remain on disk from an earlier passing build even after a failing build!
   - **Bootstrap complexity (`rattle/bootstrap/README.md`, `rattle/bootstrap.sh`):** 6-stage bootstrap (Stage 0 Cargo → AnTT with pinned nightly `2026-08-15` Rust 1.99 taking 15–18 min and 9 GiB RAM; Stages 1–5 AnTT → Rattle → O3 fixed-point byte match).
   - **Windows checkout breakage (Issue #42) & `third_party/` symlinks:** Reserved Windows device names (`con.rs`, `Names/Con.antt`) and wildcard characters (`pushout_iso*.antt`) break standard Windows git checkouts (Issue #42), compounded by tracked symlinks into `third_party/`; macOS AnTT lacks cache, memory watch, and `antt-core` proved kernel (`antt/docs/overview.md`).
3. **Hostile build files / package supply-chain threat model (`rattle/docs/THREAT_MODEL_DETAILS.md#the-adversary`):**
   - *"A hostile Bazel module... can run code that changes our rules or the checked results, even if you use none of its targets. So it can make any claim pass."*
   - Traditional package managers with arbitrary build scripts (`build.rs`, `BUILD.bazel`, Starlark extensions) **break Rattle's zero-trust proof model**! A Rattle package format must be **purely declarative** (data-only manifest, zero executable build scripts).
4. **Developer iteration & agent proof loop friction (Issue #31):**
   - Full builds re-verify the whole crate after any edit; `bazel run //PACKAGE:NAME.dev -- --only PREFIX` exists for fast iteration, and `antt` has `lsp`, `report` (JSON), and `fmt` (`antt/docs/overview.md`), but Rattle itself has **no LSP**, **no debug line/unwind info** (`rattle/docs/GUIDE.md`), **no standalone CLI verifier** (`rattle verify`), and **no structured JSON goal/error output** for editor or agent proof harnesses.

## 2. Technical Barriers & TCB / Soundness Checklist

- **Barrier 1 — Crate identity & diamond dependencies (`TODO(crate-ids)`).**
  Before *any* package manager or registry can exist, `rattle/compiler/` and `rattle/bazel/rules.bzl` must identify crates by **(package name, semver/content-hash, target/feature hash)** rather than a single global crate identifier—and ensure `rattle/compiler/cli/rattle/src/ids.rt` rejects hash collisions across distinct package versions.
- **Barrier 2 — Trustworthy caching vs "forged prechecked proofs" (`--define checked=take`).**
  A package registry *wants* to distribute pre-checked proof caches so downstream users don't spend 10 minutes re-verifying `core` + `std` + 20 dependencies. **Soundness trap:** `rattle/docs/THREAT_MODEL.md` explicitly warns: *"If you tell Bazel to take prechecked proofs, you also trust whatever produced them."* Therefore, a safe package ecosystem MUST distinguish:
  - **Local/hermetic cache** (keyed by full SHA-256 of sources, logic hashes, compiler binary hash, flags, and `antt` kernel version—fixing the shorter-hash collision and stale-cache issues in `antt/docs/overview.md`), vs
  - **Independent recheckable proof artifacts** (shipping `.antt` proof terms + content-addressed `antt-core` checkable export bundles so consumers can recheck in parallel with `antt-core` *without* trusting the publisher's compiler or Bazel!).
- **Barrier 3 — Reproducible builds (Issue #13).**
  Bit-for-bit reproducible builds are required for both content-addressed caching and supply-chain verification (confirming a distributed `rattle` binary matches its Stage 4/5 bootstrap). Current blockers: non-deterministic multi-threaded O3 worker table reuse, machine-memory-dependent dev builds, and embedded build paths/timestamps.
- **Barrier 4 — Declarative, sandboxed package manifest (anti-hostile-dependency).**
  To prevent a malicious dependency from forging verdicts (unlike Bazel modules or Cargo `build.rs`), a Rattle package manifest (`Rattle.toml`) must be **non-Turing-complete**: declaring only crate metadata, content-hashed dependencies, `axioms` allowlist (audited transitively!), `targets`, and `features`—with **zero executable code at build time**.
- **Barrier 5 — Prebuilt toolchain distribution & bootstrapping trust.**
  Requiring every contributor to run a 6-stage bootstrap from nightly Rust 1.99 (`bootstrap.sh`) is a huge adoption barrier. Distributing reproducible prebuilt `rattle` + `antt` + `antt-core` binaries with **verifiable Stage-5 bootstrap attestations** (and `bootstrap/recheck` scripts) solves usability without sacrificing auditability.

## 3. High-Leverage, Community-Feasible Steps (Without Frontier Models)

This RFC is **pure systems & developer-experience engineering**—zero research-level proof theory required, 100% actionable by open-source contributors and standard coding models immediately!

1. **Step 1 — Standalone `rattle` Driver (`rattle verify`, `rattle test`, `rattle.toml`) Without Bazel:**
   - Rattle's compiler CLI (`rattle/compiler/cli/rattle/`) *already* implements every low-level step (`bodies`, `export`, `object`, `link`, `verdict`, `shims`, `imports`, `build --unproved`). Bazel (`rattle/bazel/proofs.bzl`, `rules.bzl`) is mainly a thin DAG runner invoking those subcommands!
   - Build a lightweight, pure-Rust/Rattle **declarative build driver (`openrattle` / `rattle-pkg`)** reading a data-only `Rattle.toml` + `Rattle.lock` (SHA-256 content-addressed lockfile), invoking the exact same `rattle` + `antt` / `antt-core` subcommands with:
     - **Strict content-addressed cache** (keyed by full SHA-256 of every transitive input, flag, logic hash, and tool digest—never relying on mtimes or partial hashes, and always offering `--no-cache` + `--recheck-core` for verdicts of record!),
     - **Atomic verdict output** (deleting/never leaving stale `NAME.verdict` on failure, fixing the footgun in `rattle/docs/REFERENCE.md`),
     - **Structured JSON diagnostics (`--format=json`)** for open goals, proof failures, and axioms—directly unblocking editor extensions and **Issue #31 agent proof harnesses**!
2. **Step 2 — Deterministic & Reproducible Builds Audit (Issue #13):**
   - Fix the known non-determinism sources documented in the repo:
     - Isolate per-worker mutable tables in `rattle/compiler/backend/passes/optimize/` (or canonicalize wave outputs) so `-O3 --threads N` produces byte-identical binaries to `--threads 1`!
     - Remove machine-RAM-dependent branching in dev builds (require an explicit `--optimize-std` flag instead of sniffing host address space).
     - Add a CI **reproducibility test** (compile twice on different thread counts, paths, and timestamps; assert identical SHA-256 of `NAME.verdict` and `NAME.verdict.axioms`).
3. **Step 3 — Fix Crate IDs (`TODO(crate-ids)`) & Cross-Platform Checkouts (Issue #42):**
   - Implement explicit content-hashed crate IDs (`pkg_name@hash`) in `rattle/compiler/cli/rattle/src/ids.rt` and `rattle/bazel/rules.bzl` so two versions of a dependency can coexist in one program.
   - Rename Windows-incompatible `CON`/`*` paths (Issue #42) and add a clean materializer for `third_party/` symlinks so Windows checkouts work cleanly, and document/ship reproducible Linux x86-64 (+ macOS ARM64 via PR #3) binary releases of `antt`, `antt-core`, and `rattle`.
4. **Step 4 — Minimal Content-Addressed Package Registry Protocol (Zero-Trust Design):**
   - Design a static, git/OCI/HTTP-hostable **Rattle Package Index** where each published package tarball contains:
     - `Rattle.toml` (declarative only, no build scripts, explicit `axioms` list),
     - `src/`, `specs/`, `proofs/`, `lemmas/`,
     - **Optional proof-check receipt** (`receipt.json`: SHA-256 of all files + `antt-core` version + axiom list), strictly marked as **advisory only** unless locally rechecked by `antt-core`!
   - Enforce a hard invariant in `openrattle`: **a dependency's declared `axioms` and `unproved` modules MUST be explicitly acknowledged in the root `Rattle.toml`** (preventing silent axiom smuggling, matching `rattle/docs/REFERENCE.md`!).

## 4. Longer-Horizon Research & Lean 4 vs AnTT Prototyping

- **Lean 4 A/B prototype (`openrattle/lean/`):**
  - Extend `openrattle/lean/OpenRattle/Statements/ContractModel.lean` with a formal **Build-Cache & Package-Graph Soundness Model** (`PackageManifest`, `ContentHash`, `CacheEntry`, `VerdictReceipt`), proving:
    1. A content-addressed cache keyed on `(source_hash, transitive_interface_hashes, logic_hash, compiler_hash, axioms_set)` cannot serve a stale verdict after *any* transitive edit or axiom-list change (directly formalizing the invariants that prevent the 21 historical AnTT cache soundness bugs in `antt/docs/overview.md`!),
    2. Transitive axiom propagation (`compositeAxioms`) and trust-level composition (`compositeTrust`, already proved in `Sanity/ContractModel.lean`!) accurately bound every crate in a diamond-dependency DAG.
- **Longer-horizon engineering & research:**
  - **Self-hosted verified `rattle` binary (`IsBuiltFrom` for the compiler itself):** Eliminate AnTT FFI from the trusted driver or verify the bootstrap recheck path end-to-end (`rattle/bootstrap/recheck/`) so the distributed `rattle` toolchain binary itself carries a reproducible machine-checked verdict!
  - **Incremental proof-obligation caching at function granularity (with `antt-core` soundness):** Replace whole-crate proof re-runs on single-function edits with declaration-level verified caching backed by `antt-core` independent rechecking.
  - **Rattle LSP + DWARF debug info:** Emit standard DWARF line tables and inline frames in `rattle/compiler/backend/object/` (solving `rattle/docs/GUIDE.md#what-is-missing`) and expose Rattle + AnTT goal states interactively in VS Code / Neovim.

## 5. Falsifiable Milestones

| Milestone | Verification Criterion |
|---|---|
| **M1 (Reproducible Builds Gate — Issue #13)** | Fix O3 multi-thread non-determinism and host-RAM-dependent dev builds; CI proves byte-identical `NAME.verdict` across `--threads 1` vs `--threads 8`, different directories, and clean rebuilds. |
| **M2 (Standalone `rattle-pkg` / `Rattle.toml` Driver)** | Build, test, and verify a multi-crate project (`exprc` or `vec`) end-to-end **without Bazel**, producing an `antt-core`-recheckable verdict + JSON diagnostics for Issue #31 agent harnesses. |
| **M3 (Content-Hashed Crate IDs & Windows/macOS Hygiene)** | Resolve `TODO(crate-ids)` in `rattle/bazel/rules.bzl` (diamond dependency test passes with two crate versions) and resolve Issue #42 Windows filename (`CON`/`*`) and `third_party/` symlink checkout failures. |
| **M4 (Static Content-Addressed Registry Prototype)** | Publish 3+ community verified crates (`vec`, `zlib`, `json-parser`) to a static git/HTTP index, fetch via `Rattle.lock`, and re-verify locally with `antt-core` under `--no-cache`. |

## 6. Upstream Cross-References

- **Issue #13 (Reproducible builds):** Directly addressed by M1 (O3 determinism, hermetic flags, CI bit-for-bit verification).
- **Issue #31 (Agent proof harnesses):** Directly accelerated by M2 (non-Bazel fast incremental `rattle verify --only` + structured JSON goal/error/axiom output).
- **Issue #42 (Windows checkout) & PR #3 (arm64 Mach-O):** Directly addressed by M3 (renaming `CON`/`*` paths, symlink materialization, cross-platform host/prebuilt toolchain support).
- **RFC 02 ([Contract Legibility](02-contract-legibility.md)) & RFC 09 ([Incremental Adoption](09-incremental-adoption.md)):** Declarative `Rattle.toml` + `rattle-build` Cargo bridge unlock both safe auditing and drop-in Rust ecosystem adoption.
