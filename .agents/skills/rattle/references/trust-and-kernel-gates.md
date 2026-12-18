# Trust Model, Kernel Rechecks, and Contract Audit Checklist

Grounded in `rattle/docs/THREAT_MODEL.md`, `rattle/docs/THREAT_MODEL_DETAILS.md`,
`antt/docs/core-checker.md`, `antt/docs/what-accepted-says.md`,
`antt/docs/kernel/proved.md`, and `antt/docs/overview.md`.

**Core principle:** Rattle and AnTT defend against a *wrong proof* (even from
an adversarial or careless `proofs/` author), **not** against a wrong
specification, a misleading contract, a hostile build file, a stale cache, or a
bug in the trusted base.

---

## 1. The Trust Ladder

Always tag every verification claim with the highest rung actually verified:

| Rung | Label | What ran | What remains trusted / unverified |
|---|---|---|---|
| 0 | `unproved` | `proved = False`, `unproved` modules, `rattle_join`, `rattle build --unproved`, or `--allow-holes` | **No guarantee at all** — even safe Rattle code can corrupt memory |
| 1 | `local-check` | `bazel run //PKG:NAME.dev` or `antt check FILE` | Incremental / partial; skips `#[test]`, gives no verdict |
| 2 | `fast-kernel` | `bazel build //PKG:NAME` or warm `antt check src` (`kernels/judge`) | Warm cache, `kernels/judge` (~17.2k LOC, days old, unverified), elaborator (~410k LOC), frontend; unlinked library caveats |
| 3 | `fresh-cache-fast` | `ANTT_CACHE_DIR=/tmp/empty antt check --no-cache src` + `antt print --standalone FILE THM` | Eliminates stale cache & record-pack holes; still trusts `kernels/judge` + elaborator |
| 4 | `verified-kernel-aeneas` | Fresh empty cache + `antt-core --show NAME --kernel proved` (Linux) + `NAME.verdict.axioms` audit + executed verdict binary | Soundness proved via Charon/Aeneas in Lean for `kernels/proved`'s own rules (axiom-free, **proof unpublished**); trusts elaborator-to-source match, `num-bigint`, frontend-to-MIR, x86-64/Linux model, musl/bootstrap binary |
| 5 | `lean-checked` | `lake build` + `#print axioms` (standard 3 only) + optional `lake comparator` / `nanoda` | Lean 4 kernel (+ second checker), `Statements/` human review, Lean's 3 standard axioms |

---

## 2. Fresh-cache & `antt-core` verification commands

Verified directly against `antt/docs/core-checker.md` and `antt/docs/what-accepted-says.md`:

```sh
# 1. Build both binaries (x86-64 Linux, Rust nightly pinned in antt/rust-toolchain.toml;
#    host crates linking antt MUST keep overflow-checks = true!)
cargo build --release -p antt -p antt-core

# 2. Populate a brand-new EMPTY cache dir (MUST be an absolute path;
#    NEVER point ANTT_CACHE_DIR at a source directory — antt deletes inside it!)
#    Check the project/src DIRECTORY (single-file check leaves no .oantt for that file!).
rm -rf /tmp/antt-audit-cache && mkdir -p /tmp/antt-audit-cache
ANTT_CACHE_DIR=/tmp/antt-audit-cache target/release/antt check src

# 3. Inspect what the elaborator actually produced for the theorem (source <-> core match)
ANTT_CACHE_DIR=/tmp/antt-audit-cache target/release/antt print --standalone src/Lib.antt MY_THM

# 4. Recheck finished terms with NO elaborator, NO cache, NO record packs:
#    --kernel proved (default, Linux only), --kernel new (judge), or --kernel both
target/release/antt-core \
  --kernel proved \
  --show myproj.Lib.MY_THM \
  --allow-native-ext nat \
  /tmp/antt-audit-cache
```

Important `antt-core` rules:

- **Exit 0 (`passed`)** guarantees: every `.oantt` item checked cleanly, zero
  missing proofs/holes except `--allow-axioms`, and `--show NAME` is defined and
  printed with every definition its statement depends on plus its `axioms:` list.
- **`--kernel proved` runs on Linux only** (reserves up to 128 GiB virtual
  address space per heap; recurses on native stack, default `--stack-size 1GiB`).
  On macOS, `antt-core --kernel proved` is unavailable; report the platform gap
  honestly instead of claiming `verified-kernel-aeneas`.
- **Read `--show NAME` output carefully**: `antt-core` does not verify that a
  source file matches today's disk state, nor that an `--allow-axioms` item
  states what you think—read the printed statement and hashes (`--hashes`).
- **No model under axioms**: `kernels/proved`'s Lean theorem guarantees
  derivability under axioms, **not** consistency/model existence if `lem`, `ac`,
  or custom axioms are enabled.
- **Pure no-cache check without `antt-core`**: `antt check --no-cache src`
  elaborates and checks everything from source with zero disk trust, and
  `antt report` emits JSON (`"clean": true` iff zero cached items were admitted
  on trust).

---

## 3. Rattle trusted base & machine assumptions

Even with a clean whole-program verdict:

- **Proved**: MIR -> x86-64 executable bytes refinement (`IsBuiltFrom`),
  absence of MIR UB across all inputs and thread schedules, `main`'s contract,
  no panics (if claimed), termination (if `#[total]` and no thread starved).
- **Trusted (not proved)**:
  - **Frontend** (source -> MIR lowering, macros, dialect desugaring, method
    lookup): known to silently miscompile some edge cases; proofs hold of the
    emitted MIR, not necessarily source intent.
  - **Compiler binary**: backend *source* is verified, not the bootstrapped
    `rattle` executable linking AnTT + musl.
  - **Machine model**: x86-64-v3 (Intel Haswell/Gracemont+, AMD Zen+; no
    SEV/TDX/FRED/PT) + Linux 6.18 semantics (`x86-model/x86-user/docs/CLAIM.md`),
    tested in Lean (and assumed equivalent to AnTT's copy). Assumes no debugger,
    no `/proc` self-access, FDs 0/1/2 open, no blocking seccomp on runtime
    syscalls (`mremap`, `madvise`, `sched_yield`, `pwritev2`).
  - **Progress vs aborts**: backend theorem allows stack overflow (`SIGTRAP`)
    or OOM abort at *any* call. A binary that instantly OOMs satisfies every
    `ensures`, even `#[total]`. **Always run the verdict executable.**

---

## 4. Contract-review & soundness audit checklist

Run this checklist whenever reviewing or accepting a Rattle/AnTT proof:

### A. Misleading contracts (accepted with ZERO warning!)

- [ ] **Pattern-binding trap**: `Some LIMIT`, `Some Color::Red` (when value is
  `Option<&Color>` or a cell/wrapper/generic), `Some 1u8`, `Some -1`,
  `Some 'a'`, `let Warm = result`, `x∷[]` (no spaces), `n+1`, `refl` in a
  pattern, or an out-of-scope constructor (`zero`) all bind fresh variables and
  match *anything*. Require `result ≡ Some types.LIMIT` (or `types.mod-LIMIT`
  inside a submodule).
- [ ] **Vacuous preconditions & saturating `ℕ`**: Check `requires` is
  satisfiable (an impossible `requires` proves anything; `.new` in a
  precondition or invariant can make a contract empty; `a - b` on `ℕ` stops at
  `0`; `n / 0` is `0`).
- [ ] **Existentials over structs**: `(s : types.S) × ...` **ignores `S`'s
  invariant** and allows arbitrary `ℕ` values in `u8` fields—state invariants
  explicitly beside existentials.
- [ ] **Opaque interior-mutability equality**: Clauses see nothing inside
  `Cell`, `RefCell`, `Mutex`, `RwLock`, `OnceCell`/`OnceLock`, `Lazy*`,
  `Atomic*`, `Weak`, C function pointers, `MaybeUninit` `None`, or `dyn`
  guards. `result ≡ a` can hold when returning a different `Cell`.
- [ ] **Break-the-body test**: Sabotage the implementation (flip a sign, return
  a constant, skip a branch) and confirm `bazel build` **rejects** it.
- [ ] **Unreadable / deceptive contract text**: For high-stakes programs, write
  your own claim in a separate AnTT file and prove `main-guarantee ≡ MyClaim`
  by `refl` (as in `rattle/tests/programs/allowing/frugal/proofs/Guarantee.antt`).
- [ ] **Comment & Unicode traps**: `--` after a tab or NBSP does NOT start an
  AnTT comment; confusable homoglyphs can shadow `result`.

### B. Build, library, and cache holes

- [ ] **No unlinked-library trust**: A `rattle_library` may contain `unproved`
  modules, unverified `const fn` calls in constants, or bad `static` models in
  `proofs/Invariants.antt`. Only trust a library through a verified
  whole-program `rattle_binary` verdict.
- [ ] **No stale caches or mid-build edits**: Never save files during a build.
  Never rely on `--interfaces` without `--recheck-links` (and even with it,
  prefer a fresh empty `ANTT_CACHE_DIR` or `--no-cache` for verdicts of record).
- [ ] **No `--define checked=take`** (trusts external prechecked proofs) and no
  `proved = False` / `rattle_join` / `unproved` in `BUILD.bazel`.
- [ ] **Custom axioms must be fully explicit**: Never allow tactics, looked-up
  instances, inferred implicits, or `unfold ... in` inside or beneath any
  non-built-in `axiom` statement—contrived texts with inferred parts in axioms
  have proved `⊥` even under `--no-cache` and Bazel.

### C. FFI axiom audit (`extern` blocks)

- [ ] **Read `NAME.verdict.axioms`** after an up-to-date build (not an old
  artifact). Every foreign function is an axiom; one false axiom voids memory
  safety everywhere.
- [ ] **Check type aliases**: `type u32 = Nine` (a 1-variant enum) makes
  `extern fn getpid() -> u32` silently assume `getpid() == 9`. Read resolved
  types printed in `NAME.verdict.axioms`.
- [ ] **Raw pointers need starred clauses (`requires*`)**: A clause-free `safe`
  foreign import (or plain `requires`) assumes the C function **does not write**
  to any raw pointer, letting callers prove stale memory contents. Use `&mut`
  or `requires*`.
- [ ] **Check C layout & concurrency**: Struct layouts behind raw pointers /
  `NonNull` are unchecked. Every foreign axiom must hold concurrently across
  all threads (including during `exit()` handlers) and after Rattle closes FDs.
- [ ] **Remember MIR-only downgrade**: Any program with FFI has no verified
  machine-code theorem; linker, libc, dynamic loader, and foreign code are all
  trusted.
