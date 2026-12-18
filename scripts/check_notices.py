#!/usr/bin/env python3
"""Verify Apache 2.0 license/notice preservation and Section 4(b) modification headers.

Checks performed against `base = git merge-base HEAD <upstream-ref>` (so advancing
`upstream-main` never creates false positives on `main` or PRs prior to a sync merge):
1. All required core upstream LICENSE/NOTICE files exist on disk and match `base`
   byte-for-byte.
2. Every upstream license/notice/copying file anywhere in the upstream tree — and every
   license/notice/copyright/authors/patents/readme file under ANY `third_party` path
   component — matches `base` verbatim (regular files and symlinks via git blob SHA-1).
3. Diffing `base` with `--name-status --no-renames` catches modifications, renames, and
   deletions:
   - Any modified (`M`) upstream text file carries a prominent Apache 2.0 Section 4(b)
     modification notice within its first 40 lines.
   - Any modified upstream file in a non-comment/binary/symlink format (`.json`, `.lock`,
     binaries, symlinks) — and any deleted (`D`) upstream file — must be explicitly
     documented by path in `CHANGELOG.md`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REQUIRED_NOTICE_FILES: tuple[str, ...] = (
    "LICENSE",
    "NOTICE",
    "rattle/LICENSE",
    "rattle/NOTICE",
    "rattle/bootstrap/LICENSE-LIBUNWIND",
    "rattle/bootstrap/LICENSE-MUSL",
    "rattle/bootstrap/notices.md",
    "rattle/compiler/backend/codegen/optimizing/NOTICE",
    "antt/LICENSE",
    "antt/NOTICE.md",
    "antt/mathlib/LICENSE",
    "antt/mathlib/NOTICE.md",
    "x86-model/x86/NOTICE",
    "x86-model/x86-user/NOTICE",
    "x86-model/x86-run/NOTICE",
)

# Anywhere in the upstream tree, files with these names are protected verbatim.
GLOBAL_LICENSE_NAME_RE = re.compile(
    r"^(LICENSE|LICENCE|NOTICE|COPYING|UNLICENSE|PATENTS|notices\.md)(\..*|[-_].*)?$",
    re.IGNORECASE,
)

# Under any `third_party/` path component, also protect COPYRIGHT/AUTHORS/README files.
THIRD_PARTY_LICENSE_NAME_RE = re.compile(
    r"^(LICENSE|LICENCE|NOTICE|COPYRIGHT|COPYING|UNLICENSE|AUTHORS|PATENTS|README)(\..*|[-_].*)?$",
    re.IGNORECASE,
)

MODIFICATION_NOTICE_RE = re.compile(
    r"(modified\s+(by|for|in)\s+openrattle|openrattle\s+modifications?)",
    re.IGNORECASE,
)

NO_INLINE_HEADER_EXTS: frozenset[str] = frozenset(
    {
        ".json",
        ".lock",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".pdf",
        ".wasm",
        ".oantt",
        ".iantt",
        ".a",
        ".gz",
        ".xz",
        ".zst",
        ".zip",
        ".tar",
    }
)

UPSTREAM_REF_CANDIDATES: tuple[str, ...] = (
    "upstream-main",
    "refs/remotes/origin/upstream-main",
    "refs/remotes/upstream/main",
    "origin/upstream-main",
    "upstream/main",
)


def run_git(repo_root: Path, args: list[str], *, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", *args],
        cwd=repo_root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=check,
    )


def resolve_upstream_ref(repo_root: Path, requested: str | None) -> str | None:
    candidates = [requested] if requested else list(UPSTREAM_REF_CANDIDATES)
    for ref in candidates:
        if not ref:
            continue
        res = run_git(repo_root, ["rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], check=False)
        if res.returncode == 0:
            return ref
    return None


def resolve_merge_base(repo_root: Path, upstream_ref: str) -> str:
    res = run_git(repo_root, ["merge-base", "HEAD", upstream_ref], check=False)
    if res.returncode == 0:
        sha = res.stdout.decode("ascii").strip()
        if sha:
            return sha
    return upstream_ref


def git_blob_sha1(path: Path, is_symlink: bool) -> str:
    if is_symlink:
        data = os.readlink(path).encode("utf-8", errors="surrogateescape")
    else:
        data = path.read_bytes()
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def ls_tree_all(repo_root: Path, commit_ref: str) -> list[tuple[str, str, str]]:
    """Return all (mode, blob_sha, relpath) tuples in `commit_ref`."""
    res = run_git(repo_root, ["ls-tree", "-r", "-z", commit_ref])
    entries: list[tuple[str, str, str]] = []
    for raw in res.stdout.split(b"\0"):
        if not raw:
            continue
        meta, relpath_b = raw.split(b"\t", 1)
        mode, obj_type, sha = meta.decode("ascii").split(" ")
        if obj_type != "blob":
            continue
        entries.append((mode, sha, relpath_b.decode("utf-8", errors="surrogateescape")))
    return entries


def is_protected_notice_path(relpath: str) -> bool:
    if relpath in REQUIRED_NOTICE_FILES:
        return True
    p = Path(relpath)
    name = p.name
    if GLOBAL_LICENSE_NAME_RE.match(name):
        return True
    if "third_party" in p.parts[:-1] and THIRD_PARTY_LICENSE_NAME_RE.match(name):
        return True
    return False


def check_verbatim_against_base(
    repo_root: Path,
    base_label: str,
    relpath: str,
    expected_mode: str,
    expected_sha: str,
) -> str | None:
    full = repo_root / relpath
    is_symlink_expected = expected_mode == "120000"
    if is_symlink_expected:
        if not full.is_symlink():
            return f"{relpath}: expected symlink matching {base_label} ({expected_sha[:12]}), missing or not a symlink"
        actual_sha = git_blob_sha1(full, is_symlink=True)
    else:
        if not full.is_file() or full.is_symlink():
            return f"{relpath}: missing or replaced (must match {base_label} verbatim)"
        actual_sha = git_blob_sha1(full, is_symlink=False)
    if actual_sha != expected_sha:
        return (
            f"{relpath}: content differs from {base_label} "
            f"(expected {expected_sha[:12]}, got {actual_sha[:12]})"
        )
    return None


def is_binary_bytes(sample: bytes) -> bool:
    return b"\x00" in sample


def check_section_4b_header(
    repo_root: Path,
    relpath: str,
    changelog_text: str,
) -> tuple[str, str | None]:
    """Return (status, message) where status is 'ok' or 'fail'."""
    full = repo_root / relpath
    needs_changelog_only = False
    reason = ""

    if not full.exists() or full.is_symlink():
        needs_changelog_only = True
        reason = "symlink or non-regular file"
    elif full.suffix.lower() in NO_INLINE_HEADER_EXTS or full.name == "Cargo.lock":
        needs_changelog_only = True
        reason = "non-comment format"
    else:
        raw = full.read_bytes()
        if is_binary_bytes(raw[:4096]):
            needs_changelog_only = True
            reason = "binary file"
        else:
            text = raw.decode("utf-8", errors="replace")
            head = "\n".join(text.splitlines()[:40])
            if MODIFICATION_NOTICE_RE.search(head):
                return ("ok", None)
            return (
                "fail",
                f"{relpath}: modified relative to upstream without an Apache 2.0 §4(b) notice in the first 40 lines "
                "(add e.g. 'Modified by OpenRattle contributors (see CHANGELOG.md)')",
            )

    if needs_changelog_only:
        if relpath in changelog_text:
            return ("ok", None)
        return (
            "fail",
            f"{relpath}: modified upstream {reason} must be explicitly documented by path in CHANGELOG.md",
        )
    return ("ok", None)


def parse_name_status_z(stdout: bytes) -> list[tuple[str, str]]:
    """Parse `git diff --name-status --no-renames -z` into (status, path) pairs."""
    tokens = [t for t in stdout.split(b"\0") if t]
    pairs: list[tuple[str, str]] = []
    i = 0
    while i + 1 < len(tokens):
        status = tokens[i].decode("ascii", errors="replace")
        path = tokens[i + 1].decode("utf-8", errors="surrogateescape")
        pairs.append((status, path))
        i += 2
    return pairs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--upstream-ref",
        default=None,
        help="Git ref for upstream baseline (auto-detects upstream-main / upstream/main by default)",
    )
    parser.add_argument(
        "--allow-no-upstream",
        action="store_true",
        help="Warn instead of failing if no upstream baseline ref is present in this clone",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON summary to stdout")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    errors: list[str] = []
    warnings: list[str] = []

    changelog_path = repo_root / "CHANGELOG.md"
    changelog_text = changelog_path.read_text(encoding="utf-8", errors="replace") if changelog_path.is_file() else ""

    # 1. Basic on-disk presence check for core required license/notice files.
    for relpath in REQUIRED_NOTICE_FILES:
        full = repo_root / relpath
        if not full.is_file() or full.stat().st_size == 0:
            errors.append(f"{relpath}: required upstream notice/license file is missing or empty")

    upstream_ref = resolve_upstream_ref(repo_root, args.upstream_ref)
    merge_base: str | None = None
    checked_required = len(REQUIRED_NOTICE_FILES)
    checked_protected_total = 0
    third_party_dirs_seen: set[str] = set()
    modified_upstream_files: list[str] = []
    deleted_upstream_files: list[str] = []

    if upstream_ref is None:
        msg = (
            "No upstream baseline ref found (tried: "
            + ", ".join(UPSTREAM_REF_CANDIDATES)
            + "). Fetch upstream-main to verify verbatim notices and Apache 2.0 §4(b) headers."
        )
        if args.allow_no_upstream:
            warnings.append(msg)
        else:
            errors.append(msg)
    else:
        merge_base = resolve_merge_base(repo_root, upstream_ref)
        base_label = f"{upstream_ref} (merge-base {merge_base[:9]})"

        # 2. Build the complete protected license/notice set dynamically from the upstream merge-base tree.
        all_entries = ls_tree_all(repo_root, merge_base)
        entry_map: dict[str, tuple[str, str]] = {}
        protected_set: set[str] = set()

        for mode, sha, relpath in all_entries:
            parts = Path(relpath).parts
            for idx, part in enumerate(parts[:-1]):
                if part == "third_party":
                    third_party_dirs_seen.add("/".join(parts[: idx + 1]))
            if is_protected_notice_path(relpath):
                protected_set.add(relpath)
                entry_map[relpath] = (mode, sha)

        for relpath in REQUIRED_NOTICE_FILES:
            if relpath not in entry_map:
                errors.append(f"{relpath}: not found in {base_label}")

        for relpath in sorted(protected_set):
            mode, sha = entry_map[relpath]
            checked_protected_total += 1
            err = check_verbatim_against_base(repo_root, base_label, relpath, mode, sha)
            if err:
                errors.append(err)

        # 3. Diff working tree against merge-base with --no-renames so renames/deletions cannot evade checks.
        diff_res = run_git(repo_root, ["diff", "--name-status", "--no-renames", "-z", merge_base])
        for status, relpath in parse_name_status_z(diff_res.stdout):
            code = status[:1]
            if code == "M" or code == "T":
                modified_upstream_files.append(relpath)
                if relpath in protected_set:
                    # Already reported above by verbatim check.
                    continue
                s, msg = check_section_4b_header(repo_root, relpath, changelog_text)
                if s == "fail" and msg:
                    errors.append(msg)
            elif code == "D":
                deleted_upstream_files.append(relpath)
                if relpath in protected_set:
                    # Already reported above by verbatim check.
                    continue
                if relpath not in changelog_text:
                    errors.append(
                        f"{relpath}: upstream file deleted/renamed relative to {base_label} "
                        "without documenting the removal/rename in CHANGELOG.md"
                    )

    result = {
        "ok": len(errors) == 0,
        "upstream_ref": upstream_ref,
        "merge_base": merge_base,
        "required_notices_checked": checked_required,
        "protected_notice_and_license_files_checked": checked_protected_total,
        "third_party_dirs_discovered": len(third_party_dirs_seen),
        "modified_upstream_files_checked": len(modified_upstream_files),
        "deleted_upstream_files_checked": len(deleted_upstream_files),
        "warnings": warnings,
        "errors": errors,
    }

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        base_str = f"{upstream_ref}@{merge_base[:9]}" if upstream_ref and merge_base else "NONE"
        print(
            f"check_notices: base={base_str} "
            f"required={checked_required} protected_total={checked_protected_total} "
            f"third_party_dirs={len(third_party_dirs_seen)} "
            f"modified_upstream={len(modified_upstream_files)} "
            f"deleted_upstream={len(deleted_upstream_files)} errors={len(errors)}"
        )
        for w in warnings:
            print(f"  WARN: {w}", file=sys.stderr)
        for e in errors:
            print(f"  FAIL: {e}", file=sys.stderr)

    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
