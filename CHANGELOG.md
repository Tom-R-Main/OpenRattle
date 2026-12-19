# Changelog

All notable OpenRattle changes relative to Anthropic's upstream `anthropics/rattle` (`upstream-main`) are documented in this file.

This log also serves as the companion change history referenced by Apache 2.0 Section 4(b) modification notices in any upstream files modified by OpenRattle.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Upstream Baseline

- Forked from `anthropics/rattle` `main` at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56` ("Initial release").
- All upstream `LICENSE`, `NOTICE`, sub-project notice files (`rattle/NOTICE`, `rattle/compiler/backend/codegen/optimizing/NOTICE`, `antt/NOTICE.md`, `antt/mathlib/NOTICE.md`, `x86-model/{x86,x86-user,x86-run}/NOTICE`), and all 11 `third_party/` license trees preserved verbatim.

### Added

- **Governance & Fork Identity:** Added [`OPENRATTLE.md`](OPENRATTLE.md), [`CONTRIBUTING.md`](CONTRIBUTING.md), [`UPSTREAM_SYNC.md`](UPSTREAM_SYNC.md), `CHANGELOG.md`, `.gitignore`, and `assets/icon.svg` defining OpenRattle's independent Apache 2.0 fork status, initial scope, six-level trust ladder, zero escape-hatch policy, CI cost-protection rules, and attribution standards.
- **Mechanical Hygiene & Compliance Gates:**
  - `scripts/check_notices.py`: compares against `git merge-base HEAD upstream-main` using `--no-renames`, dynamically discovers and verifies every upstream license/notice file and all 11 `third_party/` license trees verbatim, enforces Apache 2.0 §4(b) modification headers on modified upstream text files, and enforces `CHANGELOG.md` entries for non-comment/binary/deleted upstream files.
  - `scripts/check_openrattle_ledger.py`: validates `openrattle/ledger/results.jsonl` schema, unique 12-hex IDs, trust levels, git-history append-only prefix invariance, optional artifact SHA-256 digests, and Lean axiom-audit bindings.
  - `scripts/check_openrattle.sh`: unified OpenRattle hygiene gate combining notice checks, ledger validation, strict Lean escape-hatch and automatic `PrintAxioms.lean` coverage auditing, and script/workflow checks.
- **GitHub Actions Workflows, Code Ownership & Contributor Templates:**
  - `.github/CODEOWNERS`: protects governance docs, compliance scripts, workflows, Lean `Statements/`, `PrintAxioms.lean`, ledger, and `.agents/skills/rattle/`.
  - `.github/workflows/openrattle-gates.yml`: maintainer-approved (`ci:approved` label) governance, notice, ledger, and Lean `--strict` gate.
  - `.github/workflows/ci-antt.yml`: maintainer-approved (`ci:approved` label / `workflow_dispatch`) Linux AnTT CI pinned to Python 3.13 + `antt/rust-toolchain.toml`, running `FMT_CHECK=1 ./devloop.sh --landing` (upgrading to `--kernel` + cold `antt check --no-cache lib` + fresh-cache `antt-core --kernel both --show std.Nat.add_comm` when kernel, `antt-core` closure, or library paths change).
  - `.github/workflows/sync-upstream.yml`: lightweight scheduled/manual fast-forward mirror of `upstream-main` with idempotent PR creation, deduplicated drift/conflict issues, and zero automatic CI triggering.
  - `.github/PULL_REQUEST_TEMPLATE.md`, `.github/ISSUE_TEMPLATE/{bug-report,upstream-redirect,open-question-rfc}.yml`, and `.github/FUNDING.yml` (linking optional CI-compute sponsorship via GitHub Sponsors `@Tom-R-Main`).
- **OpenRattle Agent Skill (`.agents/skills/rattle/`):** Added `SKILL.md`, four references (`rattle-vs-rust.md`, `antt-vs-lean4.md`, `proof-workflow-and-tactics.md`, `trust-and-kernel-gates.md`), and executable hygiene/preflight gates (`scripts/rattle-gates.sh`, `scripts/check_rattle_hygiene.py`) grounded in upstream `skills/{rattle,antt}`, `$rust`, `mathwork`, and Lean 4.
- **Upstream PR/Issue Triage, Append-Only Ledger & History (`openrattle/{triage,ledger,history.md}`):** Audited all 11 open PRs and 29 open issues on `anthropics/rattle`, created a 4-wave cherry-pick queue and anti-spam contributor onboarding templates, and initialized `openrattle/ledger/results.jsonl` with local macOS AnTT probe results, static upstream audits, and Lean verification records.
- **10 Open Questions Research Roadmap & Zero-Dependency Lean 4 Scaffold (`openrattle/{research,lean}/`):** Added codebase-grounded RFCs `01-effects.md` through `10-toolchain-and-packages.md` plus `research/README.md`, and built `openrattle/lean/` on Lean `v4.35.0` (`OpenRattle/Statements/ContractModel.lean`, `OpenRattle/Sanity/ContractModel.lean`, `scripts/PrintAxioms.lean`).
- **Quickstart & Onboarding (`GETTING_STARTED.md`, `scripts/quickstart.sh`, `openrattle/examples/quickstart-antt/`):** Added a one-command local AnTT builder/checker script, a verified 19-declaration AnTT quickstart project demonstrating `abbrev`, `unfolding`, `omega`, `grind`, structural induction, record invariants, `dec_lt`, and cubical paths, and a four-path onboarding guide. Updated upstream PR triage with PR `#45` (Tier A LSP CR/CRLF fix).

### Changed

- **`README.md` (Apache 2.0 §4(b) modified upstream file):** Replaced Anthropic's unmaintained research-preview landing copy with OpenRattle's community fork overview, initial scope, 10 open-questions RFC index, verification trust ladder, CI cost-protection & GitHub Sponsors notes, and explicit non-affiliation and Apache 2.0 attribution notices.
- **Wave 1 Tier A upstream community fixes (Apache 2.0 §4(b) modified upstream files + attribution):**
  - `antt/crates/antt-lsp/src/position.rs`, `antt/crates/antt-lsp/src/tests.rs` (cherry-picked from `anthropics/rattle#45`, `@ilia-ershov`): handle CR and CRLF line breaks in LSP UTF-16 positions and ranges.
  - `.gitattributes` (cherry-picked from `anthropics/rattle#40`, `@404khai`, addresses upstream `#19`): pin `*.antt` and `antt-project.json` to LF on Windows `core.autocrlf=true` checkouts without altering binary fixtures.
  - `antt/crates/antt-cli/src/lib.rs`, `antt/crates/antt/tests/cli_flags.rs` (cherry-picked from `anthropics/rattle#41`, `@404khai`, addresses upstream `#20`, plus OpenRattle fix preserving exit `0` for repeated help flags such as `antt help help` and `antt --help -h`): exit `2` with a targeted error when `antt help <unknown>` names no command.
  - `rattle/logic/floats/antt-project.json` (cherry-picked from `anthropics/rattle#39`, `@404khai`, addresses upstream `#18`): add `"char"` and `"string"` to `native-extensions`, fixing 354 failing modules in `antt check .` (now 902/902 modules, 17,352 declarations admitted).
  - `antt/crates/antt-text/src/ide.rs`, `antt/crates/antt-text/src/tests.rs` (cherry-picked from `anthropics/rattle#25`, `@meiiie`): index core declaration sites alongside uses in `CoreAnalysis::names` to avoid linear scans on IDE lookups.
- **CI Hardening (Opus 5.5 review fixes):** Added `ubuntu-latest` disk cleanup, 16 GiB swap, `CARGO_INCREMENTAL=0`, `CARGO_BUILD_JOBS=2`, and `DEVLOOP_TEST_POOL=2` in `.github/workflows/ci-antt.yml`, and wired PR base SHA (`OPENRATTLE_LEDGER_BASE_REF`) into `scripts/check_openrattle.sh` / `.github/workflows/openrattle-gates.yml` so append-only ledger validation enforces history on PRs.
