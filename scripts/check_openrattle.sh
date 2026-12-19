#!/usr/bin/env bash
# OpenRattle repository-wide mechanical hygiene and governance gate.
# Run before every commit and PR:
#   ./scripts/check_openrattle.sh
#   ./scripts/check_openrattle.sh --strict   # require ledger & Lean toolchain when present
set -euo pipefail

STRICT=""
for arg in "$@"; do
  case "$arg" in
    --strict) STRICT=1 ;;
    -h|--help)
      echo "usage: ./scripts/check_openrattle.sh [--strict]"
      exit 0
      ;;
    *)
      echo "check_openrattle.sh: unknown option: $arg" >&2
      exit 2
      ;;
  esac
done

cd "$(dirname "$0")/.."

echo "== 1. Apache 2.0 notices, third_party licenses & Section 4(b) headers"
if [[ -n "${OPENRATTLE_ALLOW_NO_UPSTREAM:-}" ]]; then
  python3 scripts/check_notices.py --allow-no-upstream
else
  python3 scripts/check_notices.py
fi

echo "== 2. OpenRattle append-only ledger"
LEDGER_ARGS=()
if [[ -n "$STRICT" ]]; then
  LEDGER_ARGS+=(--require)
fi
if [[ -n "${OPENRATTLE_LEDGER_BASE_REF:-}" ]]; then
  LEDGER_ARGS+=(--base-ref "$OPENRATTLE_LEDGER_BASE_REF")
fi
if [[ ${#LEDGER_ARGS[@]} -gt 0 ]]; then
  python3 scripts/check_openrattle_ledger.py "${LEDGER_ARGS[@]}"
else
  python3 scripts/check_openrattle_ledger.py
fi

echo "== 3. Scripts and GitHub workflow sanity"
bash -n scripts/check_openrattle.sh
python3 -B -m py_compile scripts/check_notices.py scripts/check_openrattle_ledger.py
python3 -B - <<'PY'
from pathlib import Path
import sys

root = Path(".")
gh = root / ".github"
if not gh.is_dir():
    sys.exit(0)

yaml_mod = None
try:
    import yaml  # type: ignore
    yaml_mod = yaml
except Exception:
    yaml_mod = None

files = sorted(list(gh.rglob("*.yml")) + list(gh.rglob("*.yaml")))
for f in files:
    text = f.read_text(encoding="utf-8")
    if not text.strip():
        print(f"FAIL: empty YAML file: {f}", file=sys.stderr)
        sys.exit(1)
    if "<<<<<<<" in text or ">>>>>>>" in text:
        print(f"FAIL: conflict markers in {f}", file=sys.stderr)
        sys.exit(1)
    if yaml_mod is not None:
        yaml_mod.safe_load(text)
print(f"   checked {len(files)} YAML file(s)" + (" (parsed with PyYAML)" if yaml_mod else " (basic syntax check)"))
PY

echo "== 4. OpenRattle Lean 4 scaffold hygiene & axiom audit (when present)"
if [[ -d openrattle/lean ]] && find openrattle/lean -name '*.lean' -not -path '*/.lake/*' | grep -q .; then
  python3 -B - <<'PY'
from pathlib import Path
import re, sys

ESCAPE_RE = re.compile(
    r"\b(sorry|admit|native_decide|bv_decide|implemented_by|unsafe)\b"
    r"|\+native\b"
    r"|@\[[^\]]*\b(extern|implemented_by)\b"
    r"|^\s*(?:@\[[^\]]*\]\s*)*(?:(?:private|protected|noncomputable|partial)\s+)*(axiom|opaque)\b"
    r"|\bmaxHeartbeats\s+0\b"
)

def strip_lean_comments(src: str) -> str:
    """Strip Lean `--` line comments and nested `/- ... -/` block comments while preserving line numbers."""
    out: list[str] = []
    i = 0
    n = len(src)
    block_depth = 0
    in_string = False
    while i < n:
        ch = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if block_depth > 0:
            if ch == "/" and nxt == "-":
                block_depth += 1
                out.append("  ")
                i += 2
            elif ch == "-" and nxt == "/":
                block_depth -= 1
                out.append("  ")
                i += 2
            else:
                out.append("\n" if ch == "\n" else " ")
                i += 1
            continue
        if in_string:
            if ch == "\\" and i + 1 < n:
                out.append(ch)
                out.append(nxt)
                i += 2
            else:
                if ch == '"':
                    in_string = False
                out.append(ch)
                i += 1
            continue
        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
        elif ch == "/" and nxt == "-":
            block_depth = 1
            out.append("  ")
            i += 2
        elif ch == "-" and nxt == "-":
            while i < n and src[i] != "\n":
                out.append(" ")
                i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)

root = Path("openrattle/lean")
hits: list[str] = []
declared_theorems: set[str] = set()

for f in sorted(root.rglob("*.lean")):
    if ".lake" in f.parts:
        continue
    raw = f.read_text(encoding="utf-8")
    stripped = strip_lean_comments(raw)
    raw_lines = raw.splitlines()
    ns_stack: list[str] = []
    is_proof_dir = "Sanity" in f.parts or "Results" in f.parts
    for lineno, line in enumerate(stripped.splitlines(), start=1):
        if ESCAPE_RE.search(line):
            hits.append(f"{f}:{lineno}:{raw_lines[lineno - 1]}")
        if is_proof_dir:
            m_ns = re.match(r"^\s*namespace\s+([A-Za-z0-9_.']+)", line)
            if m_ns:
                ns_stack.append(m_ns.group(1))
            m_end = re.match(r"^\s*end\s+([A-Za-z0-9_.']+)", line)
            if m_end and ns_stack and ns_stack[-1] == m_end.group(1):
                ns_stack.pop()
            m_thm = re.match(r"^\s*(?:private\s+|protected\s+)?theorem\s+([A-Za-z0-9_.']+)", line)
            if m_thm:
                name = m_thm.group(1)
                fq = ".".join([*ns_stack, name]) if ns_stack else name
                declared_theorems.add(fq)

if hits:
    for h in hits:
        print(h, file=sys.stderr)
    print("FAIL: forbidden escape hatches found in openrattle/lean/", file=sys.stderr)
    sys.exit(1)

axioms_file = root / "scripts/PrintAxioms.lean"
if declared_theorems and axioms_file.is_file():
    audited: set[str] = set()
    for line in axioms_file.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*#print\s+axioms\s+([A-Za-z0-9_.']+)", line)
        if m:
            audited.add(m.group(1))
    missing_audit = sorted(declared_theorems - audited)
    if missing_audit:
        print(
            "FAIL: theorem(s) in openrattle/lean/{Sanity,Results} missing from scripts/PrintAxioms.lean: "
            + ", ".join(missing_audit),
            file=sys.stderr,
        )
        sys.exit(1)
    print(f"   no escape hatches in openrattle/lean/ ({len(declared_theorems)} theorems covered by PrintAxioms.lean)")
else:
    print("   no escape hatches in openrattle/lean/")
PY
  if command -v lake >/dev/null 2>&1; then
    echo "== 4a. lake build (openrattle/lean)"
    (cd openrattle/lean && lake build)
    if [[ -f openrattle/lean/scripts/PrintAxioms.lean ]]; then
      echo "== 4b. Lean #print axioms audit (standard axioms only)"
      (cd openrattle/lean && lake env lean scripts/PrintAxioms.lean) | python3 -B -c '
import re, sys

STANDARD = {"propext", "Classical.choice", "Quot.sound"}
audit_file = sys.argv[1]
out = " ".join(sys.stdin.read().split())
expected = sum(1 for line in open(audit_file, encoding="utf-8") if line.lstrip().startswith("#print axioms"))
reports = re.findall(r"\x27([^\x27]+)\x27 (depends on axioms: \[([^\]]*)\]|does not depend on any axioms)", out)
bad = [
    (name, axioms)
    for name, _, axioms in reports
    if axioms and not {a.strip() for a in axioms.split(",") if a.strip()} <= STANDARD
]
for name, _, axioms in reports:
    label = axioms or "no axioms"
    print(f"   {name}: {label}")
if bad or len(reports) != expected or expected == 0:
    print(
        f"FAIL: Lean axiom audit got {len(reports)} reports for {expected} expected theorems; non-standard: {bad}",
        file=sys.stderr,
    )
    sys.exit(1)
print(f"   ok ({len(reports)}/{expected} theorems checked; standard axioms only)")
' openrattle/lean/scripts/PrintAxioms.lean
    fi
  else
    if [[ -n "$STRICT" ]]; then
      echo "FAIL: openrattle/lean/ exists but 'lake' is not on PATH (--strict)" >&2
      exit 1
    fi
    echo "   SKIP: 'lake' not found on PATH; skipping lake build & axiom audit"
  fi
else
  echo "   SKIP: no Lean files under openrattle/lean/ yet"
fi

echo "== 5. Zero-escape-hatch scan on OpenRattle-owned .rt/.antt files (when present)"
if [[ -d openrattle ]] && find openrattle \( -name '*.rt' -o -name '*.antt' \) -not -path '*/.lake/*' | grep -q .; then
  if find openrattle \( -name '*.rt' -o -name '*.antt' \) -not -path '*/.lake/*' -print0 |
     xargs -0 grep -nE 'proved[[:space:]]*=[[:space:]]*False|--allow-holes|^[[:space:]]*(pub[[:space:]]+)?axiom[[:space:]]'; then
    echo "FAIL: forbidden proof escape hatches found in openrattle/ .rt/.antt files" >&2
    exit 1
  fi
  echo "   no escape hatches in openrattle/ .rt/.antt files"
else
  echo "   SKIP: no .rt/.antt files under openrattle/ yet"
fi

echo "ALL OPENRATTLE CHECKS PASSED"
