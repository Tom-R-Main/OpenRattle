# Upstream PR & Issue Triage (`anthropics/rattle`)

- **Snapshot timestamp:** `2026-12-18T22:40:00Z` (updated with PR `#45`)
- **Upstream repository:** `https://github.com/anthropics/rattle`
- **Base commit audited:** `3237c1496bb7566637d2bacf51c67d8c984d4e56` (`Initial release`)
- **Upstream status:** Research preview — not maintained and not accepting contributions (`README.md`, `antt/README.md`).
- **Triage method:** Read-only inspection via `gh pr list/view/diff` and `gh issue list/view`, cross-checked directly against local source files in `/Users/thomasmain/projects/openrattle`. No upstream comments, PRs, or issues were created, and no upstream files were edited.

---

## Summary Counts

| Category | Count | Items |
| --- | ---: | --- |
| **Open PRs — Tier A (Near-term cherry-pick)** | 7 | `#45`, `#41`, `#40`, `#39`, `#25`, `#17`, `#23` |
| **Open PRs — Tier B (Valuable, needs deeper verification/scoping)** | 3 | `#22`, `#21`, `#38` |
| **Open PRs — Tier C (Architectural / RFC track)** | 1 | `#3` |
| **Open PRs — Tier D (Spam / out-of-scope)** | 1 | `#27` |
| **Total Open PRs** | **12** | |
| **Open Issues — Technical bugs & portability** | 9 | `#42`, `#20`, `#19`, `#18`, `#9`, `#8`, `#7`, `#6`, `#4` |
| **Open Issues — Design, roadmap & governance** | 6 | `#33`, `#31`, `#24`, `#13`, `#5`, `#2` |
| **Open Issues — Noise, off-topic & low-signal** | 14 | `#37`, `#36`, `#35`, `#34`, `#32`, `#30`, `#29`, `#28`, `#26`, `#16`, `#15`, `#11`, `#10`, `#1` |
| **Total Open Issues** | **29** | |

---

## Part 1: Open Pull Requests (All 12 Audited)

### Tier Classification Criteria

- **Tier A — Ready for near-term cherry-pick with standard gate:** Real bug or clear DX/perf win verified against local source, minimal & sound diff, zero changes to trusted proof kernels (`kernels/judge`, `kernels/proved`, `antt-terms`, `antt-core`), standard test gate applies.
- **Tier B — Valuable, needs deeper verification / frontend audit / scoping:** Real fix or useful artifact, but touches verified `.rt` compiler sources (requiring full Rattle bootstrap + AnTT proof check), third-party licensed trees, or external comparison docs needing independent reproduction and re-homing.
- **Tier C — Large architectural / research track:** Multi-thousand-line new backend/target or foundational change; route into OpenRattle's Open Questions RFC process with full fresh-cache + `antt-core` slow-kernel recheck.
- **Tier D — Out-of-scope / spam / vandalism:** Reject immediately.

---

### PR Audit Matrix

| PR | Tier | Area / Trust Boundary | Files (`+/-`) | Bug Verified Locally? | Trusted Kernel Touched? | Required Verification Gate | Author & `Co-authored-by:` Attribution |
| --- | :---: | --- | --- | :---: | :---: | --- | --- |
| **#45** | **A** | `antt-lsp` UTF-16 line positions | 2 (`+44/-7`) | Yes (`antt-lsp/src/position.rs:16-89`) | No *(LSP editor protocol only)* | `FMT_CHECK=1 ./devloop.sh antt-lsp` + `cargo test --locked -p antt-lsp` | `Ilia Ershov` (`@ilia-ershov`; extract trailer from commit at cherry-pick time) |
| **#41** | **A** | `antt-cli` CLI parsing | 2 (`+49/-23`) | Yes (`antt-cli/src/lib.rs:5936-5995`) | No | `FMT_CHECK=1 ./devloop.sh --landing antt-cli` + `antt` `cli_flags` test | `404khai <160283456+404khai@users.noreply.github.com>` *(upstream commit also lists `capy-ai[bot]`)* |
| **#40** | **A** | Repo root `.gitattributes` | 1 (`+11/-0`) | Yes (no `.gitattributes` exists) | No | `git -c core.autocrlf=true` clone test + `scripts/check_openrattle.sh` | `404khai <160283456+404khai@users.noreply.github.com>` *(upstream commit also lists `capy-ai[bot]`)* |
| **#39** | **A** | `rattle/logic/floats` config | 1 (`+3/-1`) | Yes (`rattle/logic/floats/antt-project.json`) | No | Cold `antt check --no-cache .` and `antt check src` in `rattle/logic/floats` | `404khai <160283456+404khai@users.noreply.github.com>` *(upstream commit also lists `capy-ai[bot]`)* |
| **#25** | **A** | `antt-text` IDE analysis | 2 (`+29/-31`) | Yes (`antt-text/src/ide.rs:149-405`) | No *(IDE layer only; `antt-text` still triggers API-misuse check in `devloop.sh`)* | `FMT_CHECK=1 ./devloop.sh --landing antt-text` + `antt-lsp` / `cli_info_fillings` / `cli_no_module` | `meiiie <156531153+meiiie@users.noreply.github.com>` (PTMH-NMH) |
| **#17** | **A** | `rattle/compiler/antt-facade` | 2 (`+5/-0`) | Yes (`antt-facade/src/positions.rs:146-165`) | No *(facade parser utility)* | Bazel `//compiler/antt-facade/...` tests | `Vincent Koc` (`@vincentkoc`; extract trailer from commit at cherry-pick time) |
| **#23** | **A** | `rattle/compiler/antt-facade` | 2 (`+15/-3`) | Yes (`antt-facade/src/parsed.rs:211-218`) | No *(facade AST canonicalizer)* | Bazel `//compiler/antt-facade/...` tests | `Vincent Koc` (`@vincentkoc`; extract trailer from commit at cherry-pick time) |
| **#22** | **B** | `rattle/compiler/syntax/expand` (`.rt` + `third_party/rust`) | 3 (`+25/-12`) | Yes (`rs_text.rt:124-139`, `docs.rt:205-221`) | No *(Rattle compiler `.rt` frontend + vendored file)* | Full Linux Bazel Rattle build + AnTT proof check for `syntax/expand` + Apache 2.0/third-party notice check | `Vincent Koc` (`@vincentkoc`; extract trailer from commit at cherry-pick time) |
| **#21** | **B** | `rattle/compiler/syntax/expand` (`.rt` + dialect test) | 2 (`+9/-5`) | Yes (`splice/eager.rt:237-270`) | No *(Rattle compiler `.rt` frontend)* | Full Linux Bazel Rattle build + AnTT proof check + `//tests/dialect/scopes/...` | `Vincent Koc` (`@vincentkoc`; extract trailer from commit at cherry-pick time) |
| **#38** | **B** | Root `docs/` external benchmark | 1 (`+210/-0`) | Partial (AnTT citations match; benchmark unverified locally) | No | Re-home out of upstream `docs/`, independently reproduce AnTT numbers, separate third-party system claims | `Drake Stapleton` (`@drakestapleton`; extract trailer from commit at cherry-pick time) |
| **#3** | **C** | `rattle/bootstrap/apple/`, `rattle/reference/`, `rattle/logic/`, `minirust`, root READMEs | 32 (`+4348/-203`) | Scoped architecture review (14 commits) | **Yes — touches `rattle/logic/` & `rattle/reference/` proofs** | Open Question #7 RFC + fresh-cache `antt check` + `antt-core` slow-kernel recheck + Linux bootstrap regression | `eugene` (`@eugenebokhan`; extract trailer from commit at cherry-pick time) |
| **#27** | **D** | Entire repo (deletes 59,151 files) | 59,151 (`+0/-13271239`) | N/A — vandalism/spam | N/A | Reject immediately | `bond15` (do not attribute or merge) |

---

### Detailed Per-PR Technical Audits

#### PR #45 — `Fix AnTT LSP positions at CR and CRLF line breaks` (**Tier A**)
- **Branch:** `positions` (`ilia-ershov`, `+44/-7` across 2 files)
- **Files:** `antt/crates/antt-lsp/src/position.rs` (`+12/-5`), `antt/crates/antt-lsp/src/tests.rs` (`+32/-2`)
- **Cross-check against local tree:** Confirmed at `antt/crates/antt-lsp/src/position.rs:16-89`. `LineIndex::line_span` already strips both `\n` and `\r`, but `new()` only split on `\n`, `position()` used raw `starts[line]..offset`, `offset()` ignored `\r`, and `range_json()` shrunk diagnostics covering only `\r` of a `\r\n` pair to an empty range.
- **Soundness & minimality:** Exceptional quality. Brings `LineIndex` into full LSP 3.17 compliance (`\n`, `\r\n`, lone `\r`) while preserving AnTT's parser rejection of carriage returns. Author verified `FMT_CHECK=1 ./devloop.sh antt-lsp` on Linux arm64, 29 tests in debug/release on macOS arm64, and exhaustive equivalence against `vscode-languageserver-textdocument` 1.0.16 across all 97,656 strings up to length 7 over `{a, λ, 𝕀, CR, LF}`.
- **Gate:** `FMT_CHECK=1 ./devloop.sh antt-lsp` plus `cargo test --locked -p antt-lsp`.

#### PR #41 — `fix(antt): exit 2 when a help request names no command` (**Tier A**)
- **Closes:** Issue `#20`
- **Commit:** `eacdad4091` on branch `oss/20-antt-help-name`
- **Files:** `antt/crates/antt-cli/src/lib.rs` (`+26/-13`), `antt/crates/antt/tests/cli_flags.rs` (`+23/-10`)
- **Cross-check against local tree:** Confirmed at `antt/crates/antt-cli/src/lib.rs:5937-5952`. `of` extracts the second arg for `help`/`--help`/`-h`, but `of.and_then(|cmd| help_for(cmd, registry))` discards `Some(cmd)` when `help_for` returns `None`, falling through into the general help branch that prints full usage to stdout and exits `0`. Meanwhile `antt NAME --help` skips that branch and hits lines `5987-5995`, exiting `2`.
- **Soundness & minimality:** Very clean. Extracts `no_such_command(word: &str) -> ExitCode` and routes `help_first` + `Some(cmd)` with `help_for(...) == None` to it. Preserves `antt help` / `--help` / `-h` (no arg) exiting `0`. Regression test in `cli_flags.rs` covers `help frobnicate`, `--help frobnicate`, `-h frobnicate`, `help chek`, `help --version`, and empty help invocations.
- **Gate:** `FMT_CHECK=1 ./devloop.sh --landing antt-cli` plus `cargo test --locked -p antt --test cli_flags`.

#### PR #40 — `Add .gitattributes so a CRLF checkout can check files` (**Tier A**)
- **Closes:** Issue `#19`
- **Commit:** `d85cf73f4a` on branch `oss/19-gitattributes`
- **Files:** `.gitattributes` (`+11/-0`, new file)
- **Cross-check against local tree:** Confirmed `.gitattributes` does not exist at repo root. AnTT strictly rejects U+000D (`\r`) in `.antt` and `antt-project.json` by design (`antt/crates/antt-text/src/lexer.rs:249`, `antt/crates/antt-elab/src/project/file.rs:80`).
- **Soundness & minimality:** Deliberately narrow — pins ONLY `*.antt text eol=lf` and `antt-project.json text eol=lf`, avoiding `* text=auto eol=lf` so vendored CRLF license files and binary test fixtures (JPEGs, PNG, binary stdin/stdout fixtures, `erased_control.rt`) are not disturbed. Zero impact on upstream files.
- **Gate:** Verify fresh clone with `git -c core.autocrlf=true` produces LF on `.antt` and `antt-project.json` while leaving binary fixtures byte-identical; run `scripts/check_openrattle.sh`.

#### PR #39 — `logic/floats: enable the char and string extensions (#18)` (**Tier A**)
- **Closes:** Issue `#18`
- **Commit:** `8490f5d578` on branch `oss/18-floats-native-extensions`
- **Files:** `rattle/logic/floats/antt-project.json` (`+3/-1`)
- **Cross-check against local tree:** Confirmed `rattle/logic/floats/antt-project.json` currently declares `"native-extensions": ["nat"]` while mounting `RattleSep` (`../sep`) and `RattleTriples` (`../triples`), both of which declare `["nat", "char", "string"]` and transitively mount `rattle/logic/semantics/language` (`["nat", "char", "string"]`, which imports `Prim.Native.String`).
  - *Audit note:* PR #39's body cites `logic/semantics/ieee` as already carrying all three extensions; local inspection shows `rattle/logic/semantics/ieee/antt-project.json` actually has `["nat"]` only. This does **not** invalidate the fix for `floats` (which mounts `sep` and `triples`), and `ieee` does not mount `semantics/language`.
- **Soundness & minimality:** Minimal 3-line JSON change. Adding `char` and `string` native extensions to `floats/antt-project.json` does not weaken kernel soundness for `floats/src` (which already uses `nat` and does not invoke `char`/`string` primitives), and fixes whole-project `antt check .`.
- **Gate:** Run cold `antt check --no-cache .` and `antt check --no-cache src` inside `rattle/logic/floats` with built `antt` binary.

#### PR #25 — `antt: index core declarations alongside their uses` (**Tier A**)
- **Commit:** `83a7791120` on branch `antt-index-core-declarations`
- **Files:** `antt/crates/antt-text/src/ide.rs` (`+20/-31`), `antt/crates/antt-text/src/tests.rs` (`+9/-0`)
- **Cross-check against local tree:** Confirmed at `antt/crates/antt-text/src/ide.rs:149-405`. Currently, every `definition()` and `hover()` miss in `ref_at()` falls back to `site_at()`, which linearly scans `self.sites` via `TextMap::least`. Because `antt tokens` queries both hover and definition at every token (including keywords), large `.core.antt` exports suffer $O(T \cdot D)$ scans.
- **Soundness & edge-case audit:** Audited `Session::site()` and `self.sites.insert(...)` in `antt/crates/antt-text/src/session.rs:299-301, 797-818`. Every entry inserted into `self.sites` comes exclusively from admitted `ItemRef::Def`, `ItemRef::Data`, or `ItemRef::Record`, which matches the exact set enumerated by `declared_names(&session)` in `ide.rs:306-327`. Declaration spans and reference spans are disjoint, so merging them into a single sorted `names: Vec<(Span, String)>` with `partition_point` preserves exact lookup semantics while reducing misses to $O(\log(R + D))$. Author reported median `antt tokens` speedup on `List.core.antt` (208,499 tokens) from `2,276 ms` to `697 ms` (3.26x) with byte-identical output across 2,293 core fixtures.
- **Gate:** `FMT_CHECK=1 ./devloop.sh --landing antt-text` (which also runs `antt-text`'s API-misuse release test `antt_text_doors`), plus `antt-lsp` and `antt` CLI token/info tests.

#### PR #17 — `fix(antt): stop argument lookup at the product sign` (**Tier A**)
- **Commit:** `646205b498` on branch `fix/antt-product-arguments`
- **Files:** `rattle/compiler/antt-facade/src/positions.rs` (`+2/-0`), `rattle/compiler/antt-facade/tests/check.rs` (`+3/-0`)
- **Cross-check against local tree:** Confirmed at `rattle/compiler/antt-facade/src/positions.rs:146-165`. In `read_arguments()`, `Expr::Seq(items)` iterates both sides of `×` (`Item::Times`), so `rest.clone().nth(index)` walks past `Item::Times(_)` into the right-hand side of a product type/expression (returning `"×"` as the 2nd arg of `m.f` in `m.f a × m.f b c`).
- **Soundness & minimality:** Exact 1-line `.take_while(|item| !matches!(item, Item::Times(_)))` iterator bound plus 3 clear regression assertions (including parenthesized `(b × c)` preserved as a single argument). Does not touch AnTT kernel or Rattle proofs.
- **Gate:** Bazel `rattle/compiler/antt-facade` unit/integration tests (`bazel test //compiler/antt-facade/...`).

#### PR #23 — `fix(antt): ignore grouping parentheses when counting pattern binders` (**Tier A**)
- **Commit:** `24c017eb19` on branch `fix/antt-pattern-grouping`
- **Files:** `rattle/compiler/antt-facade/src/parsed.rs` (`+7/-3`), `rattle/compiler/antt-facade/tests/parsed.rs` (`+8/-0`)
- **Cross-check against local tree:** Confirmed at `rattle/compiler/antt-facade/src/parsed.rs:211-218`. `read_body()` pushes every raw token in `first.0..=last.0` of `case.lhs` onto `self.scope`, so `(` and `)` tokens inflate de Bruijn binder depth for variables bound in the pattern and referenced in `case.body`.
- **Soundness & minimality:** Minimal fix filtering `TokKind::LParen | TokKind::RParen` in `read_body()`, with 2 regression pairs in `tests/parsed.rs`. Note for future follow-up: audit whether curly braces `{...}` (implicit pattern binders) or other grouping punctuation can appear in `case.lhs` and cause an analogous shift.
- **Gate:** Bazel `rattle/compiler/antt-facade` tests (`bazel test //compiler/antt-facade/...`).

#### PR #22 — `fix(expansion): allow bare carriage returns in plain Rust comments` (**Tier B**)
- **Commit:** `28d630d371` on branch `fix/plain-comment-returns`
- **Files:** `rattle/compiler/syntax/expand/src/rs_text.rt` (`+5/-3`), `rattle/compiler/syntax/expand/tests/src/characters.rt` (`+7/-0`), `rattle/third_party/rust/compiler/syntax/expand/src/docs.rt` (`+13/-9`)
- **Cross-check against local tree:** Confirmed bug at `rattle/compiler/syntax/expand/src/rs_text.rt:135`: `may_hold` rejects `\r` whenever `byte_at(unit, 2)` is `/` or `*` or `!`, falsely classifying plain comments like `////`, `/*** ... */`, `//*`, and `/*/` as doc comments. Meanwhile `rattle/third_party/rust/compiler/syntax/expand/src/docs.rt:205-212` already encodes the true Rust doc-comment rule.
- **Why Tier B (not Tier A):**
  1. Modifies `.rt` Rattle compiler source files, and the author explicitly noted they tested via a Rust host build with Rattle proof annotations stripped — **not** under a full Linux Rattle bootstrap or AnTT proof check.
  2. Modifies a file under `rattle/third_party/rust/` (`docs.rt`), which requires Apache 2.0 Section 4(b) modification tracking and checking whether `rattle/third_party/rust/` has mirrored tests or proofs referencing `attribute_for`.
  3. Subtlety to verify: `docs::doc_prefix` adds `&& !comment.starts_with("/**/")` (empty block comment `/**/` is NOT a doc comment — good fix!). Confirm `find_forbidden_in_rs` always passes a valid UTF-8 slice (`text.get(start..end).unwrap_or("")`) at char boundaries and satisfies all Rattle contracts/proofs on `syntax/expand`.
- **Gate:** Full Linux Bazel build + AnTT proof check for `//compiler/syntax/expand/...` + `scripts/check_notices.py`.

#### PR #21 — `fix(expansion): preserve float spelling in concat!` (**Tier B**)
- **Commit:** `e1228fad8c` on branch `fix/compiler-frontend-cases`
- **Files:** `rattle/compiler/syntax/expand/src/splice/eager.rt` (`+8/-5`), `rattle/tests/dialect/scopes/src/literals.rs` (`+1/-0`)
- **Cross-check against local tree:** Confirmed at `rattle/compiler/syntax/expand/src/splice/eager.rt:256-270`. The existing doc comment even acknowledges the edge case (`/// An integer with a float's suffix would keep its leading zeros.`), and `is_suffix` intentionally excludes `f32`/`f64`, causing `concat!(0007f64)` to return `None` (`CannotConcatenate`) instead of `"0007"`.
- **Why Tier B (not Tier A):**
  1. Modifies `.rt` compiler source (`eager.rt`) and was tested only with proof annotations stripped (not a full Rattle/AnTT verified build).
  2. Edge-case check needed during full review: confirm `spelling` passed to `text_of` for `-0_1_f32` or whitespace-padded tokens cannot cause unexpected `strip_suffix` behavior (e.g., verify whether `spelling` is already trimmed by callers of `text_of` and whether hex/binary/octal literals with `f32`/`f64` suffixes — e.g. `0x1f32` which is hex int `0x1f32` with empty suffix vs invalid `0x1_f32` — behave identically to `rustc`).
- **Gate:** Full Linux Bazel build + AnTT proof check for `//compiler/syntax/expand/...` + `//tests/dialect/scopes/...`.

#### PR #38 — `Add reproducible AnTT vs. Omega/Evidentia OMEV02 benchmark comparison` (**Tier B**)
- **Commit:** `bef08b72b2` on branch `bench/antt-vs-omega-evidentia`
- **Files:** `docs/BENCHMARK_ANTT_VS_EVIDENTIA.md` (`+210/-0`)
- **Cross-check against local tree:** The cited upstream facts (commit `3237c1496b`, `antt/crates/antt-tactics/src/linear/reduce.rs` LLL hint pattern, `rattle/bootstrap.sh` statement, `soundness-record.md` findings) are grounded, and the AnTT `x86_64` Colab build/timing commands are reproducible.
- **Why Tier B (not Tier A):**
  1. Drops a third-party comparative benchmark directly into repo-root `docs/` (which does not exist in upstream `anthropics/rattle`). In OpenRattle, community benchmarks belong under `openrattle/benchmarks/` (never polluting upstream root paths).
  2. Same-silicon `x86_64` comparison is explicitly `NOT_RUN` (AnTT measured on `x86_64` Linux EPYC, Omega/Evidentia measured on `arm64` macOS), and none of the numbers have yet been independently reproduced by OpenRattle maintainers into `openrattle/ledger/results.jsonl`.
- **Gate:** Re-home under `openrattle/benchmarks/` if accepted; independently re-run the AnTT benchmark commands and record verified timings in `openrattle/ledger/results.jsonl`.

#### PR #3 — `Build and verify arm64 Mach-O files for macOS and iOS` (**Tier C — RFC Track**)
- **Commits:** 14 commits (`e319c1bd9e`..`ea96fdc434`) on branch `apple-arm64`
- **Files:** 32 files (`+4,348/-203`), including new `rattle/bootstrap/apple/` (`Arm64.antt`, `Darwin.antt`, `Dyld.antt`, `Frame.antt`, `Lib.antt`, `MachO.antt`, `Scalar.antt`, `Word.antt`, `Write.antt`, `build.sh`, `check.sh`, `core.rt`) and edits to `rattle/reference/`, `rattle/logic/guarantees/src/Proofs/Threads.antt`, `rattle/logic/semantics/machine/tests/`, `rattle/third_party/minirust/logic/semantics/language/src/Target.antt`, and root `README.md` / `rattle/README.md`.
- **Why Tier C:**
  1. Directly addresses **Open Question #7 (More targets)** (`openrattle/research/07-more-targets.md`) and represents a serious architectural prototype: target-parameterizing `Target.antt`, `reference/` crate target checks, and verifying a subset of arm64 Mach-O scalar exports + `getpid`/`write` Darwin calls.
  2. Touches proof modules (`rattle/logic/guarantees/`, `rattle/reference/`, `minirust`) and introduces ~3,200 lines of new AnTT machine/ABI/Mach-O semantics (`Arm64.antt`, `MachO.antt`, `Darwin.antt`) that require dedicated TCB review (explicitly noting its stated assumptions: 16 KiB pages, dyld binding without interposition, no signals/errno/blocked calls, reference-frontend trust).
  3. Edits upstream root `README.md` and `rattle/README.md`, which violates OpenRattle's clean upstream-sync separation unless split cleanly.
- **Gate:** Route to Open Question #7 RFC; require independent fresh-cache `antt check --no-cache` + `antt-core` slow-kernel recheck of every theorem in `rattle/bootstrap/apple/` and modified `rattle/reference/` & `rattle/logic/` modules, plus full Linux bootstrap regression verification.

#### PR #27 — `No Thanks` (**Tier D — Spam/Vandalism**)
- **Commit:** `7caae6aff4` on branch `version2` by `bond15`
- **Files:** 59,151 files (`+0/-13,271,239`) — deletes the entire repository.
- **Disposition:** Immediate reject; do not cherry-pick or engage.

---

## Part 2: Open Issues (All 29 Classified)

### A. Substantive Technical Bugs & Portability Issues (9)

| Issue | Author | Verified in Local Tree? | Summary & OpenRattle Action |
| --- | --- | :---: | --- |
| **#42** | `Renanuya` | **Yes** | **Windows checkout blockers:** 3 paths prevent `git clone` checkout on Windows (`antt/crates/antt-refiner/src/con.rs`, `antt/mathlib/third_party/mathlib/src/Names/Con.antt`, and `antt/third_party/cubical/overrides/Cubical.Hits.Pushout.Properties/pushout_iso*.antt` + its symlink in `antt/port/cubical/overrides/`). All 4 entries verified present locally. High-priority portability track (coordinate with `devloop.sh` orphan-module check & cubical `SPELLINGS.tsv`). |
| **#20** | `YourWisemaker` | **Yes** | `antt help NAME` exits 0 and prints full usage when `NAME` is invalid. **Addressed by PR #41 (Tier A).** |
| **#19** | `YourWisemaker` | **Yes** | Missing `.gitattributes` breaks CRLF checkouts (`core.autocrlf=true`). **Addressed by PR #40 (Tier A).** |
| **#18** | `YourWisemaker` | **Yes** | `rattle/logic/floats/antt-project.json` misses `char` and `string` extensions, failing `antt check .` on 354 modules. **Addressed by PR #39 (Tier A).** |
| **#9** | `hermes-agent47` | **Yes** | **Concurrency & fork-path bugs in `x86-model/x86-run/` (`host.c`, `timers.c`):** (1) `host_fork_runner()` (`host.c:550-572`) never resets `timers.c` static `timers`/`count`/`withdrawn` in child runner (`copy == 0`), leaking parent `SI_TIMER` withdrawals to child `host_hear()` (reproduced live by reporter); (2) `shared->signal = 0; start_thread(watch, NULL); shared->signal = SIGKILL;` (`host.c:568-570`) is a C11 data race with `watch`/`end()`; (3) multi-threaded `fork()` without `execve()` in `fork_stand_in()` and `host_fork_runner()` relies on non-POSIX glibc internals. **High-priority bug to fix in OpenRattle.** |
| **#8** | `YourWisemaker` | **Yes** | `antt/docs/primer/src/Snippets.antt:11` imports `subst`, `sym`, `◌∙◌` (`from std.Path use ap, refl, subst, sym, ◌∙◌, ◌≡◌`), reportedly producing 3 unused-import warnings on the primer project. Easy starter fix once verified with built `antt check`. |
| **#7** | `YourWisemaker` | **Yes** | `antt/README.md:49` (`total : sum (7 ∷ 8 ∷ 9 ∷ []) ≡ 24`) fails `antt fmt --check` (which formats to `sum [ 7, 8, 9 ]`). Note: OpenRattle keeps upstream `antt/README.md` clean unless explicitly patched; track as doc errata or upstream-compat patch. |
| **#6** | `YourWisemaker` | **Yes** | **`antt` cache always disabled on macOS:** `linker_build_id()` in `antt/crates/antt-elab/src/artifact.rs:455-457` reads only `/proc/self/exe` + ELF GNU build-id. Implementing `std::env::current_exe()` + Mach-O `LC_UUID` fallback is one of the highest-leverage macOS developer-experience improvements for OpenRattle (needs careful cache-soundness audit since >50% of AnTT's historical soundness bugs came through the cache). |
| **#4** | `robertothais` | **Yes** | **x87 hardware evidence beyond 6 Xeon families:** `x86-model/x86/lean/X86/Chip/IntelFunctions.lean` matches `softfpu` x87 kernels, validated by `x87survey.org` across 1.48T tests / 77 Intel models (Pentium to Arrow Lake) + 53 AMD models. Valuable empirical evidence for tightening `Evidence.measured` in `x86-model`. |

### B. Substantive Design, Roadmap & Governance Discussions (6)

| Issue | Author | Summary & OpenRattle Routing |
| --- | --- | --- |
| **#33** | `DeusData` | *"Plans for this"* — asks whether Rattle will have long-term OSS support. Directly motivates OpenRattle's existence and `OPENRATTLE.md` roadmap. |
| **#31** | `Locotir` | *"Agent-written proofs need harnesses that don't compact context"* — argues context compaction loses exact goal/obligation state during long proof sessions (includes link to author's `nexo` harness). Technical insight routes to **Open Questions #02, #08, #10**. |
| **#24** | `LakBud` | *"Some problems with the language and its purpose, mainly around reviewing specs"* — thoughtful critique of spec reviewability, scattered contracts, and spec-weakening by AI authors; proposes automated "What is Trusted" crate summaries and unambiguous spec lints. Routes directly to **Open Question #02 (`02-contract-legibility.md`)**. |
| **#13** | `GitHub-Zero123` | *"Will official rattlec binaries support reproducible builds?"* — body is largely tongue-in-cheek/satirical about cloud ToS/safety filters, but the underlying question (offline deterministic, reproducible builds for `rattlec`/`antt`) is legitimate and routes to **Open Question #10 (`10-toolchain-and-packages.md`)**. |
| **#5** | `yusirdemir` | *"Did a model ever try to cheat a proof?"* — asks about models weakening contracts when stuck. Directly maps to **Open Question #02** and OpenRattle's anti-escape-hatch policy (`rattle/docs/THREAT_MODEL.md`, `openrattle/ledger/`). |
| **#2** | `KonjacSource` | *"Do you even understand what is CuTT?"* — brief provocation that turned into a substantive 11-comment discussion on UIP, set-truncation (`IsSet`), and translating Lean's Mathlib into Cartesian cubical type theory. Useful FAQ context for `.agents/skills/rattle/references/antt-vs-lean4.md`. |

### C. Noise, Off-Topic, Self-Promotion & Low-Signal Issues (14)

Tracked briefly so maintainers do not spend review cycles re-reading them:

| Issue(s) | Classification | Brief Summary |
| --- | --- | --- |
| `#1` (`DariusSmite`), `#15` (`Eronwin`) | Model/account support complaints | Unrelated to Rattle/AnTT codebase (model safeguards / account bans). |
| `#10` (`MCB-SMART-BOY`), `#30` (`Luckas-Ferreira`), `#34` (`lebaron31`), `#35` (`vgnapuga`), `#36` (`Araq`) | Drive-by commentary / critique | Broad rhetorical questions or hot takes without actionable reproduction or design specs. |
| `#11` (`dawalama`), `#26` (`GrigoryEvko`), `#32` (`CodeAlexx`), `#37` (`aallan`) | External project links / directories | Links to other languages/frameworks or directories mentioning Rattle. |
| `#16` (`TheK0tYaRa`), `#28` (`ahrazzle`), `#29` (`JuanForge`) | Meta / social noise | Repo-settings suggestion, greetings, or memes. |

---

## Part 3: Local macOS (`aarch64-apple-darwin`) Toolchain Verification Probe

Executed read-only against `/Users/thomasmain/projects/openrattle/antt` (without modifying `Cargo.lock` or `rust-toolchain.toml`, and without installing new toolchains; full provenance recorded in [results.jsonl](../ledger/results.jsonl)):

1. **Workspace toolchain contract:**
   - `antt/rust-toolchain.toml` pins `nightly-2026-08-15` (`profile = "minimal"`, `components = ["clippy", "rustfmt"]`), while `antt/README.md` footnote 4 notes stable should work because AnTT uses no nightly features.
   - `antt/Cargo.toml` uses `resolver = "3"`, `edition = "2024"`, and strict allowlisted third-party crates (`libc`, `mimalloc`, `serde_json`, `num-bigint`).
   - Locally installed Rust toolchains: `1.95.0-aarch64-apple-darwin` (default) and `1.97.1-aarch64-apple-darwin`.
2. **Rust `cargo check` probe (isolated target dir `/tmp/openrattle-probe-target`, deleted after probe):**
   - Command: `RUSTUP_TOOLCHAIN=1.97.1 CARGO_TARGET_DIR=/tmp/openrattle-probe-target /usr/bin/time -p cargo check --locked -p antt-core -p antt`
   - **Result:** **PASS (exit `0`)** in `37.56 s` Cargo time (`37.80 s` wall; `45.43 s` user, `2.78 s` sys) with **zero errors and zero warnings**, including `antt-proved`, `antt-judge`, `antt-elab`, `antt-core`, `antt-cli`, and `mimalloc`.
   - **Trust level:** `local-check` (compile/typecheck only on stable `1.97.1`; does **not** prove pinned-nightly equivalence, runtime behavior, or kernel soundness).
3. **`antt/tools/` Python self-tests from `devloop.sh` (CPython `3.15.2` on macOS Apple Silicon):**
   - **18 / 21 PASS**, **3 / 21 FAIL** — all 3 failures are clean, diagnosed macOS / Python-version portability gaps:
     1. `tools/nesting-floor/floor.py --cases` — **FAIL (exit 1):** `killed-namelessly` executes `kill -40 $$`, assuming Linux realtime signals; macOS BSD only defines signals `1..31`, so the child exits `0`.
     2. `tools/sketch-sweep/sweep.py --cases` — **FAIL (exit 1, 9 cases):** `sweep.py:231` runs `ulimit -v <KB> && exec "$@"`, which macOS `/bin/sh` rejects (`ulimit: virtual memory: cannot modify limit: Invalid argument`).
     3. `tools/invisible-characters/invisible_characters.py --check` — **FAIL (exit 1):** Local Python `3.15.2` ships Unicode `17.0.0`, while `crates/antt-text/src/invisible_table.rs` is pinned to Unicode `15.1.0` (CPython `3.13`).
   - Separate exact `devloop.sh` scans:
     - `tools/own-library-paths/own_library_paths.py --check` (including `third_party/`): **PASS (exit 0)** (`0 lines in 0 files of 483 folders`).
     - `tools/private-exposure/private_exposure.py lib/src port/seplogic/src port/collections/src` (warn-only): **PASS (exit 0)** (`303 modules scanned, 91 with exposure`).
