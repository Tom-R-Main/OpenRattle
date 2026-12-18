#!/usr/bin/env python3
"""Validate OpenRattle's append-only verification ledger (`openrattle/ledger/results.jsonl`).

Checks performed when the ledger is present:
1. Every non-empty line is valid UTF-8 JSON representing an object.
2. Required provenance fields exist: id, category, subject, claim, outcome,
   trust, method, command, recorded_at, notes.
3. Row `id` values are unique 12-char lowercase hex strings.
4. `trust` belongs to OpenRattle's six-level trust lattice:
   unproved < local-check < fast-kernel < fresh-cache-fast < verified-kernel-aeneas < lean-checked.
5. `recorded_at` uses ISO-8601 date/timestamp formatting (YYYY-MM-DD...).
6. True append-only check against git history: if the base git ref (`HEAD` by default,
   or `--base-ref`) already tracks `results.jsonl`, every historical line must appear
   verbatim as the exact prefix of the current ledger.
7. Any referenced local `certificate` or `artifacts` entry with a `sha256` field
   exists on disk and matches its recorded digest.
8. Any `lean-checked` row naming a `theorem` appears in `openrattle/lean/scripts/PrintAxioms.lean`
   when that audit file is present.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

TRUST_LEVELS: tuple[str, ...] = (
    "unproved",
    "local-check",
    "fast-kernel",
    "fresh-cache-fast",
    "verified-kernel-aeneas",
    "lean-checked",
)
TRUST_SET: frozenset[str] = frozenset(TRUST_LEVELS)

REQUIRED_FIELDS: tuple[str, ...] = (
    "id",
    "category",
    "subject",
    "claim",
    "outcome",
    "trust",
    "method",
    "command",
    "recorded_at",
    "notes",
)

ID_HEX_RE = re.compile(r"^[0-9a-f]{12}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})?)?$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_lean_audited_theorems(axioms_file: Path) -> set[str]:
    if not axioms_file.is_file():
        return set()
    theorems: set[str] = set()
    for line in axioms_file.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*#print\s+axioms\s+([A-Za-z0-9_.']+)", line)
        if m:
            theorems.add(m.group(1))
    return theorems


def check_append_only_against_git(
    repo_root: Path,
    ledger_path: Path,
    base_ref: str,
    current_lines: list[str],
    errors: list[str],
) -> bool:
    """Verify every prior line in `<base_ref>:<ledger_rel>` is preserved verbatim as a prefix."""
    try:
        rel = ledger_path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return False

    res = subprocess.run(
        ["git", "show", f"{base_ref}:{rel}"],
        cwd=repo_root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if res.returncode != 0:
        return False

    prev_lines = [l for l in res.stdout.decode("utf-8", errors="replace").splitlines() if l.strip()]
    cur_nonempty = [l for l in current_lines if l.strip()]
    if len(cur_nonempty) < len(prev_lines):
        errors.append(
            f"append-only violation vs {base_ref}: ledger shrank from {len(prev_lines)} rows to {len(cur_nonempty)}"
        )
        return True
    for idx, prev in enumerate(prev_lines):
        if cur_nonempty[idx] != prev:
            errors.append(
                f"append-only violation vs {base_ref} at row {idx + 1}: historical ledger row was modified or reordered"
            )
            break
    return True


def verify_artifact_entry(repo_root: Path, row_ref: str, entry: object, errors: list[str]) -> None:
    if not isinstance(entry, dict):
        errors.append(f"{row_ref}: artifact/certificate entry must be a JSON object")
        return
    path_val = entry.get("path")
    sha_val = entry.get("sha256")
    if path_val is None and sha_val is None:
        return
    if not isinstance(path_val, str) or not path_val.strip():
        errors.append(f"{row_ref}: artifact/certificate entry missing non-empty string 'path'")
        return
    target = (repo_root / path_val).resolve()
    try:
        target.relative_to(repo_root.resolve())
    except ValueError:
        errors.append(f"{row_ref}: artifact path escapes repository root: {path_val}")
        return
    if not target.is_file():
        errors.append(f"{row_ref}: referenced artifact not found: {path_val}")
        return
    if sha_val is not None:
        if not isinstance(sha_val, str) or not SHA256_RE.match(sha_val):
            errors.append(f"{row_ref}: invalid sha256 digest for {path_val}: {sha_val!r}")
            return
        actual = sha256_file(target)
        if actual != sha_val:
            errors.append(
                f"{row_ref}: sha256 mismatch for {path_val} (expected {sha_val[:12]}, got {actual[:12]})"
            )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ledger",
        default="openrattle/ledger/results.jsonl",
        help="Path to results.jsonl relative to repository root (or absolute)",
    )
    parser.add_argument(
        "--lean-axioms",
        default="openrattle/lean/scripts/PrintAxioms.lean",
        help="Path to Lean axiom audit file",
    )
    parser.add_argument(
        "--base-ref",
        default="HEAD",
        help="Git ref for append-only prefix check (default: HEAD)",
    )
    parser.add_argument(
        "--require",
        action="store_true",
        help="Fail if the ledger file does not exist (default: skip gracefully)",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON summary to stdout")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    ledger_path = Path(args.ledger)
    if not ledger_path.is_absolute():
        ledger_path = repo_root / ledger_path
    axioms_path = Path(args.lean_axioms)
    if not axioms_path.is_absolute():
        axioms_path = repo_root / axioms_path

    if not ledger_path.exists():
        msg = f"ledger file not present yet: {ledger_path.relative_to(repo_root) if ledger_path.is_relative_to(repo_root) else ledger_path}"
        if args.require:
            if args.json:
                print(json.dumps({"ok": False, "rows": 0, "errors": [msg]}, indent=2))
            else:
                print(f"check_openrattle_ledger: FAIL: {msg}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps({"ok": True, "skipped": True, "rows": 0, "note": msg}, indent=2))
        else:
            print(f"check_openrattle_ledger: SKIP ({msg})")
        return 0

    audited_theorems = load_lean_audited_theorems(axioms_path)
    seen_ids: set[str] = set()
    trust_counts: dict[str, int] = {lvl: 0 for lvl in TRUST_LEVELS}
    errors: list[str] = []
    rows = 0

    raw_lines = ledger_path.read_text(encoding="utf-8").splitlines()
    append_only_checked = check_append_only_against_git(
        repo_root, ledger_path, args.base_ref, raw_lines, errors
    )

    for lineno, raw_line in enumerate(raw_lines, start=1):
        line = raw_line.strip()
        if not line:
            continue
        rows += 1
        row_ref = f"line {lineno}"
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"{row_ref}: invalid JSON ({exc})")
            continue
        if not isinstance(obj, dict):
            errors.append(f"{row_ref}: row must be a JSON object")
            continue

        row_id = obj.get("id")
        if isinstance(row_id, str) and ID_HEX_RE.match(row_id):
            row_ref = f"line {lineno} (id={row_id})"
            if row_id in seen_ids:
                errors.append(f"{row_ref}: duplicate id")
            seen_ids.add(row_id)
        else:
            errors.append(f"{row_ref}: 'id' must be a 12-char lowercase hex string, got {row_id!r}")

        for field in REQUIRED_FIELDS:
            if field not in obj:
                errors.append(f"{row_ref}: missing required field '{field}'")
                continue
            val = obj[field]
            if field == "claim":
                if isinstance(val, str):
                    if not val.strip():
                        errors.append(f"{row_ref}: field 'claim' must be non-empty")
                elif isinstance(val, dict):
                    if not val:
                        errors.append(f"{row_ref}: object field 'claim' must be non-empty")
                else:
                    errors.append(f"{row_ref}: field 'claim' must be a string or object")
            elif field == "notes":
                if not isinstance(val, str):
                    errors.append(f"{row_ref}: field 'notes' must be a string")
            else:
                if not isinstance(val, str) or not val.strip():
                    errors.append(f"{row_ref}: field '{field}' must be a non-empty string")

        trust = obj.get("trust")
        if isinstance(trust, str):
            if trust not in TRUST_SET:
                errors.append(
                    f"{row_ref}: invalid trust level {trust!r} "
                    f"(allowed: {', '.join(TRUST_LEVELS)})"
                )
            else:
                trust_counts[trust] += 1

        recorded_at = obj.get("recorded_at")
        if isinstance(recorded_at, str) and not ISO_DATE_RE.match(recorded_at):
            errors.append(
                f"{row_ref}: 'recorded_at' must be ISO-8601 (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ), got {recorded_at!r}"
            )

        if "certificate" in obj and obj["certificate"] is not None:
            verify_artifact_entry(repo_root, row_ref, obj["certificate"], errors)
        if "artifacts" in obj and obj["artifacts"] is not None:
            if not isinstance(obj["artifacts"], list):
                errors.append(f"{row_ref}: 'artifacts' must be a list")
            else:
                for item in obj["artifacts"]:
                    verify_artifact_entry(repo_root, row_ref, item, errors)

        if trust == "lean-checked" and "theorem" in obj and obj["theorem"] is not None:
            thm = obj["theorem"]
            if not isinstance(thm, str) or not thm.strip():
                errors.append(f"{row_ref}: 'theorem' must be a non-empty string")
            elif axioms_path.is_file() and thm not in audited_theorems:
                errors.append(
                    f"{row_ref}: lean-checked theorem {thm!r} is not audited in {axioms_path.relative_to(repo_root)}"
                )

    result = {
        "ok": len(errors) == 0,
        "skipped": False,
        "rows": rows,
        "append_only_git_checked": append_only_checked,
        "trust_counts": {k: v for k, v in trust_counts.items() if v > 0},
        "errors": errors,
    }

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        summary_trust = ", ".join(f"{k}={v}" for k, v in result["trust_counts"].items()) or "none"
        ao_tag = f"git({args.base_ref})" if append_only_checked else "untracked"
        print(
            f"check_openrattle_ledger: rows={rows} append_only={ao_tag} "
            f"trust=({summary_trust}) errors={len(errors)}"
        )
        for e in errors:
            print(f"  FAIL: {e}", file=sys.stderr)

    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
