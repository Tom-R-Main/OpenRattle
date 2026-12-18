## Summary

<!-- Describe what this PR changes, why it is needed, and which files or TCB boundaries it touches. -->

- Related issue / RFC: #
- Upstream `anthropics/rattle` PR or issue (if porting / cherry-picking): <!-- URL or N/A -->

## Scope & TCB Impact

- [ ] `antt/` (elaborator, CLI, portability, docs, or tools)
- [ ] `antt/` trusted core (`kernels/`, `antt-core`, `antt-terms`, `antt-elab`, `antt-appendvec`, `antt-bytes`, `antt-text`, `antt-native`)
- [ ] `rattle/` or `x86-model/`
- [ ] `openrattle/` (`triage/`, `ledger/`, `research/`, `lean/`), `scripts/`, `.github/`, or governance docs

## Trust Level Achieved

Select the highest trust level actually executed and verified for this change (see `CONTRIBUTING.md`):

- [ ] `unproved` (draft / docs-only / static diff audit / unverified build)
- [ ] `local-check` (executed local build/lint/unit/tool checks, `NAME.dev`, or bare `lake build` without axiom audit)
- [ ] `fast-kernel` (`antt check` via `kernels/judge` or `bazel build`, warm cache)
- [ ] `fresh-cache-fast` (`antt check --no-cache` or brand-new `ANTT_CACHE_DIR`, no `--interfaces`)
- [ ] `verified-kernel-aeneas` (Linux `antt-core --kernel proved|both --show ...` over fresh cache populated without `--no-cache`)
- [ ] `lean-checked` (`lake build` + `#print axioms` restricted to standard axioms only — Lean 4 artifacts only)

## Verification Evidence

List exact commands run, host OS/architecture, and exit status:

```sh
# Example:
# ./scripts/check_openrattle.sh
# (cd antt && FMT_CHECK=1 ./devloop.sh --landing)
```

## Compliance & Hygiene Checklist

- [ ] `./scripts/check_openrattle.sh` passes locally.
- [ ] No upstream `LICENSE`, `NOTICE`, sub-project `NOTICE`/`NOTICE.md`, or `third_party/` license files were modified or deleted.
- [ ] Every file modified relative to `upstream-main` carries an Apache 2.0 §4(b) notice (e.g., `Modified by OpenRattle contributors (see CHANGELOG.md)`) and is noted in `CHANGELOG.md`.
- [ ] Any cherry-picked or adapted upstream work includes accurate `Co-authored-by:` attribution and links the upstream PR/issue.
- [ ] Zero forbidden proof escape hatches introduced (`sorry`, `admit`, `native_decide`, `bv_decide`, `unsafe`, `maxHeartbeats 0`, `proved = False`, `--allow-holes`, unapproved `axiom`, or silent contract weakening such as `Some LIMIT`).
- [ ] If touching `antt/`: ran `FMT_CHECK=1 ./devloop.sh --landing` (or `--kernel` plus fresh-cache `antt check --no-cache` and Linux `antt-core` recheck when kernel/proof-checking paths changed).
- [ ] If recording a benchmark, probe, or PR audit: appended a row to `openrattle/ledger/results.jsonl` without editing prior rows.
