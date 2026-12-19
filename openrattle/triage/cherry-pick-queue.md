# OpenRattle Cherry-Pick & Issue Queue

Ordered backlog for curating verified community fixes from `anthropics/rattle` into OpenRattle while maintaining Apache 2.0 compliance, clean upstream syncs, and mathwork-grade verification discipline.

See [upstream-prs-and-issues.md](upstream-prs-and-issues.md) for full technical audits and [../ledger/results.jsonl](../ledger/results.jsonl) for recorded check provenance.

---

## Cherry-Pick Rules (Mandatory for Every Wave)

1. **Preserve authorship & Apache 2.0 provenance:**
   - Include `Co-authored-by:` for the original upstream author (and note the upstream PR URL + commit SHA in the commit message).
   - For any modified upstream file under `rattle/`, `antt/`, or `x86-model/`, include an Apache 2.0 Section 4(b) modification notice header (or verify via `scripts/check_notices.py`).
   - Never edit upstream `LICENSE` or `NOTICE` files.
2. **Never lower verification gates:**
   - Every AnTT change must pass `FMT_CHECK=1 ./devloop.sh --landing` (or `--landing <crate>` where appropriate) on Linux CI; any change touching `antt/kernels/**`, `antt/crates/antt-core/**`, `antt/crates/antt-terms/**`, or `antt/crates/antt-elab/**` additionally requires `--kernel` plus a fresh-cache `antt check --no-cache` and slow-kernel `antt-core` recheck.
   - Record every completed verification run by appending a new row to `openrattle/ledger/results.jsonl` (never edit existing rows).

---

## Wave 1 — Immediate Low-Risk Cherry-Picks (Tier A: AnTT & Repo Hygiene) — *Staged in OpenRattle Wave 1 PR*

Zero impact on trusted proof kernels; highest immediate contributor DX payoff. All five fixes are cherry-picked onto branch `wave1/upstream-tier-a-fixes` with Apache 2.0 §4(b) notices, original `Co-authored-by:` trailers, local macOS verification logged in `openrattle/ledger/results.jsonl`, and pending maintainer `ci:approved` Linux `devloop.sh` CI.

| Order | Upstream PR | Closes | Target Path(s) | Attribution Trailer | Verification Gate Before Merge |
| :---: | :---: | :---: | --- | --- | --- |
| **1.0** | `#45` (`positions`) | — | `antt/crates/antt-lsp/src/position.rs`, `antt/crates/antt-lsp/src/tests.rs` | `Ilia Ershov` (`@ilia-ershov`; extract `Co-authored-by:` from upstream commit at cherry-pick time) | `FMT_CHECK=1 ./devloop.sh antt-lsp` + `cargo test --locked -p antt-lsp` |
| **1.1** | `#40` (`d85cf73f4a`) | `#19` | `.gitattributes` | `Co-authored-by: 404khai <160283456+404khai@users.noreply.github.com>` *(upstream commit also credits `capy-ai[bot]`)* | `git -c core.autocrlf=true` clone test confirming LF on `*.antt` and `antt-project.json`, binary fixtures untouched; `scripts/check_openrattle.sh` |
| **1.2** | `#41` (`eacdad4091`) | `#20` | `antt/crates/antt-cli/src/lib.rs`, `antt/crates/antt/tests/cli_flags.rs` | `Co-authored-by: 404khai <160283456+404khai@users.noreply.github.com>` | `FMT_CHECK=1 ./devloop.sh --landing antt-cli` + `cargo test --locked -p antt --test cli_flags` |
| **1.3** | `#39` (`8490f5d578`) | `#18` | `rattle/logic/floats/antt-project.json` | `Co-authored-by: 404khai <160283456+404khai@users.noreply.github.com>` | Cold `antt check --no-cache .` (expect 902 modules, 0 errors) and `antt check --no-cache src` in `rattle/logic/floats` |
| **1.4** | `#25` (`83a7791120`) | — | `antt/crates/antt-text/src/ide.rs`, `antt/crates/antt-text/src/tests.rs` | `Co-authored-by: meiiie <156531153+meiiie@users.noreply.github.com>` | `FMT_CHECK=1 ./devloop.sh --landing antt-text` (includes `antt_text_doors` release API-misuse check) + `antt-lsp`, `cli_info_fillings`, `cli_no_module` tests |

---

## Wave 2 — Rattle `antt-facade` Fixes (Tier A: Requires Bazel CI Runner)

Small, well-tested fixes in the Rust `antt-facade` crate used by the Rattle compiler; no `.rt` proof changes.

| Order | Upstream PR | Target Path(s) | Attribution Trailer | Verification Gate Before Merge |
| :---: | :---: | --- | --- | --- |
| **2.1** | `#17` (`646205b498`) | `rattle/compiler/antt-facade/src/positions.rs`, `rattle/compiler/antt-facade/tests/check.rs` | `Vincent Koc` (`@vincentkoc`; extract `Co-authored-by:` from upstream commit `646205b498` at cherry-pick time) | `bazel test //compiler/antt-facade/...` on Linux CI |
| **2.2** | `#23` (`24c017eb19`) | `rattle/compiler/antt-facade/src/parsed.rs`, `rattle/compiler/antt-facade/tests/parsed.rs` | `Vincent Koc` (`@vincentkoc`; extract `Co-authored-by:` from upstream commit `24c017eb19` at cherry-pick time) | `bazel test //compiler/antt-facade/...` on Linux CI *(also open follow-up issue to audit implicit `{...}` pattern grouping)* |

---

## Wave 3 — Verified Rattle `.rt` Frontend Fixes (Tier B: Full Bootstrap & Proof Gate)

Both bugs are real and verified in source, but the upstream PR authors tested them only by compiling stripped Rust without running Rattle's AnTT proof obligations.

| Order | Upstream PR | Target Path(s) | Attribution Trailer | Extra Audit & Verification Gate |
| :---: | :---: | --- | --- | --- |
| **3.1** | `#22` (`28d630d371`) | `rattle/compiler/syntax/expand/src/rs_text.rt`, `.../tests/src/characters.rt`, `rattle/third_party/rust/compiler/syntax/expand/src/docs.rt` | `Vincent Koc` (`@vincentkoc`; extract `Co-authored-by:` from upstream commit `28d630d371` at cherry-pick time) | (1) Verify all AnTT proof obligations for `//compiler/syntax/expand/...` under full Linux Bazel build; (2) verify Apache 2.0 Section 4(b) notice compliance on modified `rattle/third_party/rust/.../docs.rt`; (3) verify `/**/` empty block comment handling matches `rustc` |
| **3.2** | `#21` (`e1228fad8c`) | `rattle/compiler/syntax/expand/src/splice/eager.rt`, `rattle/tests/dialect/scopes/src/literals.rs` | `Vincent Koc` (`@vincentkoc`; extract `Co-authored-by:` from upstream commit `e1228fad8c` at cherry-pick time) | (1) Verify all AnTT proof obligations for `//compiler/syntax/expand/...` and `//tests/dialect/scopes/...`; (2) check edge cases: leading whitespace in `spelling`, negative float literals (`-0_1_f32`), and non-decimal literals (`0xff32`, `0x1_f32`) against `rustc` |

---

## Wave 4 — Benchmarks & Research RFC Tracks (Tier B / Tier C)

Do **not** cherry-pick directly into `main` without scoping and re-homing.

| Item | Tier | Target OpenRattle Track | Required Scoping & Gate |
| --- | :---: | --- | --- |
| **PR `#38`** (`bef08b72b2`, Drake Stapleton) | **B** | `openrattle/benchmarks/` (new dedicated benchmark directory) | Do not merge into upstream root `docs/`. Independently reproduce the AnTT `OmegaExamples.antt` and `antt-core` measurements on documented Linux/macOS hardware, log results in `openrattle/ledger/results.jsonl`, and clearly separate external-system claims (where same-silicon `x86_64` Omega replay is `NOT_RUN`). |
| **PR `#3`** (`e319c1bd9e`..`ea96fdc434`, Eugene Bokhan) | **C** | **Open Question #7 RFC** (`openrattle/research/07-more-targets.md`) | Split out upstream `README.md`/`rattle/README.md` edits; review TCB & Darwin/Mach-O assumptions; run full fresh-cache `antt check --no-cache` + `antt-core` slow-kernel recheck on every `.antt` file in `rattle/bootstrap/apple/` and every modified file in `rattle/reference/` & `rattle/logic/`; verify zero regression on x86-64 Linux bootstrap proofs. |

---

## Priority Queue for Unpatched Upstream Issues (OpenRattle Native Work)

High-leverage issues reported on `anthropics/rattle` that do **not** yet have an upstream PR:

| Priority | Upstream Issue | Scope | Concrete Next Step in OpenRattle |
| :---: | :---: | --- | --- |
| **P1** | **#6** (`YourWisemaker`) | macOS `antt` build-id & cache (`antt/crates/antt-elab/src/artifact.rs:455`) | Implement Mach-O `LC_UUID` via `std::env::current_exe()` fallback behind `#[cfg(target_os = "macos")]`, gated by full `--kernel` + cache-identity tests (remembering >50% of AnTT's historical soundness bugs came through caching). |
| **P1** | **#9** (`hermes-agent47`) | `x86-model/x86-run/` (`host.c:550-572`, `timers.c`) | Fix (1) `timers.c` reset in `host_fork_runner()` child path and (2) atomic/ordered initialization of `shared->signal` before `start_thread(watch, NULL)`; document or redesign multi-threaded `fork()` without `execve()`. |
| **P1** | **#42** (`Renanuya`) | Windows checkout blockers (`con.rs`, `Names/Con.antt`, `pushout_iso*.antt`) | Coordinate rename RFC across `antt-refiner`, `mathlib`, `port/cubical/SPELLINGS.tsv`, and `devloop.sh` orphan-module checks; keep minimal diff from `upstream-main`. |
| **P2** | **macOS `devloop.sh` tools** *(discovered by local probe)* | `antt/tools/nesting-floor/floor.py`, `antt/tools/sketch-sweep/sweep.py` | Guard Linux-only `kill -40` (use platform-valid signal on Darwin) and `ulimit -v` (handle Darwin `RLIMIT_AS` rejection cleanly) so `antt/tools/` self-tests run cleanly on macOS. |
| **P2** | **#4** (`robertothais`) | `x86-model/x86/lean/X86/Chip/` | Audit `x87survey.org` / `softfpu` evidence for extending `IntelFunctions` and validating `AmdFunctions` under Lean 4 verification. |
| **P3** | **#8** & **#7** (`YourWisemaker`) | `antt/docs/primer/src/Snippets.antt:11` & `antt/README.md:49` | Verify with built `antt check` / `antt fmt --check`; fix `Snippets.antt` unused imports and document `Bag` formatting note without causing unnecessary `upstream-main` merge churn. |

---

## Rejected / Closed-Out Upstream Items

- **PR `#27`** (`bond15`, `"No Thanks"`): Deletes 59,151 files (`-13,271,239` lines). Spam/vandalism — permanently excluded.
