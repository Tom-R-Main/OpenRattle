# OpenRattle Verification Ledger

`results.jsonl` holds one JSON object per line and is strictly **append-only** (modeled on `mathwork/ledger/`). Never delete, rewrite, or silently upgrade existing rows; when a claim is re-checked at a higher trust level or on a newer commit, append a new row referencing the updated command and outcome.

---

## Trust Ladder

Every ledger row declares its exact trust level from OpenRattle's six-level lattice:

```
unproved < local-check < fast-kernel < fresh-cache-fast < verified-kernel-aeneas < lean-checked
```

| Trust Level | Meaning |
| --- | --- |
| `unproved` | Unverified proposal, static `gh` diff/source inspection without running a compiler/test/checker, external claim, or unrun check (e.g., an audited upstream PR or benchmark not yet locally executed). |
| `local-check` | Executed local compiler/test/tool check (`cargo check`, `NAME.dev`, formatting/lint/hygiene scan, Python tool self-test, or bare `lake build` without axiom audit) — proves syntax/type/structural facts only, **not** kernel soundness or proof verdicts. |
| `fast-kernel` | Checked by AnTT's fast kernel (`antt check`, possibly with warm cache) or `bazel build`. |
| `fresh-cache-fast` | Checked by AnTT's fast kernel from scratch (`antt check --no-cache` or into a fresh empty `ANTT_CACHE_DIR` with no `--interfaces` or `--recheck-links`). |
| `verified-kernel-aeneas` | Core terms populated into a fresh empty `ANTT_CACHE_DIR` via `antt check` (without `--no-cache` or `--interfaces`) and rechecked on Linux by `antt-core --kernel proved\|both --show NAME "$FRESH"` with explicit `--allow-native-ext` / `--allow-axioms` flags. Note: second check, not fully independent (`antt/docs/core-checker.md`), and the Lean proof of `kernels/proved` is unpublished (`antt/README.md` fn 5). |
| `lean-checked` | Machine-checked in Lean 4 (`lake build`) with zero `sorry`/`admit`/`native_decide`/`bv_decide`/`unsafe` and `#print axioms` audited in `openrattle/lean/scripts/PrintAxioms.lean` (standard axioms only). Applies strictly to Lean 4 artifacts (`openrattle/lean/`, `x86-model/`), **not** to Rattle `.rt` binaries. |

---

## Row Schema

Every line in `results.jsonl` is a UTF-8 JSON object containing these required provenance fields:

| Field | Type | Meaning |
| --- | --- | --- |
| `id` | `string` (12 hex chars) | Unique identifier: first 12 hex digits of `SHA-256(f"{category}|{subject}|{recorded_at}|{command}")`. |
| `category` | `string` | Check domain, e.g. `toolchain-probe`, `tools-selftest`, `upstream-pr-audit`, `upstream-issue-audit`, `kernel-recheck`, `lean-model`. |
| `subject` | `string` | Target component, PR, issue, or theorem (e.g. `antt:macos-aarch64-cargo-check`, `anthropics/rattle#41`). |
| `claim` | `string` or `object` | Exact falsifiable statement being checked. |
| `outcome` | `string` | Honest observed result (`pass`, `partial`, `fail`, `verified-in-source`, `deferred`, `routed-rfc`, `rejected`). |
| `trust` | `string` | One of the six trust levels above. |
| `method` | `string` | Plain-English description of how the outcome was reached. |
| `command` | `string` | Exact reproducible command(s) executed (never fabricated). |
| `recorded_at` | `string` | ISO-8601 UTC timestamp (`YYYY-MM-DDTHH:MM:SSZ`). |
| `notes` | `string` | Caveats, failure diagnostics, scope boundaries, or follow-up requirements. |

Optional metadata fields (when applicable): `exit_code` (`int`), `seconds` (`number`), `host` (`string`), `toolchain` (`string`), `upstream_commit` (`string`), `certificate` (`{path, sha256}`), `artifacts` (`[{path, sha256}]`), `theorem` (`string`, checked against `openrattle/lean/scripts/PrintAxioms.lean` for `lean-checked` rows).

---

## Validation

Run OpenRattle's ledger validator from the repository root:

```sh
python3 scripts/check_openrattle_ledger.py --require
```

Every row's JSON syntax, required fields, unique `id`, valid `trust` level, ISO-8601 `recorded_at`, referenced artifact SHA-256 digests, and `lean-checked` axiom-audit coverage are mechanically checked.
