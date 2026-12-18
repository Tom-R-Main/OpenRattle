# OpenRattle

> **Fork notice:** OpenRattle is an **independent, community-maintained Apache 2.0 fork** of Anthropic's [Rattle](https://github.com/anthropics/rattle) research preview (branched from `upstream-main` at `3237c1496`). It is **not** an official Anthropic release and is not endorsed by or affiliated with Anthropic PBC.
>
> **Security notice:** Like upstream Rattle, OpenRattle is **not security audited** and contains known holes documented in [`rattle/docs/THREAT_MODEL.md`](rattle/docs/THREAT_MODEL.md) and [`antt/docs/overview.md`](antt/docs/overview.md). Do not use it in production or to verify untrusted source code, build files, or shared caches.

---

## Why OpenRattle Exists

Anthropic released Rattle, AnTT, and `x86-model` under the Apache License 2.0 as an unmaintained research preview that does not accept external contributions. OpenRattle exists to give the systems-verification and formal-methods community a sustainable, high-rigor home to:

1. **Maintain and verify community fixes** (including carefully audited cherry-picks of valuable open PRs redirected from `anthropics/rattle` with full attribution).
2. **Improve host portability and ergonomics** without compromising the trusted computing base (TCB).
3. **Run transparent, reproducible verification gates** — including fresh-cache checks and Aeneas-verified slow-kernel (`antt-core`) rechecks on Linux.
4. **Coordinate structured research** on the 10 open questions listed in upstream [`README.md`](README.md#open-questions), pairing incremental engineering with small formal prototypes in Lean 4 and AnTT.

---

## Initial Scope

Upstream Rattle is a 13M+ LOC monorepo spanning a self-hosted verified compiler, a Cartesian cubical proof assistant (`antt/`), and an executable x86-64/Linux model (`x86-model/`). To keep human review and soundness audits sustainable, OpenRattle starts with a **tight, well-bounded initial scope**:

| Area | In Scope Now | Deferred Until RFC Approved |
|---|---|---|
| **`antt/` portability & ergonomics** | Non-Linux host builds (e.g., macOS Apple Silicon), Windows checkout/CRLF/symlink fixes, deterministic CLI/LSP ergonomics, build/test hygiene | Breaking changes to core type theory, unreviewed kernel rewrites, adding non-allowlisted Rust dependencies |
| **Community PR curation** | Auditing, reproducing, and cleanly cherry-picking minimal, high-value fixes from `anthropics/rattle` (`openrattle/triage/`) | Merging unverified PRs or PRs without fresh verification evidence |
| **CI, benchmarks & verification** | Automated `devloop.sh` gates, fresh-cache `antt check --no-cache`, slow-kernel `antt-core` rechecks, append-only ledger (`openrattle/ledger/`) | Sharing untrusted caches across jobs or lowering verification gates |
| **10 Open Questions research** | Codebase-grounded RFCs (`openrattle/research/`) and small Lean 4 / AnTT semantics prototypes (`openrattle/lean/`) | Large compiler-wide rewrites (e.g., new CPU/OS backends or effect systems) before specs & barrier checklists pass review |

---

## Repository Layout

OpenRattle keeps upstream trees intact and isolates fork infrastructure clearly:

| Path | Ownership & Purpose |
|---|---|
| `README.md` | **OpenRattle landing page** — derived from upstream `README.md` with an Apache 2.0 §4(b) modification header and `CHANGELOG.md` entry; links to Anthropic's original upstream README. |
| `LICENSE`, `NOTICE`, `AGENTS.md`, `CLAUDE.md` | **Upstream verbatim** — never overwritten; all upstream notices and licenses remain intact. |
| `rattle/`, `antt/`, `x86-model/`, `skills/` | **Upstream codebases** — any OpenRattle modification to a file here requires an Apache 2.0 §4(b) modification header and a `CHANGELOG.md` entry. |
| `OPENRATTLE.md`, `CONTRIBUTING.md`, `UPSTREAM_SYNC.md`, `CHANGELOG.md` | **OpenRattle governance** — fork identity, contributor rules, trust ladder, upstream sync policy, and modification log. |
| `scripts/` | **OpenRattle mechanical gates** — `check_openrattle.sh`, `check_notices.py`, `check_openrattle_ledger.py`. |
| `.github/` | **CI, upstream sync & templates** — `ci-antt.yml`, `openrattle-gates.yml`, `sync-upstream.yml`, PR/issue forms. |
| `openrattle/` | **OpenRattle workspace** — `triage/` (upstream PR/issue audits), `ledger/` (append-only verification results), `research/` (10 open-question RFCs), `lean/` (lightweight Lean 4 A/B verification scaffold). |
| `.agents/skills/rattle/` | **OpenRattle agent skill** — operational guide for Rattle, AnTT, and Lean 4 verification workflows. |

---

## Verification Discipline & Trust Ladder

Every claim, benchmark, PR audit, or theorem in OpenRattle states its exact **trust level** (from weakest to strongest):

| Level | Meaning |
|---|---|
| `unproved` | Built with `--unproved`, `proved = False`, `?` holes, static diff-only audits, or draft code. **Zero soundness guarantees.** |
| `local-check` | Executed local build, lint, unit test, Python self-test, `NAME.dev`, or bare `lake build` without axiom audit. **Not a proof verdict.** |
| `fast-kernel` | Checked by AnTT's main kernel (`kernels/judge`) via `antt check` or `bazel build` (may reuse warm cache). |
| `fresh-cache-fast` | Checked from scratch via `antt check --no-cache` or into a fresh empty `ANTT_CACHE_DIR` with no `--interfaces` or `--recheck-links`. |
| `verified-kernel-aeneas` | Rechecked on Linux from a fresh cache directory by `antt-core` using the Aeneas-verified slow kernel (`kernels/proved`, `--kernel proved` or `--kernel both`) with `--show NAME` and audited axiom/extension lists. Note: per `antt/docs/core-checker.md`, this is a second check rather than a fully independent checker, and the Lean proof of `kernels/proved`'s rules is unpublished (`antt/README.md` fn 5). |
| `lean-checked` | Machine-checked by the Lean 4 kernel (`lake build`) with `#print axioms` audited to standard axioms only (`propext`, `Classical.choice`, `Quot.sound`). Applies strictly to Lean 4 artifacts (`openrattle/lean/`, `x86-model/`), **not** to Rattle `.rt` binaries. |

> **CI Cost Protection & Sponsorship:** OpenRattle is community-run without dedicated CI funding. GitHub Actions is configured with `approval_policy = all_external_contributors` at the repository level, and PR workflows (`.github/workflows/ci-antt.yml` and `.github/workflows/openrattle-gates.yml`) **never run automatically on PR open or push** — they run only after maintainer `@Tom-R-Main` explicitly applies the `ci:approved` label (or triggers `workflow_dispatch`). Everything remains free under Apache 2.0; optional sponsorships via [GitHub Sponsors (`@Tom-R-Main`)](https://github.com/sponsors/Tom-R-Main) are earmarked 100% for CI compute, infrastructure, and tooling to scale automated testing for community PRs.

> **Note on `.agents/skills/rattle/`:** Global symlinks pointing directly into a working tree switch when branches change; copy `.agents/skills/rattle/` to `~/.agents/skills/rattle` if you want branch-pinned stability. Note also that upstream ships its own `skills/rattle/` directory, which OpenRattle keeps untouched.

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for the zero escape-hatch policy, build-driver rules (`antt/devloop.sh`), and Apache 2.0 compliance requirements.

---

## Key Documents

- [`CONTRIBUTING.md`](CONTRIBUTING.md) — How to contribute, driver-first build gates, trust levels, and attribution rules.
- [`UPSTREAM_SYNC.md`](UPSTREAM_SYNC.md) — Branch model (`upstream-main` vs `main`) and automated sync workflow.
- [`CHANGELOG.md`](CHANGELOG.md) — Dated record of OpenRattle changes relative to `upstream-main`.
- [`rattle/docs/THREAT_MODEL.md`](rattle/docs/THREAT_MODEL.md) — Upstream threat model, TCB, and known holes.
- [`antt/docs/core-checker.md`](antt/docs/core-checker.md) & [`antt/docs/kernel/proved.md`](antt/docs/kernel/proved.md) — `antt-core` and the Aeneas-verified slow kernel.
- [`NOTICE`](NOTICE) & [`LICENSE`](LICENSE) — Upstream copyright, Apache 2.0 license, and third-party attribution index.
