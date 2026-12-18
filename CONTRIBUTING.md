# Contributing to OpenRattle

Thank you for your interest in **OpenRattle** — an independent, community-maintained Apache 2.0 fork of Anthropic's [Rattle](https://github.com/anthropics/rattle) research preview.

> **Coming from `anthropics/rattle`?** Upstream is an unmaintained research preview that is not accepting pull requests. You are warmly welcome to bring bug reports, portability fixes, benchmark harnesses, or research proposals here. Use the **Upstream Redirect** issue template when porting an existing upstream PR or issue so we can preserve full attribution.

---

## 1. Scope & Pull Request Discipline

Rattle is a 13M+ LOC monorepo. Keep every pull request **small, focused, and verifiable**:

- **Good initial PRs:**
  - `antt/` portability, build, CLI, LSP, and non-Linux/Windows checkout ergonomics.
  - Cleanly audited bug fixes (including cherry-picks of vetted upstream PRs).
  - Reproducible benchmarks, CI improvements, and mechanical hygiene scripts.
  - Grounded RFCs for Rattle's 10 open questions (`openrattle/research/`) and small formal models (`openrattle/lean/`).
- **Requires an RFC before implementation:**
  - New target architectures or operating systems (e.g., arm64 / macOS Mach-O).
  - Changes to Rattle's MIR semantics, program logic, surface effect system, or verified O3 backend.
  - New third-party crate dependencies in `antt/Cargo.toml` (`[workspace.dependencies]` is a reviewed allowlist enforced by `antt/devloop.sh`).

Before opening a PR, state clearly:
1. What bug or gap exists and how to reproduce it.
2. Which files and TCB boundaries are touched.
3. The exact **trust level** and commands you ran locally.

---

## 2. Driver-First Build & Verification Gates

### Repository-Wide OpenRattle Gate

Run the OpenRattle hygiene gate before every commit and PR:

```bash
./scripts/check_openrattle.sh
```

This checks:
1. All upstream `LICENSE`, `NOTICE`, and `third_party/` license files match `upstream-main` verbatim (`scripts/check_notices.py`).
2. Every file modified relative to `upstream-main` carries an Apache 2.0 Section 4(b) modification notice.
3. `openrattle/ledger/results.jsonl` (when present) passes schema, trust-level, and hash validation (`scripts/check_openrattle_ledger.py`).
4. `openrattle/lean/` (when present) has zero escape hatches, compiles with `lake build`, and passes `#print axioms` audit (standard axioms only).
5. Shell/Python scripts and GitHub workflows pass syntax checks.

### Working in `antt/` (`devloop.sh` Outranks Raw Cargo)

`antt/` has an authoritative build and verification driver: [`antt/devloop.sh`](antt/devloop.sh). **Do not substitute raw `cargo test` for `devloop.sh` on Linux** — `devloop.sh` enforces formatting, locked dependencies, 15+ Python tool self-tests, clippy (`-D warnings`), dependency allowlists, `#![forbid(unsafe_code)]` boundaries, `TrustedAdmission` call-site audits, orphan-module checks, recursion stack-budget audits, and Miri staleness records (`miri-checked`).

Rules for `antt/`:
1. **Honor `antt/rust-toolchain.toml`** (`nightly-2026-08-15` with `clippy` and `rustfmt`) and `Cargo.lock` (`--locked`). Never silently bump the toolchain, edition, or dependencies.
2. **Never set `RUSTFLAGS` or `CARGO_ENCODED_RUSTFLAGS`** when running `devloop.sh` (it exits with status 2 because those variables silently override `tools/cfg/*.toml`).
3. **Never disable `overflow-checks = true`** in release profiles (`antt/README.md` notes that wrapping arithmetic can yield proofs of `⊥`).
4. **Choose the right `devloop.sh` tier:**
   ```bash
   cd antt
   # Ordinary PR (non-kernel, non-cache):
   FMT_CHECK=1 ./devloop.sh --landing

   # Any PR touching kernels/, antt-core, antt-terms, or proof checking:
   FMT_CHECK=1 ./devloop.sh --landing --kernel

   # Any PR touching the cache, concurrency, step counting, memory/stack limits, or audit builds:
   FMT_CHECK=1 ./devloop.sh
   ```
5. **Miri tripwires:** If your change modifies unsafe code in `crates/antt-appendvec`, `kernels/judge/src/raw.rs`, or `kernels/proved/store/`, you must re-run `bash <crate>/miri.sh` on Linux and update `<crate>/miri-checked` with your PR (never fake the record).

### Mandatory Fresh-Cache + Aeneas-Verified Kernel Recheck

Any PR touching `antt/kernels/**`, `antt/crates/antt-core/**`, `antt/crates/antt-terms/**`, `antt/crates/antt-elab/**`, or proof checking MUST pass BOTH a fresh-cache check and a slow-kernel `antt-core` recheck on Linux (also enforced automatically in `.github/workflows/ci-antt.yml`):

```bash
cd antt
cargo build --release --locked -p antt -p antt-core

# 1. Cold check with zero cache reads or writes (fresh-cache-fast):
target/release/antt check --no-cache lib

# 2. Populate a brand-new empty cache dir (no --interfaces, no --recheck-links)
#    and recheck with BOTH the fast kernel and the Aeneas-verified slow kernel (verified-kernel-aeneas):
FRESH_CACHE="$(mktemp -d)"
trap 'rm -rf "$FRESH_CACHE"' EXIT
ANTT_CACHE_DIR="$FRESH_CACHE" target/release/antt check lib
target/release/antt-core --kernel both --show std.Nat.add_comm "$FRESH_CACHE"
```

> **Non-Linux note:** Per [`antt/docs/overview.md`](antt/docs/overview.md), [`antt/crates/antt-core/src/lib.rs`](antt/crates/antt-core/src/lib.rs), and [`antt/docs/kernel/proved.md`](antt/docs/kernel/proved.md), AnTT's on-disk artifact cache and the proved kernel (`kernels/proved`) run on **Linux alone** — on macOS, `antt` does not write cache files (`antt-core` exits 1 with `the inputs hold no item` on an empty directory) and `--kernel proved`/`--kernel both` exit with status 2. On macOS, limit local claims to `local-check` (`cargo check`/`cargo test` or in-memory `antt check`), and rely on Linux CI (or a Linux container) for `fresh-cache-fast` and `verified-kernel-aeneas`.

### CI Cost Protection (Maintainer Approval Required on PRs)

OpenRattle has no dedicated CI funding and uses two layers of protection so untrusted or drive-by PRs never burn Actions minutes:

1. **Repository-level gate:** `Tom-R-Main/OpenRattle` sets `fork-pr-contributor-approval` to **`all_external_contributors`**, blocking any external fork PR before GitHub even parses its workflow files.
2. **Workflow label gate:** Both `.github/workflows/ci-antt.yml` and `.github/workflows/openrattle-gates.yml` run on PRs **only** when `@Tom-R-Main` explicitly applies the `ci:approved` label (remove and re-apply to re-run after new pushes) or triggers `workflow_dispatch`. Contributors should always run `./scripts/check_openrattle.sh` locally before requesting review. Optional [GitHub Sponsors](https://github.com/sponsors/Tom-R-Main) funding goes 100% toward scaling CI compute and infrastructure for community PRs.

> **CI scope note:** `.github/workflows/ci-antt.yml` currently covers `antt/` (`devloop.sh` plus the `antt/lib` 85-module fresh-cache + `antt-core --kernel both` smoke recheck) on standard `ubuntu-latest` runners. Full `rattle/**` Bazel bootstraps and `x86-model/**` Lean builds are not yet run in GitHub Actions and must be verified on dedicated x86-64 Linux hardware.

---

## 3. Trust Levels & Zero Escape-Hatch Policy

### Trust Ladder

Always state the exact trust level achieved when reporting results in PRs, issues, or `openrattle/ledger/results.jsonl`:

1. `unproved` — `--unproved`, `proved = False`, holes, static diff-only audits, or unchecked draft code.
2. `local-check` — executed local compile/lint/unit/tool check, `NAME.dev`, or bare `lake build` without axiom audit.
3. `fast-kernel` — `antt check` (`kernels/judge`) or `bazel build`, possibly using a warm cache.
4. `fresh-cache-fast` — `antt check --no-cache` or fresh empty `ANTT_CACHE_DIR` with no `--interfaces` / `--recheck-links`.
5. `verified-kernel-aeneas` — Linux `antt-core` second-kernel recheck via `kernels/proved` (`--kernel proved` or `--kernel both`) over a fresh cache directory populated by `antt check` (without `--no-cache`), with `--show` and audited axioms/extensions (note: the Lean soundness proof for `kernels/proved`'s rules is unpublished per `antt/README.md` fn 5).
6. `lean-checked` — Lean 4 `lake build` plus `#print axioms` audit permitting only `propext`, `Classical.choice`, and `Quot.sound` (applies to Lean 4 artifacts such as `openrattle/lean/` and `x86-model/`, not Rattle `.rt` binaries).

### Forbidden Escape Hatches

PRs that introduce any of the following without an explicit, documented maintainer exception will be rejected:

- **In Lean (`openrattle/lean/`):** `sorry`, `admit`, `native_decide`, `decide +native` (`+native`), `bv_decide`, custom `axiom`, `opaque`, `@[extern]`, `implemented_by`, `unsafe`, or `maxHeartbeats 0`.
- **In AnTT / Rattle verified targets:** unapproved `axiom` declarations, `?` holes or `--allow-holes`, `proved = False` or `--unproved`, trusting stale caches or `--interfaces` / `--recheck-links` as final verification, or weakening existing contracts/specifications.
- **Misleading contracts:** Always audit contract patterns carefully (for example, `Some LIMIT` in a match pattern binds a fresh variable `LIMIT` instead of matching a constant — see [`rattle/docs/THREAT_MODEL.md`](rattle/docs/THREAT_MODEL.md#known-holes)).
- **Foreign code (FFI):** Every `extern` contract becomes an axiom; inspect `NAME.verdict.axioms` after an up-to-date rebuild.

---

## 4. Append-Only Verification Ledger

Empirical probes, verified PR audits, and benchmark runs belong in `openrattle/ledger/results.jsonl`:

- **Append-only:** Never edit or delete historical rows. If a prior result is invalidated, append a new row that notes what it supersedes.
- **Honest reporting:** Never fabricate a command run or claim a higher trust level than the tool actually executed.
- Validate with `python3 scripts/check_openrattle_ledger.py`.

---

## 5. Apache 2.0 Compliance, Cherry-Picking & Attribution

OpenRattle strictly honors the [Apache License 2.0](LICENSE):

1. **Preserve all upstream notices and licenses verbatim.** Never delete or modify `LICENSE`, `NOTICE`, `rattle/LICENSE`, `rattle/NOTICE`, `rattle/bootstrap/LICENSE-*`, `antt/LICENSE`, `antt/NOTICE.md`, `antt/mathlib/LICENSE`, `antt/mathlib/NOTICE.md`, `x86-model/{x86,x86-user,x86-run}/NOTICE`, or any file under `third_party/`.
2. **Mark modified upstream files (Apache 2.0 §4(b)).** Any file modified relative to `upstream-main` MUST carry a prominent notice near the top of the file (within the first 40 lines), for example:
   - Rust / Rattle: `// Modified by OpenRattle contributors (see CHANGELOG.md)`
   - Shell / Python / TOML / YAML / Bazel: `# Modified by OpenRattle contributors (see CHANGELOG.md)`
   - AnTT / Lean: `-- Modified by OpenRattle contributors (see CHANGELOG.md)`
   - Markdown: `<!-- Modified by OpenRattle contributors (see CHANGELOG.md) -->`
   `scripts/check_notices.py` enforces this mechanically. Also record material changes in [`CHANGELOG.md`](CHANGELOG.md).
3. **Clean cherry-picking & `Co-authored-by:` attribution.** When porting a commit or PR from `anthropics/rattle` (or another Apache-2.0-compatible source):
   - Preserve the original author's credit via Git commit authorship or a `Co-authored-by: Name <email>` trailer (using the contributor's public GitHub email or `<id>+<handle>@users.noreply.github.com`).
   - Reference the upstream PR/issue URL in the commit message and PR description.
   - Verify the diff locally and against CI gates; never merge an upstream PR blindly.
   - Do **not** spam `anthropics/rattle` issues or PR threads with automated promotional comments.
4. **Trademarks (Apache 2.0 §6).** Do not use Anthropic's trademarks or imply Anthropic endorsement. Refer to this fork as **OpenRattle** and describe upstream accurately as "Anthropic's Rattle research preview".
5. **Inbound contributions (Apache 2.0 §5).** Unless explicitly stated otherwise, contributions submitted to OpenRattle are licensed under the Apache License 2.0.
