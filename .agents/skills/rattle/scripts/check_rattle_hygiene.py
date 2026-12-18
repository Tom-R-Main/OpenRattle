#!/usr/bin/env python3
"""Hygiene, escape-hatch, axiom, and toolchain preflight gate for Rattle/AnTT/Lean.

Run from a Rattle crate, standalone AnTT project, Lean companion project, or
OpenRattle repository root:

    "$RATTLE_SKILL_DIR/scripts/rattle-gates.sh" [PATH] [OPTIONS]
    python3 "$RATTLE_SKILL_DIR/scripts/check_rattle_hygiene.py" [PATH] [OPTIONS]

What it checks (non-mutating by default):
    1. Detects project type(s): rattle-bazel, antt-project, antt-workspace,
       lean-companion, rust-driver.
    2. Scans .rt, .antt, BUILD.bazel/*.bzl, antt-project.json, and .lean files
       for forbidden proof escapes, unapproved axioms, FFI axioms, and silent
       contract pattern-binding traps (e.g. `Some LIMIT`, `Some 1u8`).
    3. Audits available verification binaries (bazel, rattle, antt, antt-core,
       lake, cargo) and host platform (x86_64/linux vs macOS) WITHOUT
       downloading toolchains or faking a pass when checkers are absent.
    4. With --run, invokes available live checkers (never fakes pass if a
       required checker binary is not installed/built: exits 6).
    5. Emits a single parseable `summary: ...` line (or `--json`).

Exit codes:
    0   Hygiene clean (and any --run live checks passed)
    1   Forbidden proof escape(s) or unapproved axiom(s) found
    2   Usage error or invalid path
    6   --run requested, but a required checker binary is missing/unbuilt
    10  A live checker invoked via --run failed
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".lake",
    "target",
    "node_modules",
    "__pycache__",
    ".cache",
    ".venv",
    "venv",
    "third_party",
    ".t3",
}

DEFAULT_TEST_SKIP_DIRS = {
    "tests",
    "test",
    "testdata",
    "fixtures",
    "mathlib",
}

# Known AnTT/Rattle uppercase constructors that are legitimate after `Some `
SAFE_SOME_CONSTRUCTORS = {
    "None",
    "Some",
    "Ok",
    "Err",
    "True",
    "False",
    "Lift",
    "Unit",
    "List",
    "Bool",
    "Option",
    "Result",
    "Float",
    "Path",
}


@dataclass
class Finding:
    severity: str  # "error" | "warning"
    rule: str
    path: str
    line: int
    detail: str


def strip_hash_comments(text: str) -> str:
    """Strip # comments outside single/double-quoted strings, keeping newlines."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_str: str | None = None
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == in_str:
                in_str = None
            i += 1
        else:
            if ch in ("'", '"'):
                in_str = ch
                out.append(ch)
                i += 1
            elif ch == "#":
                while i < n and text[i] != "\n":
                    out.append(" ")
                    i += 1
            else:
                out.append(ch)
                i += 1
    return "".join(out)


def strip_nested_comments_and_strings(
    text: str,
    line_comment: str,
    block_open: str,
    block_close: str,
    strip_strings: bool = True,
) -> str:
    """Replace comments (nested blocks + line) and optionally strings with spaces, preserving newlines."""
    out: list[str] = []
    i = 0
    n = len(text)
    depth = 0
    in_str = False
    bo_len = len(block_open)
    bc_len = len(block_close)
    lc_len = len(line_comment)

    while i < n:
        if depth > 0:
            if text.startswith(block_open, i):
                depth += 1
                out.append(" " * bo_len)
                i += bo_len
            elif text.startswith(block_close, i):
                depth -= 1
                out.append(" " * bc_len)
                i += bc_len
            else:
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
            continue

        if in_str:
            ch = text[i]
            if ch == "\\" and i + 1 < n:
                out.append("  " if text[i + 1] != "\n" else " \n")
                i += 2
                continue
            if ch == '"':
                in_str = False
                out.append(" " if strip_strings else '"')
                i += 1
                continue
            out.append("\n" if ch == "\n" else (" " if strip_strings else ch))
            i += 1
            continue

        if text.startswith(block_open, i):
            depth = 1
            out.append(" " * bo_len)
            i += bo_len
            continue

        if text.startswith(line_comment, i):
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
            continue

        if strip_strings and text[i] == '"':
            in_str = True
            out.append(" ")
            i += 1
            continue

        out.append(text[i])
        i += 1

    return "".join(out)


def strip_rust_comments(text: str) -> str:
    """Strip Rust // and nested /* ... */ comments while preserving line numbers."""
    return strip_nested_comments_and_strings(
        text, line_comment="//", block_open="/*", block_close="*/", strip_strings=False
    )


def line_of_offset(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def relpath(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def walk_files(
    target: Path,
    *,
    include_tests: bool = False,
    all_upstream: bool = False,
) -> tuple[list[Path], str | None]:
    if target.is_file():
        return [target], None

    scope_note: str | None = None
    scan_roots: list[Path] = [target]

    # At the Rattle / OpenRattle monorepo root, avoid flooding output with upstream
    # fixtures, dialects, and Mathlib unless --all-upstream is explicitly passed.
    is_monorepo_root = (target / "rattle").is_dir() and (target / "antt").is_dir()
    if is_monorepo_root and not all_upstream:
        own_dir = target / "openrattle"
        if own_dir.is_dir():
            scan_roots = [own_dir]
            scope_note = (
                "monorepo root detected — scanning OpenRattle-owned `openrattle/` "
                "(pass a crate/project path or `--all-upstream` to scan upstream trees)"
            )
        else:
            scan_roots = []
            scope_note = (
                "monorepo root detected — pass a specific crate/project path "
                "(e.g. `rattle/examples/exprc`, `antt/lib`) or `--all-upstream`"
            )

    files: list[Path] = []
    skip_dirs = set(SKIP_DIRS)
    if not include_tests:
        skip_dirs |= DEFAULT_TEST_SKIP_DIRS

    for scan_root in scan_roots:
        for dirpath, dirnames, filenames in os.walk(scan_root):
            cur = Path(dirpath)
            pruned: list[str] = []
            for d in sorted(dirnames):
                if d in skip_dirs or d.startswith("bazel-"):
                    continue
                # Skip AnTT primer's intentional hole demonstrations unless targeted directly or --include-tests
                if (
                    not include_tests
                    and d == "primer"
                    and cur.name == "docs"
                    and (cur / d) != target
                ):
                    continue
                pruned.append(d)
            dirnames[:] = pruned
            for name in sorted(filenames):
                p = cur / name
                if p.is_symlink() and not p.exists():
                    continue
                files.append(p)
    return files, scope_note


def find_repo_root(start: Path) -> Path:
    cur = start.resolve()
    if cur.is_file():
        cur = cur.parent
    for cand in [cur, *cur.parents]:
        if (cand / ".git").exists():
            return cand
    return cur


def detect_kinds(target: Path, files: list[Path]) -> list[str]:
    root = target if target.is_dir() else target.parent
    kinds: list[str] = []

    has_rt = any(f.suffix == ".rt" for f in files)
    has_rattle_bzl = False
    for f in files:
        if f.name in ("BUILD", "BUILD.bazel") or f.suffix == ".bzl":
            try:
                txt = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if re.search(r"\b(rattle_library|rattle_binary|rattle_join)\b", txt):
                has_rattle_bzl = True
                break
    if has_rt or has_rattle_bzl:
        kinds.append("rattle-bazel")

    if any(f.name == "antt-project.json" for f in files):
        kinds.append("antt-project")

    cargo_toml = root / "Cargo.toml"
    antt_cargo = root / "antt" / "Cargo.toml"
    for ct in (cargo_toml, antt_cargo):
        if ct.is_file():
            try:
                txt = ct.read_text(encoding="utf-8", errors="replace")
                if "antt-elab" in txt or "antt-core" in txt or 'name = "antt"' in txt:
                    if "antt-workspace" not in kinds:
                        kinds.append("antt-workspace")
            except OSError:
                pass

    if any(
        f.name in ("lakefile.toml", "lakefile.lean", "lean-toolchain") or f.suffix == ".lean"
        for f in files
    ):
        kinds.append("lean-companion")

    driver_names = ("x.py", "xtask", "justfile", "Justfile", "Makefile")
    if any((root / d).exists() for d in driver_names):
        kinds.append("rust-driver")

    if not kinds and any(f.suffix == ".antt" for f in files):
        kinds.append("antt-files")

    return kinds or ["unknown"]


def probe_tools(root: Path) -> dict[str, str | None]:
    repo_root = find_repo_root(root)
    search_roots = [root] if root == repo_root else [root, repo_root]

    cache_target = Path(
        os.environ.get(
            "OPENRATTLE_ANTT_TARGET_DIR",
            Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
            / "openrattle"
            / "antt-target",
        )
    )

    def find_bin(
        name: str,
        local_candidates: Iterable[str],
        abs_candidates: Iterable[Path] = (),
    ) -> str | None:
        found = shutil.which(name)
        if found:
            return found
        for base in search_roots:
            for rel in local_candidates:
                cand = base / rel
                if cand.is_file() and os.access(cand, os.X_OK):
                    return str(cand)
        for cand in abs_candidates:
            if cand.is_file() and os.access(cand, os.X_OK):
                return str(cand)
        return None

    return {
        "bazel": find_bin("bazel", ()),
        "rattle": find_bin("rattle", ("rattle/build/rattle", "build/rattle")),
        "antt": find_bin(
            "antt",
            ("antt/target/release/antt", "target/release/antt", "antt/target/debug/antt", "target/debug/antt"),
            (cache_target / "release" / "antt", cache_target / "debug" / "antt"),
        ),
        "antt-core": find_bin(
            "antt-core",
            ("antt/target/release/antt-core", "target/release/antt-core", "antt/target/debug/antt-core", "target/debug/antt-core"),
            (cache_target / "release" / "antt-core", cache_target / "debug" / "antt-core"),
        ),
        "lake": find_bin("lake", ()),
        "cargo": find_bin("cargo", ()),
    }


def scan_bazel(
    path: Path,
    root: Path,
    allowed_axioms: set[str],
    findings: list[Finding],
    axioms_found: set[str],
) -> None:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    clean = strip_hash_comments(raw)
    rp = relpath(path, root)

    for m in re.finditer(r"\bproved\s*=\s*False\b", clean):
        findings.append(
            Finding(
                "error",
                "rattle-proved-false",
                rp,
                line_of_offset(clean, m.start()),
                "proved = False disables all Rattle proofs (no safety guarantee)",
            )
        )

    for m in re.finditer(r"\bunproved\s*=\s*(\[[^\]]*\])", clean):
        inner = m.group(1)[1:-1].strip()
        if inner:
            findings.append(
                Finding(
                    "error",
                    "rattle-unproved-modules",
                    rp,
                    line_of_offset(clean, m.start()),
                    f"unproved modules listed: {m.group(1).strip()}",
                )
            )

    for m in re.finditer(r"\brattle_join\s*\(", clean):
        findings.append(
            Finding(
                "error",
                "rattle-join-unproved",
                rp,
                line_of_offset(clean, m.start()),
                "rattle_join always builds an unproved executable",
            )
        )

    for m in re.finditer(r"checked\s*=\s*take", clean):
        findings.append(
            Finding(
                "error",
                "rattle-prechecked-proofs",
                rp,
                line_of_offset(clean, m.start()),
                "--define checked=take trusts externally prechecked proofs",
            )
        )

    for m in re.finditer(r"\baxioms\s*=\s*\[([^\]]*)\]", clean):
        items = re.findall(r"""["']([^"']+)["']""", m.group(1))
        ln = line_of_offset(clean, m.start())
        for ax in items:
            axioms_found.add(ax)
            if ax not in allowed_axioms:
                findings.append(
                    Finding(
                        "error",
                        "rattle-bazel-axiom",
                        rp,
                        ln,
                        f"unapproved Bazel axiom '{ax}' (pass --allow-axioms to permit)",
                    )
                )


def scan_antt(
    path: Path,
    root: Path,
    allowed_axioms: set[str],
    findings: list[Finding],
    axioms_found: set[str],
) -> None:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    clean = strip_nested_comments_and_strings(
        raw, line_comment="--", block_open="{-", block_close="-}", strip_strings=True
    )
    rp = relpath(path, root)

    # Interactive probe `{! e !}`
    for m in re.finditer(r"\{!", clean):
        findings.append(
            Finding(
                "error",
                "antt-probe",
                rp,
                line_of_offset(clean, m.start()),
                "interactive probe `{! ... !}` left in AnTT source",
            )
        )

    # Holes `?` or `?name` preceded by start-of-line, whitespace, or opening bracket/delimiter
    # (excludes identifiers/operators ending in `?` such as `get_elem?`, `≤?`, `=?`).
    hole_re = re.compile(
        r"(?:^|(?<=[\s(\[{,;]))\?(?:[A-Za-z_][A-Za-z0-9_'\-]*)?(?=$|[\s,;\)\]\}\.])",
        re.MULTILINE,
    )
    for m in hole_re.finditer(clean):
        findings.append(
            Finding(
                "error",
                "antt-hole",
                rp,
                line_of_offset(clean, m.start()),
                f"unfilled AnTT hole `{m.group(0)}`",
            )
        )

    # `axiom` declarations (handles both `axiom pub NAME` and `pub axiom NAME`)
    for m in re.finditer(
        r"(?m)^[ \t]*(?:(?:pub|unfoldable|abbrev)[ \t]+)*axiom[ \t]+(?:(?:pub|unfoldable|abbrev)[ \t]+)*([^\s:{(]+)",
        clean,
    ):
        ax_name = m.group(1)
        axioms_found.add(ax_name)
        if ax_name not in allowed_axioms:
            findings.append(
                Finding(
                    "error",
                    "antt-axiom-decl",
                    rp,
                    line_of_offset(clean, m.start()),
                    f"axiom declaration `{ax_name}` (pass --allow-axioms to permit)",
                )
            )


def scan_antt_project_json(
    path: Path,
    root: Path,
    allowed_axioms: set[str],
    findings: list[Finding],
    axioms_found: set[str],
) -> None:
    rp = relpath(path, root)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        findings.append(
            Finding("error", "antt-project-json-invalid", rp, 1, f"invalid JSON: {exc}")
        )
        return

    raw_axioms = data.get("axioms", [])
    if isinstance(raw_axioms, list):
        for ax in raw_axioms:
            if not isinstance(ax, str):
                continue
            axioms_found.add(ax)
            if ax not in allowed_axioms:
                findings.append(
                    Finding(
                        "error",
                        "antt-project-axiom",
                        rp,
                        1,
                        f"unapproved axiom '{ax}' in antt-project.json (pass --allow-axioms to permit)",
                    )
                )


def extract_contract_clauses(clean_rt: str) -> list[tuple[int, str]]:
    """Extract `{ ... }` bodies following Rattle contract keywords."""
    clauses: list[tuple[int, str]] = []
    kw_re = re.compile(
        r"\b(?:requires|ensures|always|panics_only_if|total_if|invariant)\b[^{;\n]*\{"
    )
    n = len(clean_rt)
    for m in kw_re.finditer(clean_rt):
        start_brace = m.end() - 1
        depth = 1
        i = start_brace + 1
        while i < n and depth > 0:
            if clean_rt[i] == "{":
                depth += 1
            elif clean_rt[i] == "}":
                depth -= 1
            i += 1
        body = clean_rt[start_brace + 1 : i - 1]
        clauses.append((start_brace + 1, body))
    return clauses


def scan_rattle_rt(
    path: Path,
    root: Path,
    strict_patterns: bool,
    findings: list[Finding],
) -> None:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    clean = strip_rust_comments(raw)
    rp = relpath(path, root)

    # FFI extern blocks / functions (become axioms in Rattle!)
    for m in re.finditer(r"\bextern\s+(?:\"[^\"]*\"\s*)?(?:\{|fn\b)", clean):
        findings.append(
            Finding(
                "warning",
                "rattle-ffi-axiom",
                rp,
                line_of_offset(clean, m.start()),
                "FFI `extern` contract becomes an axiom (MIR-only verdict; audit NAME.verdict.axioms)",
            )
        )

    pat_sev = "error" if strict_patterns else "warning"
    for base_off, body in extract_contract_clauses(clean):
        # Strip AnTT `-- ...` line comments inside clause
        clause_clean = re.sub(r"(?m)(?:^|[ \t])--[^\n]*", lambda m: " " * len(m.group(0)), body)

        # Suspicious `Some LIMIT` / `Some MAX_VAL` pattern-binding trap (without `types.`)
        for m in re.finditer(r"\bSome[ \t]+([A-Z][A-Z0-9_]{2,})\b", clause_clean):
            ident = m.group(1)
            if ident in SAFE_SOME_CONSTRUCTORS:
                continue
            # Check if used in a pattern context (`↦`) or looks like ALL_CAPS constant
            if ident.isupper():
                findings.append(
                    Finding(
                        pat_sev,
                        "rattle-contract-pattern-bind",
                        rp,
                        line_of_offset(clean, base_off + m.start()),
                        f"suspicious `{m.group(0)}` in contract: constants in patterns bind fresh variables (use `types.{ident}` or `≡ Some types.{ident}`)",
                    )
                )

        # Suspicious literal suffix/sign/char after `Some ` in pattern (`Some 1u8`, `Some -1`, `Some 'a'`)
        for m in re.finditer(
            r"\bSome[ \t]+(?:-\d+|\d+[ui](?:8|16|32|64|128|size)|'[^']')",
            clause_clean,
        ):
            findings.append(
                Finding(
                    pat_sev,
                    "rattle-contract-pattern-bind",
                    rp,
                    line_of_offset(clean, base_off + m.start()),
                    f"suspicious `{m.group(0)}` in contract: suffixed/signed/char literals bind variables in patterns",
                )
            )


LEAN_ESCAPE_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "lean-escape",
        re.compile(r"\b(sorry|native_decide|bv_decide|implemented_by|unsafe)\b"),
        "forbidden Lean escape hatch",
    ),
    (
        "lean-escape",
        re.compile(r"(?m)(?:^\s*|[;·|]\s*|\bby\s+)admit(?=$|[\s;)\]}])"),
        "forbidden Lean `admit` tactic",
    ),
    (
        "lean-escape",
        re.compile(r"\+native\b"),
        "forbidden `+native` (`decide +native`) escape hatch",
    ),
    (
        "lean-escape",
        re.compile(r"@\[[^\]]*\b(extern|implemented_by)\b"),
        "forbidden `@[extern]` / `@[implemented_by]` escape hatch",
    ),
    (
        "lean-escape",
        re.compile(r"(?m)^[ \t]*(?:@\[[^\]]*\][ \t]*)*(?:(?:private|protected|noncomputable|partial)[ \t]+)*(axiom|opaque)\b"),
        "forbidden `axiom` or `opaque` declaration",
    ),
    (
        "lean-escape",
        re.compile(r"\bmaxHeartbeats[ \t]+0\b"),
        "forbidden unbounded `maxHeartbeats 0`",
    ),
]


def scan_lean(path: Path, root: Path, findings: list[Finding]) -> None:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    clean = strip_nested_comments_and_strings(
        raw, line_comment="--", block_open="/-", block_close="-/", strip_strings=True
    )
    rp = relpath(path, root)

    for rule, rx, msg in LEAN_ESCAPE_PATTERNS:
        for m in rx.finditer(clean):
            findings.append(
                Finding(
                    "error",
                    rule,
                    rp,
                    line_of_offset(clean, m.start()),
                    f"{msg}: `{m.group(0).strip()}`",
                )
            )


def run_live_checks(
    root: Path,
    kinds: list[str],
    tools: dict[str, str | None],
    bazel_target: str | None,
    log_fn,
) -> tuple[str, str, int]:
    """Run available live checkers when --run is requested. Never fakes pass."""
    env = os.environ.copy()
    # Prevent implicit downloads if cargo/rustup is ever touched
    env.setdefault("CARGO_NET_OFFLINE", "true")

    ran_any = False
    missing: list[str] = []

    if "antt-project" in kinds:
        if not tools["antt"]:
            missing.append("antt")
        else:
            ran_any = True
            src_dir = root / "src"
            target_arg = "src" if src_dir.is_dir() else "."
            cmd = [tools["antt"], "check", "--no-cache", target_arg]
            log_fn(f"running: {' '.join(cmd)}")
            res = subprocess.run(cmd, cwd=root, env=env)
            if res.returncode != 0:
                return f"failed(antt={res.returncode})", "unproved", 10

    if "rattle-bazel" in kinds:
        if not tools["bazel"]:
            missing.append("bazel")
        else:
            ran_any = True
            tgt = bazel_target or "//..."
            cmd = [tools["bazel"], "build", tgt]
            log_fn(f"running: {' '.join(cmd)}")
            res = subprocess.run(cmd, cwd=root, env=env)
            if res.returncode != 0:
                return f"failed(bazel={res.returncode})", "unproved", 10

    lean_axioms_audited = False
    if "lean-companion" in kinds:
        if not tools["lake"]:
            missing.append("lake")
        elif (root / "lakefile.toml").exists() or (root / "lakefile.lean").exists():
            ran_any = True
            cmd = [tools["lake"], "build"]
            log_fn(f"running: {' '.join(cmd)}")
            res = subprocess.run(cmd, cwd=root, env=env)
            if res.returncode != 0:
                return f"failed(lake={res.returncode})", "unproved", 10
            axioms_script = root / "scripts" / "PrintAxioms.lean"
            if axioms_script.is_file():
                cmd_ax = [tools["lake"], "env", "lean", "scripts/PrintAxioms.lean"]
                log_fn(f"running: {' '.join(cmd_ax)}")
                res_ax = subprocess.run(cmd_ax, cwd=root, env=env, capture_output=True, text=True)
                if res_ax.returncode != 0:
                    return f"failed(print-axioms={res_ax.returncode})", "unproved", 10
                standard = {"propext", "Classical.choice", "Quot.sound"}
                out_norm = " ".join(res_ax.stdout.split())
                expected = sum(
                    1
                    for line in axioms_script.read_text(encoding="utf-8").splitlines()
                    if line.lstrip().startswith("#print axioms")
                )
                reports = re.findall(
                    r"'([^']+)' (depends on axioms: \[([^\]]*)\]|does not depend on any axioms)",
                    out_norm,
                )
                bad = [
                    (nm, ax)
                    for nm, _, ax in reports
                    if ax and not {a.strip() for a in ax.split(",") if a.strip()} <= standard
                ]
                if bad or len(reports) != expected or expected == 0:
                    return "failed(lean-axioms-nonstandard)", "unproved", 10
                lean_axioms_audited = True

    if missing:
        return f"unavailable({','.join(missing)})", "unproved", 6

    if not ran_any:
        return "skipped(no-runnable-root)", "unproved", 0

    if "antt-project" in kinds:
        trust = "fresh-cache-fast"
    elif "lean-companion" in kinds and "rattle-bazel" not in kinds:
        trust = "lean-checked" if lean_axioms_audited else "local-check"
    else:
        trust = "fast-kernel"
    return "ok", trust, 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="rattle-gates.sh",
        description="Hygiene, escape-hatch, axiom, and toolchain preflight gate for Rattle/AnTT/Lean.",
    )
    p.add_argument("path", nargs="?", default=".", help="Target directory or file (default: .)")
    p.add_argument("--json", action="store_true", help="Emit structured JSON report")
    p.add_argument(
        "--run",
        action="store_true",
        help="Also invoke available live checkers (exits 6 if a required binary is missing)",
    )
    p.add_argument(
        "--target",
        default=None,
        help="Optional Bazel target for --run (default: //...)",
    )
    p.add_argument(
        "--allow-axioms",
        default="",
        help="Comma-separated list of explicitly approved axiom names",
    )
    p.add_argument(
        "--strict-patterns",
        action="store_true",
        help="Treat suspicious `.rt` contract pattern binds (e.g. `Some LIMIT`) as errors",
    )
    p.add_argument(
        "--include-tests",
        action="store_true",
        help="Include tests/, fixtures/, mathlib/, and docs/primer/ in static scans",
    )
    p.add_argument(
        "--all-upstream",
        action="store_true",
        help="At a Rattle/OpenRattle monorepo root, scan upstream rattle/ and antt/ trees too",
    )
    return p.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    target = Path(args.path).resolve()
    if not target.exists():
        print(f"[rattle-gates] error: path not found: {args.path}", file=sys.stderr)
        return 2

    root = target if target.is_dir() else target.parent
    allowed_axioms = {a.strip() for a in args.allow_axioms.split(",") if a.strip()}
    files, scope_note = walk_files(
        target, include_tests=args.include_tests, all_upstream=args.all_upstream
    )
    kinds = detect_kinds(target, files)
    tools = probe_tools(root)
    host = f"{platform.system().lower()}/{platform.machine().lower()}"

    findings: list[Finding] = []
    axioms_found: set[str] = set()
    scanned = 0

    for f in files:
        if f.name in ("BUILD", "BUILD.bazel") or f.suffix == ".bzl":
            scanned += 1
            scan_bazel(f, root, allowed_axioms, findings, axioms_found)
        elif f.suffix == ".antt":
            scanned += 1
            scan_antt(f, root, allowed_axioms, findings, axioms_found)
        elif f.name == "antt-project.json":
            scanned += 1
            scan_antt_project_json(f, root, allowed_axioms, findings, axioms_found)
        elif f.suffix == ".rt":
            scanned += 1
            scan_rattle_rt(f, root, args.strict_patterns, findings)
        elif f.suffix == ".lean":
            scanned += 1
            scan_lean(f, root, findings)

    errors = [f for f in findings if f.severity == "error"]
    warnings = [f for f in findings if f.severity == "warning"]

    def log(msg: str) -> None:
        if not args.json:
            print(f"[rattle-gates] {msg}", flush=True)

    hygiene_status = "fail" if errors else "clean"
    live_status = "skipped"
    trust = "unproved"
    exit_code = 1 if errors else 0

    if args.run and not errors:
        live_status, trust, exit_code = run_live_checks(
            root, kinds, tools, args.target, log
        )

    avail = [k for k, v in tools.items() if v]
    miss = [k for k, v in tools.items() if not v]
    tools_summary = (
        f"ok({','.join(avail) or 'none'})/miss({','.join(miss) or 'none'})"
    )
    axioms_summary = ",".join(sorted(axioms_found)) if axioms_found else "none"
    summary = (
        f"summary: kind={','.join(kinds)} host={host} files={scanned} "
        f"hygiene={hygiene_status} errors={len(errors)} warnings={len(warnings)} "
        f"axioms={axioms_summary} tools={tools_summary} live={live_status} trust={trust} exit={exit_code}"
    )

    if args.json:
        payload = {
            "root": str(root),
            "kind": kinds,
            "scope_note": scope_note,
            "host": host,
            "linux_proved_kernel_supported": platform.system().lower() == "linux"
            and platform.machine().lower() in ("x86_64", "amd64"),
            "files_scanned": scanned,
            "hygiene": hygiene_status,
            "errors": len(errors),
            "warnings": len(warnings),
            "axioms": sorted(axioms_found),
            "tools": tools,
            "live": live_status,
            "trust": trust,
            "exit_code": exit_code,
            "findings": [asdict(f) for f in findings],
            "summary": summary,
        }
        print(json.dumps(payload, indent=2))
    else:
        log(f"root={root} kind={','.join(kinds)} host={host}")
        if scope_note:
            log(f"scope: {scope_note}")
        if platform.system().lower() != "linux":
            log(
                "note: non-Linux host — Rattle binaries target x86_64-linux and AnTT's proved kernel (antt-core default) runs on Linux only"
            )
        for f in findings:
            tag = "ERROR" if f.severity == "error" else "WARN "
            print(f"  {tag} [{f.rule}] {f.path}:{f.line}: {f.detail}")
        print(summary)

    return exit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
