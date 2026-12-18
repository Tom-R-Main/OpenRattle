# Contributor Onboarding & Upstream Redirect Templates

> **Strict Anti-Spam & Good-Citizen Policy**
>
> **NEVER** post unsolicited promotional comments, fork links, or mass replies on `anthropics/rattle` pull requests or issues. Anthropic explicitly marked `anthropics/rattle` as an unmaintained research preview not accepting contributions; flooding upstream threads is disrespectful to Anthropic's maintainers and violates community norms.
>
> Use these templates **only** in appropriate, opt-in contexts:
> 1. Inside OpenRattle's own Issues, Pull Requests, and Discussions.
> 2. When a contributor explicitly asks in a community forum (e.g., Reddit, HN, Zulip, Discord, personal blog/social thread) whether anyone is maintaining a community fork or testing upstream patches.
> 3. When welcoming an upstream PR/issue author who reaches out to OpenRattle or opens a PR here.

---

## Template 1: Welcoming an Upstream PR Author to OpenRattle (Opt-In / Direct Contact or OpenRattle Discussion)

```markdown
Hi @<handle> — thank you for your patch `<PR title>` (originally proposed as `anthropics/rattle#<N>`).

We are maintaining **OpenRattle**, an independent Apache-2.0 community fork of Anthropic's Rattle/AnTT research preview (not affiliated with or endorsed by Anthropic). Because upstream is an unmaintained research preview not accepting contributions, we are triaging and verifying community fixes with full provenance and attribution.

We audited your diff against base commit `3237c1496b` and queued it in our cherry-pick tracker (`openrattle/triage/cherry-pick-queue.md`, Tier <A/B/C>).

If you'd like to land it here directly — or prefer that maintainers cherry-pick it with your `Co-authored-by: <Name> <<email>>` trailer intact — either works great!

For reference, our merge gates for this area are:
- <Exact verification command, e.g., `FMT_CHECK=1 ./devloop.sh --landing antt-cli`>
- Clean Apache 2.0 Section 4(b) modification notices on touched upstream files
- Results logged in `openrattle/ledger/results.jsonl`

No pressure at all — just wanted to make sure your work gets properly tested and credited.
```

---

## Template 2: Answering "Is Anyone Maintaining This?" in Community Forums

*(Appropriate when someone asks externally — e.g., a question like `anthropics/rattle#33` — in a public discussion venue, NOT by spamming upstream issues.)*

```markdown
Anthropic released `anthropics/rattle` as an unmaintained Apache-2.0 research preview, so upstream PRs and issues aren't being merged there.

A community effort, **OpenRattle**, is an independent Apache-2.0 fork focused on:
1. Keeping a clean, fast-forwarded `upstream-main` baseline with full Apache 2.0 `LICENSE`/`NOTICE` preservation.
2. Reviewing, verifying, and landing small, high-leverage portability and correctness fixes (starting with `antt/` CLI/IDE/macOS/Windows fixes and reproducible benchmarks).
3. Structuring community research around Rattle's 10 open questions (contract legibility, effects, resource bounds, multi-target verification, toolchain/packaging, etc.) with transparent trust levels (`local-check` through fresh-cache `antt-core` slow-kernel rechecks and Lean 4 companion models).

OpenRattle is completely independent and not an official Anthropic release. If you want to test a fix or collaborate on one of the open questions, contributions and issue reports are welcome in the OpenRattle repository (`CONTRIBUTING.md` and `OPENRATTLE.md` explain the scope and verification gates).
```

---

## Template 3: Onboarding Reply on an Incoming OpenRattle PR Ported From Upstream

```markdown
Thanks for bringing this fix to OpenRattle, @<handle>!

Quick checklist as we review:
- **Upstream provenance:** Linked to `anthropics/rattle#<N>` (commit `<sha>`) and preserving `Co-authored-by:` attribution.
- **Apache 2.0 compliance:** `scripts/check_notices.py` confirms all upstream `LICENSE`/`NOTICE` files are untouched and modified upstream files carry the Section 4(b) modification header.
- **Trust boundary & gate:**
  - [ ] Standard gate (`FMT_CHECK=1 ./devloop.sh --landing` / Bazel target)
  - [ ] Kernel/elaborator gate (`--kernel` + cold `antt check --no-cache lib` + fresh-cache `FRESH=$(mktemp -d) && ANTT_CACHE_DIR="$FRESH" antt check lib && antt-core --kernel both --show std.Nat.add_comm "$FRESH"`) *(required only if touching `antt/kernels/`, `antt-core`, `antt-terms`, `antt-elab`, `antt-meter`, `antt-ide`, `antt/lib/`, or Rattle proof files)*
- **Ledger entry:** Once CI or a maintainer completes verification, we will append the verified run record to `openrattle/ledger/results.jsonl`.

We'll review the diff shortly!
```

---

## Template 4: Routing a Large Architectural PR (Tier C, e.g., New Target / Backend) to an OpenRattle RFC

```markdown
Hi @<handle> — thank you for the huge amount of engineering and proof work in `<PR title>` (e.g., `anthropics/rattle#<N>`).

Because this change spans <M> files and introduces new machine/ABI semantics and proofs, we've routed it to our **Tier C / Research RFC track** under **Open Question #<K>** (`openrattle/research/<NN>-<slug>.md`) rather than a quick cherry-pick.

To review and land this safely without regressing the x86-64 Linux baseline or bloating our upstream-sync diff, we'd love to break the review into verifiable stages:
1. **Upstream-diff separation:** Keep upstream `README.md` / `rattle/README.md` untouched (documenting the new target under `openrattle/` or an isolated target README).
2. **TCB & assumption audit:** List every assumption added to the trusted base (loader, ABI, syscalls, linker, unverified frontends) explicitly alongside `rattle/docs/THREAT_MODEL.md`.
3. **Second-kernel slow recheck:** Populate a brand-new empty `ANTT_CACHE_DIR` with `antt check` (without `--no-cache` or `--interfaces`) and recheck every new/modified `.antt` theorem with `antt-core --kernel both` (Aeneas-verified slow kernel, Linux), recording the exact commands and outcomes in `openrattle/ledger/results.jsonl`.
4. **Linux baseline check:** Confirm existing x86-64 Linux bootstrap proofs remain green.

Let us know if you'd like to collaborate on the RFC thread or split the target-parameterization groundwork into a standalone first PR!
```
