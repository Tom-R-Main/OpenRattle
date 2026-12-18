# Upstream Sync Policy

OpenRattle tracks Anthropic's [Rattle](https://github.com/anthropics/rattle) repository cleanly while preserving every OpenRattle patch, governance file, and Apache 2.0 attribution.

---

## Branch Topology

| Branch | Role | Push Policy |
|---|---|---|
| `upstream-main` | Exact mirror of `https://github.com/anthropics/rattle.git` `main` | **Fast-forward only.** Never receives OpenRattle commits; never force-pushed. |
| `main` | OpenRattle default branch (`upstream-main` + OpenRattle governance, cherry-picks, and patches) | **Protected, never force-pushed.** All changes land via reviewed PRs passing CI gates. |
| `sync/upstream-<sha>` | Automated or manual branch merging new `upstream-main` commits into `main` | Opened as a PR into `main`; deleted after merge. |

---

## Automated Sync (`.github/workflows/sync-upstream.yml`)

A scheduled GitHub Actions workflow runs daily (and on manual `workflow_dispatch`):

1. Fetches `https://github.com/anthropics/rattle.git` `main` (read-only).
2. Verifies `upstream-main` can be **strictly fast-forwarded** (`git merge-base --is-ancestor`).
   - If upstream ever rewrites history (non-fast-forward), the workflow stops without touching `upstream-main` or `main` and opens a drift issue for manual maintainer inspection.
3. Fast-forwards `origin/upstream-main` to the new upstream commit.
4. If `upstream-main` is ahead of `main`, attempts a clean `git merge --no-ff` onto a branch `sync/upstream-<short-sha>` off `main`:
   - **Clean merge:** Pushes `sync/upstream-<short-sha>` (idempotently skipping if a sync PR for that SHA is already open) and opens a PR into `main` summarizing the upstream commits. Because OpenRattle enforces maintainer-approved CI for cost protection, CI does **not** start automatically on the sync PR — `@Tom-R-Main` inspects the diff and applies the `ci:approved` label (or triggers `workflow_dispatch`) to run `openrattle-gates.yml` and `ci-antt.yml`.
   - **Merge conflict:** Aborts the merge without altering `main`, opens or comments on a single deduplicated tracking issue listing the conflicting paths, and exits non-zero so a maintainer is alerted to resolve conflicts manually.

> **Repository settings note:** Enable *"Allow GitHub Actions to create and approve pull requests"* under Settings → Actions → General so `sync-upstream.yml` can open PRs with `github.token`. If Anthropic ever adds or edits files under `.github/workflows/` upstream, pushing `upstream-main` with default `github.token` will be rejected by GitHub; configure an optional `OPENRATTLE_SYNC_TOKEN` secret (with `workflows` write permission) or run the manual local sync below.

---

## Local Setup & Manual Sync

Configure your local checkout so you can never accidentally push to Anthropic's repository:

```bash
git remote add upstream https://github.com/anthropics/rattle.git
git remote set-url --push upstream no_push
git fetch upstream
```

To sync manually when new commits arrive upstream:

```bash
# 1. Fast-forward upstream-main
git fetch upstream main
git checkout upstream-main
git merge --ff-only upstream/main

# 2. Create a sync branch off OpenRattle main
SHORT_SHA="$(git rev-parse --short upstream-main)"
git checkout -b "sync/upstream-${SHORT_SHA}" main
git merge --no-ff upstream-main -m "chore(sync): merge upstream-main (${SHORT_SHA})"

# 3. Resolve any conflicts (preserve Apache 2.0 §4(b) modification headers on modified files!)
#    Then run OpenRattle gates:
./scripts/check_openrattle.sh

# 4. If antt/ changed, run AnTT's devloop gate on Linux:
#    (cd antt && FMT_CHECK=1 ./devloop.sh --landing)
#    (add --kernel + fresh-cache antt-core if kernels/ or proof checking changed)
```

---

## Minimizing Merge Friction

To keep syncing effortless across a 13M+ LOC monorepo:

1. **Prefer additive files** inside `openrattle/`, `scripts/`, `.github/`, and `.agents/skills/rattle/` over editing upstream files.
2. **Never edit upstream `LICENSE`, `NOTICE`, `AGENTS.md`, or `CLAUDE.md`** (root `README.md` is the one intentional OpenRattle landing-page override, carrying an Apache 2.0 §4(b) notice; keep upstream sub-project READMEs untouched unless an RFC approves it).
3. **Keep upstream file patches surgical** — one bug or portability fix per commit, with the required Apache 2.0 §4(b) modification header and a `CHANGELOG.md` note.
4. **Drop superseded cherry-picks cleanly:** If upstream later merges a fix that OpenRattle already cherry-picked, reconcile during the sync PR and record the upstream commit in `CHANGELOG.md`.
