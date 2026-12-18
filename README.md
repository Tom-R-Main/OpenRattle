<!-- Modified by OpenRattle contributors (see CHANGELOG.md). Derived from Anthropic's Rattle README (Apache License 2.0). -->

# OpenRattle

An independent, community-maintained Apache 2.0 fork of Anthropic's [Rattle](https://github.com/anthropics/rattle) research preview (tracked on `upstream-main` at `3237c1496`). OpenRattle is not affiliated with, endorsed by, or maintained by Anthropic PBC.

> [!WARNING]
> Like upstream Rattle and AnTT, OpenRattle is **not security audited** and contains known soundness and frontend holes documented in [rattle/docs/THREAT_MODEL.md](rattle/docs/THREAT_MODEL.md) and [antt/docs/overview.md](antt/docs/overview.md). Do not deploy it in production or run it against untrusted source code, build files, or shared caches.

## Why this fork exists

Anthropic released Rattle, the AnTT proof assistant, and `x86-model` under the Apache License 2.0 as an unmaintained research preview that does not accept contributions. Within a day of publication, real bug fixes, portability patches, and multi-target experiments began piling up in upstream pull requests with nowhere to land.

OpenRattle exists to keep that work moving without breaking upstream compatibility or lowering verification standards:

- **Stay cleanly synced with upstream.** `upstream-main` mirrors `anthropics/rattle` fast-forward only; OpenRattle changes live on `main` (and mostly in additive directories) so future upstream snapshots merge cleanly.
- **Curate and verify community fixes.** We triage open issues and PRs from `anthropics/rattle`, test patches against real gates, and preserve original authorship (`Co-authored-by:`) and Apache 2.0 notices.
- **Make the toolchain usable outside Anthropic's setup.** We do not have Anthropic's unreleased internal models. Rather than trying to brute-force 13M lines of proofs, OpenRattle focuses first on making what already exists stable, portable (macOS/Windows/non-Bazel ergonomics), and auditable with open and publicly available tools.
- **Work through Rattle's open questions methodically.** Each of the 10 open questions from upstream has a codebase-grounded RFC and a small zero-dependency Lean 4 prototyping core so semantics and trade-offs can be tested in seconds before touching the full monorepo.

## Repository layout

| Path | Contents |
|---|---|
| [`rattle/`](rattle/README.md) | Upstream Rattle language: self-hosted verified compiler, program logic, standard library, and examples (`exprc`, `zlib`, `ray_tracer`) |
| [`antt/`](antt/README.md) | Upstream AnTT proof assistant (Cartesian cubical type theory in Rust, `kernels/judge`, Aeneas-verified `kernels/proved`, and translated Mathlib) |
| [`x86-model/`](x86-model/README.md) | Upstream formal x86-64 processor and Linux user-space models in Lean 4 and AnTT |
| [`skills/`](skills/) | Upstream Rattle and AnTT agent skills (kept verbatim) |
| [`.agents/skills/rattle/`](.agents/skills/rattle/SKILL.md) | OpenRattle `rattle` skill grounded in Rust, Lean 4, and `mathwork` verification hygiene, plus `scripts/rattle-gates.sh` |
| [`openrattle/triage/`](openrattle/triage/upstream-prs-and-issues.md) | Audits of upstream PRs and issues, 4-wave [cherry-pick queue](openrattle/triage/cherry-pick-queue.md), and contributor onboarding templates |
| [`openrattle/research/`](openrattle/research/README.md) | Priority matrix and codebase-grounded RFCs for all 10 Rattle open questions |
| [`openrattle/lean/`](openrattle/lean/README.md) | Zero-dependency Lean 4 (`v4.35.0`) prototyping scaffold for contract, effect, stack-bound, and trust-level metatheory |
| [`openrattle/ledger/`](openrattle/ledger/README.md) | Append-only verification ledger (`results.jsonl`) tracking every check with its exact command and trust level |
| [`scripts/`](scripts/) | Mechanical gates for Apache 2.0 notices, ledger append-only integrity, Lean escape-hatch bans, and `#print axioms` audits |

See [OPENRATTLE.md](OPENRATTLE.md) for full governance details, [UPSTREAM_SYNC.md](UPSTREAM_SYNC.md) for branch sync rules, and [Anthropic's original README](https://github.com/anthropics/rattle/blob/main/README.md) for the upstream release overview and demos.

## Initial focus

A 13M+ LOC monorepo will burn out reviewers if everything changes at once. OpenRattle's first wave stays tightly scoped:

1. **`antt/` portability and ergonomics:** macOS Apple Silicon and Windows checkout/CRLF fixes, deterministic CLI/LSP behavior, and Python devloop tool portability.
2. **Vetted upstream PR curation:** Landing low-risk, verified community patches from [openrattle/triage/cherry-pick-queue.md](openrattle/triage/cherry-pick-queue.md) with clean attribution.
3. **Strict verification gates:** Running `antt/devloop.sh` on Linux, cold `antt check --no-cache`, and second-kernel `antt-core --kernel both` rechecks whenever kernel or proof-checking code changes.
4. **High-leverage open questions first:** Contract legibility (catching silent spec traps like `Some LIMIT`) and non-Bazel toolchain ergonomics before large compiler rewrites.

## Open questions roadmap

All 10 open questions from upstream Rattle are tracked under [openrattle/research/README.md](openrattle/research/README.md), ranked by community leverage and feasibility with publicly available models:

| Priority | Topic | RFC |
|---|---|---|
| P0 | Contract legibility and the "pit of success" | [02-contract-legibility.md](openrattle/research/02-contract-legibility.md) |
| P0 | Toolchain, reproducible builds, and package management | [10-toolchain-and-packages.md](openrattle/research/10-toolchain-and-packages.md) |
| P1 | Unified surface effect system | [01-effects.md](openrattle/research/01-effects.md) |
| P1 | Incremental adoption in Rust, JS, JVM, and .NET | [09-incremental-adoption.md](openrattle/research/09-incremental-adoption.md) |
| P1 | Abort-freedom for stack and heap overflows | [03-resource-bounds.md](openrattle/research/03-resource-bounds.md) |
| P2 | Compositional verified FFI | [05-verified-ffi.md](openrattle/research/05-verified-ffi.md) |
| P2 | More target architectures and OSes (incl. ARM64 Mach-O) | [07-more-targets.md](openrattle/research/07-more-targets.md) |
| P2 | Scaling verification to distributed systems | [08-scaling-verification.md](openrattle/research/08-scaling-verification.md) |
| P3 | Rattle for freestanding kernel development | [06-kernel-development.md](openrattle/research/06-kernel-development.md) |
| P3 | Proving liveness and constant-time properties | [04-liveness-and-constant-time.md](openrattle/research/04-liveness-and-constant-time.md) |

## Verification discipline

Every PR, benchmark, and ledger entry states the highest trust level actually executed:

`unproved` < `local-check` < `fast-kernel` < `fresh-cache-fast` < `verified-kernel-aeneas` < `lean-checked` *(Lean 4 artifacts only)*

- **No silent escape hatches:** `proved = False`, `unproved`, `?` holes, unapproved axioms, `sorry`, `admit`, `native_decide`, `bv_decide`, `unsafe`, and `maxHeartbeats 0` are rejected by mechanical gates.
- **No stale-cache verdicts:** Kernel and proof-checking PRs require both `antt check --no-cache` and a fresh empty `ANTT_CACHE_DIR` rechecked on Linux by `antt-core --kernel both` (note: per [antt/docs/core-checker.md](antt/docs/core-checker.md), `antt-core` is a second check rather than a fully independent checker, and the Lean proof of `kernels/proved`'s rules is unpublished).
- **Run the local gate before opening a PR:**
  ```sh
  ./scripts/check_openrattle.sh --strict
  ```

## Getting started

Read [GETTING_STARTED.md](GETTING_STARTED.md) for all four setup paths (macOS/Linux AnTT quickstart, Lean 4 companion scaffold, Linux `antt-core` second-kernel recheck, and full x86-64 Linux Rattle builds).

- **Fastest start in AnTT (macOS or Linux, ~3–4 min first build, <1s checks after):**
  ```sh
  ./scripts/quickstart.sh
  ```
  Builds `antt` into `~/.cache/openrattle/antt-target`, verifies [openrattle/examples/quickstart-antt](openrattle/examples/quickstart-antt/README.md) (`19` declarations, `0` holes, `0` axioms), and runs OpenRattle's hygiene gates.
- **Run OpenRattle's governance, notice, ledger, and Lean 4 checks:**
  ```sh
  ./scripts/check_openrattle.sh --strict
  ```
- **Build and audit the Lean 4 contract-calculus scaffold (Lean `v4.35.0`, zero Mathlib download):**
  ```sh
  cd openrattle/lean && lake build && lake env lean scripts/PrintAxioms.lean
  ```
- **Read the upstream language and proof guides:** [rattle/docs/GUIDE.md](rattle/docs/GUIDE.md), [antt/docs/primer.md](antt/docs/primer.md), [rattle/README.md](rattle/README.md), and [x86-model/README.md](x86-model/README.md).
- **Use with coding agents:** Load [.agents/skills/rattle/SKILL.md](.agents/skills/rattle/SKILL.md) (or upstream [skills/](skills/)).

## Contributing, CI policy, and sponsorship

Contributions are welcome, including fixes originally proposed on `anthropics/rattle` (use the **Upstream Redirect** issue template so authorship is preserved cleanly; please do not spam upstream threads). Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

**CI cost protection:** OpenRattle is run without dedicated funding, so external fork PRs require maintainer approval (`all_external_contributors`) and PR workflows only run after `@Tom-R-Main` applies the `ci:approved` label. Please run `./scripts/check_openrattle.sh --strict` (and `antt/devloop.sh` on Linux when touching `antt/`) locally before requesting review.

Everything here stays free under Apache 2.0 with no expectation of personal financial return. Optional [GitHub Sponsors (`@Tom-R-Main`)](https://github.com/sponsors/Tom-R-Main) support goes 100% toward CI compute, infrastructure, and tooling so we can run more automated verification for outside contributors.

## License and attribution

OpenRattle is licensed under the [Apache License 2.0](LICENSE), except where a folder's `NOTICE` or `third_party/` license file states otherwise.

- Original upstream software: Copyright 2026 Anthropic PBC ([NOTICE](NOTICE)).
- All upstream `LICENSE`, `NOTICE`, sub-project notice files (`rattle/NOTICE`, `rattle/compiler/backend/codegen/optimizing/NOTICE`, `antt/NOTICE.md`, `antt/mathlib/NOTICE.md`, `x86-model/{x86,x86-user,x86-run}/NOTICE`), and `third_party/` license trees are preserved verbatim and checked mechanically by [scripts/check_notices.py](scripts/check_notices.py).
- Full upstream acknowledgments and related work are in [rattle/RELATED_WORK.md](rattle/RELATED_WORK.md) and [antt/docs/sources.md](antt/docs/sources.md).
