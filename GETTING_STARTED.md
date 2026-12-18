# Getting Started with OpenRattle

You do not need a 32 GiB Linux box or a 6-hour compiler bootstrap to start writing and checking proofs in OpenRattle. Pick the path that matches your machine and what you want to do first.

| Path | Host OS | First-run time | What you get |
|---|---|---|---|
| **1. AnTT quickstart** | macOS or Linux | ~3–4 min build, <1s checks | Live `antt` proof checker, tactics (`omega`, `grind`, `rw`, `subst`), LSP, and verified `quickstart-antt` playground |
| **2. Lean 4 companion scaffold** | macOS or Linux | ~2 sec (with Lean `v4.35.0`) | Zero-Mathlib Lean 4 contract/effect/trust-level model (`35` sanity theorems + `#print axioms` audit) |
| **3. Second-kernel `antt-core` check** | Linux (or macOS via Docker) | ~5–15 min | Fresh-cache recheck with both `kernels/judge` and the Aeneas-verified `kernels/proved` |
| **4. Full Rattle `.rt` compiler** | x86-64 Linux (AVX2, 32 GiB RAM) | 4–6 hours initial bootstrap | Self-hosted verified Rattle compiler, `bazel run //tests/programs/cat`, verified x86-64 Linux binaries |

---

## Path 1: Fast local start with AnTT (macOS or Linux)

Rattle's specifications (`specs/`), invariants (`proofs/Invariants.antt`), and proofs (`proofs/`) are written in **AnTT**. Upstream's `[profile.dev]` in [antt/Cargo.toml](antt/Cargo.toml) already sets `opt-level = 1`, `debug = 0`, and `overflow-checks = true`, so you can build a fast, overflow-checked `antt` binary in a few minutes without paying for 15-minute fat-LTO release builds.

### One-command quickstart

```sh
git clone https://github.com/Tom-R-Main/OpenRattle.git
cd OpenRattle
./scripts/quickstart.sh
```

What `./scripts/quickstart.sh` does (non-destructively, without touching `Cargo.lock` or downloading unrequested Rust toolchains):

1. Compiles `antt` into `~/.cache/openrattle/antt-target/debug/antt` (reused on subsequent runs so repeat checks take <1s; measured at `3m 34s` cold on a 12-core Apple Silicon Mac with Rust `1.97.1`).
2. Checks [openrattle/examples/quickstart-antt/src/Lib.antt](openrattle/examples/quickstart-antt/src/Lib.antt) with `antt check --no-cache src` (`19` declarations admitted, `0` rejected, `0` holes in ~`0.6s`).
3. Runs the Rattle skill hygiene gate and `./scripts/check_openrattle.sh`.

### Explore AnTT interactively

Once built, point a shell variable at the binary and try the core commands:

```sh
ANTT="${XDG_CACHE_HOME:-$HOME/.cache}/openrattle/antt-target/debug/antt"

# Check the quickstart project
(cd openrattle/examples/quickstart-antt && "$ANTT" check --no-cache src)

# Inspect a proved theorem's type and evaluate a closed definition
(cd openrattle/examples/quickstart-antt && "$ANTT" type src/Lib.antt clamp_in_bounds)
(cd openrattle/examples/quickstart-antt && "$ANTT" nf src/Lib.antt double_three)

# Check all 85 modules (2,178 declarations) of AnTT's standard library (~0.64s cold on Apple Silicon)
(cd antt && "$ANTT" check --no-cache lib)

# Work through upstream's worked primer files
(cd antt && "$ANTT" check docs/primer/src/Toy.antt)
(cd antt && "$ANTT" check --allow-holes docs/primer/src/Holes.antt)
```

Read [openrattle/examples/quickstart-antt/README.md](openrattle/examples/quickstart-antt/README.md) for a 30-second interactive `?`-hole exercise, then continue with [antt/docs/primer.md](antt/docs/primer.md).

> **macOS note:** On macOS, `antt` prints a cache notice because `/proc/self/exe` is Linux-only. It automatically runs without a disk cache (`fresh-cache-fast` in-memory checking), so interactive proof development works normally; only on-disk caching and `antt-core`'s proved kernel require Linux.

---

## Path 2: Lean 4 companion scaffold (macOS or Linux)

If you have Lean `v4.35.0` installed via `elan`, you can build and axiom-audit OpenRattle's Lean 4 contract-calculus model in about 2 seconds (zero Mathlib download):

```sh
cd openrattle/lean
lake build
lake env lean scripts/PrintAxioms.lean
```

Or run the repository-wide check (which verifies all 498 upstream notices/licenses, the append-only ledger, Lean escape-hatch bans, and automatic `PrintAxioms.lean` coverage):

```sh
./scripts/check_openrattle.sh --strict
```

See [openrattle/lean/README.md](openrattle/lean/README.md) for how we prototype new Rattle contract/effect/resource-bound designs in Lean 4 before porting them to AnTT.

---

## Path 3: Fresh-cache + Aeneas slow-kernel recheck (`antt-core`, Linux)

Any PR touching `antt/` kernels, `antt-core`, `antt-terms`, `antt-elab`, or proof checking must pass a fresh-cache check plus a second-kernel recheck on Linux:

```sh
cd antt
cargo build --release --locked -p antt -p antt-core

# 1. Cold check with zero cache reads or writes (fresh-cache-fast)
target/release/antt check --no-cache lib

# 2. Populate a brand-new empty cache dir (do NOT pass --no-cache or --interfaces here)
#    and recheck with BOTH kernels (verified-kernel-aeneas)
FRESH_CACHE="$(mktemp -d)"
trap 'rm -rf "$FRESH_CACHE"' EXIT
ANTT_CACHE_DIR="$FRESH_CACHE" target/release/antt check lib
target/release/antt-core --kernel both --show std.Nat.add_comm "$FRESH_CACHE"
```

Note that `antt/README.md` reports ~9 GiB RAM for a fat-LTO release build. For smaller Linux containers/VMs (e.g., 8 GiB Docker on macOS), you can test with `cargo build --release --locked --config profile.release.lto=false -p antt -p antt-core` while preserving `overflow-checks = true`.

For full `antt/` contributor verification on Linux, always run the authoritative driver:

```sh
cd antt
unset RUSTFLAGS CARGO_ENCODED_RUSTFLAGS
FMT_CHECK=1 ./devloop.sh --landing            # ordinary antt/ PR
FMT_CHECK=1 ./devloop.sh --landing --kernel   # kernel / core / elaborator PR
```

---

## Path 4: Full Rattle `.rt` programs and verified x86-64 binaries (x86-64 Linux)

Compiling and verifying full `.rt` crates into verified x86-64 Linux executables currently requires **x86-64 Linux with AVX2, 16–32 GiB RAM, ~100 GB disk for full test suites, gcc, rustup, and [Bazelisk](https://bazel.build/install/bazelisk)** (see [rattle/README.md](rattle/README.md)):

```sh
# 1. Bootstrap the self-hosted Rattle compiler once (4–6 hours on 12 cores, 32 GiB RAM)
(cd antt && rustup target add x86_64-unknown-linux-musl)
(cd rattle && ./bootstrap.sh)

# 2. Verify and run a small Rattle program
cd rattle
echo hello | bazel run //tests/programs/cat
bazel test //tests/runner/stack:stack_test

# 3. Fast incremental proof loop on a single crate
bazel run //tests/programs/separate/a:a.dev
```

Read [rattle/docs/GUIDE.md](rattle/docs/GUIDE.md) for the full Rattle language guide (linear-by-default types, `#[derive(Drop)]`, `#![dialect(Rust)]`, contracts, `Model`, `Mutex<T, Leveled>`, and `&pin mut`), and inspect [rattle/tests/programs/separate/a/src/lib.rt](rattle/tests/programs/separate/a/src/lib.rt) for a concise multi-feature crate example.

---

## Using OpenRattle with AI coding agents

OpenRattle ships an enhanced `rattle` skill at [.agents/skills/rattle/SKILL.md](.agents/skills/rattle/SKILL.md) (alongside upstream's untouched [skills/rattle/SKILL.md](skills/rattle/SKILL.md) and [skills/antt/SKILL.md](skills/antt/SKILL.md)). It includes:

- Rattle-vs-Rust and AnTT-vs-Lean 4 translation guides
- Known contract-review traps (`Some LIMIT` variable binding, saturating `ℕ`, opaque `Cell` equality, FFI axioms)
- A non-mutating hygiene and preflight checker:
  ```sh
  .agents/skills/rattle/scripts/rattle-gates.sh openrattle/examples/quickstart-antt
  .agents/skills/rattle/scripts/rattle-gates.sh openrattle/lean --run
  ```

---

## Next steps

- Browse open, verified starter fixes in [openrattle/triage/cherry-pick-queue.md](openrattle/triage/cherry-pick-queue.md).
- Pick one of the 10 open questions in [openrattle/research/README.md](openrattle/research/README.md).
- Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a PR (including Apache 2.0 §4(b) modification headers and our `ci:approved` CI cost-protection rule).
