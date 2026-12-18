#!/usr/bin/env bash
# OpenRattle one-command local quickstart.
# Builds `antt` into an isolated cache directory (without modifying Cargo.lock or
# rust-toolchain.toml), checks `openrattle/examples/quickstart-antt/src`, and runs
# OpenRattle's hygiene gates.
#
# Usage:
#   ./scripts/quickstart.sh               # build antt (fast dev profile: opt-level=1, debug=0) & run checks
#   ./scripts/quickstart.sh --release     # build full release profile (fat LTO; ~15m, ~9 GiB RAM)
#   ./scripts/quickstart.sh --skip-gates  # build antt and check quickstart-antt only
set -euo pipefail

PROFILE="dev"
SKIP_GATES=""
for arg in "$@"; do
  case "$arg" in
    --release) PROFILE="release" ;;
    --skip-gates) SKIP_GATES=1 ;;
    -h|--help)
      sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "quickstart.sh: unknown option: $arg" >&2
      exit 2
      ;;
  esac
done

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
cd "$REPO_ROOT"

if ! command -v cargo >/dev/null 2>&1; then
  echo "ERROR: cargo not found on PATH. Install Rust via https://rustup.rs/ first." >&2
  exit 1
fi

TARGET_DIR="${OPENRATTLE_ANTT_TARGET_DIR:-${XDG_CACHE_HOME:-$HOME/.cache}/openrattle/antt-target}"
mkdir -p "$TARGET_DIR"

# Respect antt/rust-toolchain.toml if its pinned toolchain is already installed; otherwise
# use OPENRATTLE_RUST_TOOLCHAIN or the highest already-installed rustup toolchain without
# triggering an implicit download.
TOOLCHAIN_ENV=()
if [[ -n "${OPENRATTLE_RUST_TOOLCHAIN:-}" ]]; then
  TOOLCHAIN_ENV=(env "RUSTUP_TOOLCHAIN=${OPENRATTLE_RUST_TOOLCHAIN}")
elif command -v rustup >/dev/null 2>&1; then
  PINNED="$(python3 -B -c 'import tomllib; print(tomllib.load(open("antt/rust-toolchain.toml", "rb"))["toolchain"]["channel"])' 2>/dev/null || true)"
  INSTALLED="$(rustup toolchain list 2>/dev/null | awk '{print $1}')"
  if [[ -n "$PINNED" ]] && grep -q "^${PINNED}" <<<"$INSTALLED"; then
    echo "== Using pinned toolchain from antt/rust-toolchain.toml: ${PINNED}"
  else
    FALLBACK="$(rustup show active-toolchain 2>/dev/null | awk '{print $1}' || true)"
    if [[ -z "$FALLBACK" ]]; then
      FALLBACK="$(head -n 1 <<<"$INSTALLED")"
    fi
    if [[ -n "$FALLBACK" ]]; then
      echo "== Note: pinned toolchain (${PINNED:-unknown}) is not installed locally; building with installed toolchain ${FALLBACK} (no implicit download)."
      TOOLCHAIN_ENV=(env "RUSTUP_TOOLCHAIN=${FALLBACK}")
    fi
  fi
fi

echo "== 1. Building antt (${PROFILE} profile -> ${TARGET_DIR})"
BUILD_ARGS=(build --locked -p antt)
BIN_SUBDIR="debug"
if [[ "$PROFILE" == "release" ]]; then
  BUILD_ARGS+=(--release)
  BIN_SUBDIR="release"
fi

(
  cd "$REPO_ROOT/antt"
  unset RUSTFLAGS CARGO_ENCODED_RUSTFLAGS
  CARGO_TARGET_DIR="$TARGET_DIR" "${TOOLCHAIN_ENV[@]}" cargo "${BUILD_ARGS[@]}"
)

ANTT_BIN="${TARGET_DIR}/${BIN_SUBDIR}/antt"
if [[ ! -x "$ANTT_BIN" ]]; then
  echo "ERROR: expected compiled binary at ${ANTT_BIN}" >&2
  exit 1
fi

echo "== 2. Checking openrattle/examples/quickstart-antt/src (cold --no-cache)"
(
  cd "$REPO_ROOT/openrattle/examples/quickstart-antt"
  "$ANTT_BIN" check --no-cache src
)

echo "== 3. Running Rattle skill hygiene gate on quickstart-antt"
"$REPO_ROOT/.agents/skills/rattle/scripts/rattle-gates.sh" "$REPO_ROOT/openrattle/examples/quickstart-antt"

if [[ -z "$SKIP_GATES" ]]; then
  echo "== 4. Running OpenRattle repository gates"
  "$REPO_ROOT/scripts/check_openrattle.sh"
fi

echo ""
echo "OpenRattle quickstart is ready!"
echo "  AnTT binary: ${ANTT_BIN}"
echo "  Try next:"
echo "    (cd openrattle/examples/quickstart-antt && \"${ANTT_BIN}\" type src/Lib.antt clamp_in_bounds)"
echo "    (cd openrattle/examples/quickstart-antt && \"${ANTT_BIN}\" nf src/Lib.antt double_three)"
echo "    (cd antt && \"${ANTT_BIN}\" check --no-cache lib)"
