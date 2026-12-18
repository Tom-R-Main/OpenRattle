---
name: rattle
description: >-
  Write, prove, audit, and optimize Rattle programs (.rt/.rs with specs/, proofs/,
  lemmas/ in AnTT) and standalone AnTT developments (.antt, antt-project.json),
  and run fair Lean 4 vs AnTT verification checks. Use for Rattle contracts,
  loop invariants, open goals, AnTT tactics, threat-model/axiom audits,
  Rattle-vs-Rust differences, and hygiene or kernel validation gates.
license: Apache-2.0
---

# Rattle & AnTT

Use this skill for Rattle systems code (`.rt`, `#![dialect(Rust)]`, `.rs`),
Rattle/AnTT specifications and proofs (`specs/`, `proofs/`, `lemmas/`, `.antt`),
trust-boundary audits, and Lean 4 ↔ AnTT comparisons. Neither this skill nor
model memory is a source of truth: verify syntax, lemmas, and verdicts against
the repository's docs (`rattle/docs/GUIDE.md`, `antt/docs/primer.md`,
`skills/rattle/SKILL.md`, `skills/antt/SKILL.md`) and live checker output.

Resolve `RATTLE_SKILL_DIR` to the absolute directory containing this `SKILL.md`.
Run its gate script from the target crate, project, or repository root.

## First moves

Detect the project contract, host platform, and available checkers before
editing:

```sh
"$RATTLE_SKILL_DIR/scripts/rattle-gates.sh"
```

Inspect what is actually present:

- **Rattle Bazel crate** (`BUILD.bazel` with `rattle_library`/`rattle_binary`,
  `src/lib.rt` or `src/main.rt`): Bazel is the build and verification driver.
  Check for `rattle/build/rattle` before attempting a multi-hour compiler
  bootstrap (`rattle/README.md#building-from-source`).
- **Standalone AnTT project** (`antt-project.json` + `src/Lib.antt`): check
  mounted libraries (`std`, `native`), `"native-extensions"`, and `"axioms"`.
- **AnTT Rust workspace** (`antt/Cargo.toml`, `antt/rust-toolchain.toml`):
  pins a nightly Rust toolchain (`cargo build --release -p antt -p antt-core`);
  do not silently let `rustup` download toolchains without user approval.
- **Lean 4 companion project** (`x86-model/` on Lean `v4.33.1`, or `mathwork`
  on Lean `v4.35.0` with `lakefile.*` / `lean-toolchain`): honor its pinned
  toolchain, `Statements/` trust boundary, and `#print axioms` audit.
- **Host platform matters**: verified Rattle executables target `x86_64-linux`
  (x86-64-v3 + Linux 6.18 model), and AnTT's proved kernel (`antt-core`
  default), cache, and memory watch run on Linux only. On macOS, AnTT builds
  for local exploration only—report missing Linux/checker coverage honestly.

## Working method

Grounded in `mathwork`'s verification discipline, `$rust`'s operational craft,
and `skills/rattle/SKILL.md`:

- **Keep the trusted core small and human-owned.** Treat contracts
  (`requires`/`ensures`/`always`), `specs/`, `lemmas/`, and Lean `Statements/`
  as the specification boundary. Do not weaken a contract, strengthen a
  `requires`, or add `proved = False`, `unproved`, `?`/`--allow-holes`, or
  `axioms` to get a passing build unless explicitly asked.
- **Settle the claim before proving.** For non-trivial code: (1) state what a
  hostile or lazy body could still do under the contract; (2) prototype and
  test against an independent oracle (optionally in a separate `proved = False`
  binary target); (3) prove a plain reference version first; (4) optimize under
  the exact same contract text.
- **Regression-first / break-the-body check.** A weak or vacuous contract
  passes silently (impossible `requires`, pattern-binding trap, saturating
  `ℕ` subtraction, opaque `Cell` equality). After a proof passes, intentionally
  break the function body and confirm the build refuses it; then revert the
  sabotage and re-verify.
- **Run the verified binary.** Rattle's backend theorem allows stack overflow
  and OOM aborts at any call, so a binary that immediately aborts satisfies
  any `ensures`, even `#[total]`. Execute the verdict binary on real inputs to
  confirm progress.
- **Close goals one at a time.** Expect 20+ short `.dev` runs. Never guess
  generated names—copy them from compiler output or probe with `record { zzz = tt }`.
  State missing library facts as `pub` lemmas by induction rather than stalling.
- **Prefer mechanical gates and differential review.** Run `rattle-gates.sh`,
  `bazel build`, `antt check --no-cache`, and `antt-core` over eyeballing. For
  contracts, FFI axioms, or `unsafe` separation-logic specs, have a different
  model or human review the diff.
- **Always tag results with their trust level** (see Trust ladder below).

## Core Rattle & AnTT loop

### Rattle Bazel crate

Layout: `src/{lib,main}.rt`, `specs/Lib.antt`, `proofs/Invariants.antt`,
`proofs/Lib.antt`, optional `lemmas/`, `BUILD.bazel`.

1. Put `#![targets("x86_64-linux")]` at the top of `src/lib.rt` unless you
   want every `usize` goal to hold on 32-bit too.
2. Write `abbrev pub` definitions in `specs/Lib.antt` so contracts can name
   them and tactics can unfold them. Paste the standard import block (see
   [proof-workflow-and-tactics.md](./references/proof-workflow-and-tactics.md))
   into every `.antt` file—AnTT imports nothing implicitly.
3. Put loop invariants and termination measures (`loop-i-measure`, `f-size`)
   in `proofs/Invariants.antt`, and `pub ruleset default_tactic = (auto, ...)`
   in `proofs/Lib.antt`.
4. Iterate with incremental checking:
   ```sh
   bazel run //PACKAGE:NAME.dev -- --only PREFIX
   # For long output, filter first:
   bazel run //PACKAGE:NAME.dev 2>&1 | grep -E '^error|^    goal'
   ```
5. Give every loop its invariant first. For each remaining open goal, check
   whether it follows from the printed facts: if not, strengthen an invariant
   or callee `ensures` (callers never see bodies); if so, add a `pub` induction
   lemma to `default_tactic` or answer that single `f-GOAL` in `proofs/Lib.antt`.
6. Finish with `bazel build //PACKAGE:NAME`. `.dev` gives **no verdict** and
   skips `#[test]` functions (which `bazel build` proves under `#![total]`).

### Standalone AnTT project

```sh
antt check --allow-holes src/Foo.antt   # iterate on one file
antt info src/Foo.antt:12:7             # goal at hole / type / definition
antt type src/Foo.antt std.List.map     # inspect type
antt nf src/Foo.antt NAME               # evaluate closed definition
antt check src                          # full project check (exit 0 = clean)
```

Exit codes: `0` accepted, `1` refused, `2` bad invocation, `3` `ResourceLimit`
(50,000,000 steps per declaration; fixable without blaming the theorem). Fix
`Parse`/`Layout` errors first—they void the entire file.

### Essential mental-model shifts

- **Rattle vs Rust**: Types and generics are **linear by default** (`#[derive(Drop)]`,
  `T: Drop`, `Box<dyn S + Drop>`). `+`, `-`, `*`, `/`, `[i]`, `as`, and floats
  create **proof goals** with zero runtime checks. Panics abort (`SIGILL`, no
  unwind); stack overflow aborts (`SIGTRAP`). Use `#![dialect(Rust)]` or `.rs`
  for Rust-like panicking checks (memory safety only).
- **AnTT vs Lean 4**: Predicative Cartesian cubical type theory (`≡` paths,
  no `Prop`, no cumulativity). **Definitions are shut by default**, even in
  their own file—write `unfolding f` under a signature or mark specs `abbrev pub`.
  **Tactics are terms** (`omega`, `grind`, `grind_qf`, `simp (a, b)`, `rw p t`),
  not `by` scripts, and no tactic does induction.

## Trust ladder & validation gates

Always report which rung a claim actually reached:

| Level | Meaning | Minimum evidence |
|---|---|---|
| `unproved` | Built with `proved = False`, `unproved`, `rattle_join`, `--allow-holes`, or static/unexecuted inspection | Zero safety/correctness guarantee; even safe Rattle can corrupt memory |
| `local-check` | Executed local compiler/test/tool check (`cargo check`, `NAME.dev`, single-file `antt check FILE`, `devloop.sh` tools, or `lake build` without axiom audit) | Local diagnostic only; not a proof verdict |
| `fast-kernel` | `bazel build` or warm `antt check src` (`kernels/judge`) | Trusts cache + elaborator + frontend; library builds still need whole-program verdict |
| `fresh-cache-fast` | `antt check --no-cache src` (or empty `ANTT_CACHE_DIR` with no `--interfaces`/`--recheck-links`) + `antt print --standalone` | Eliminates stale-cache holes; still trusts `kernels/judge` + elaborator |
| `verified-kernel-aeneas` | Linux fresh `ANTT_CACHE_DIR` populated by `antt check src` (no `--no-cache`, no `--interfaces`) then rechecked by `antt-core --kernel proved\|both --show NAME "$FRESH"` + `NAME.verdict.axioms` audit + run verdict binary | Second-kernel check (not fully independent per `antt/docs/core-checker.md`; Lean soundness proof for `kernels/proved`'s own rules is unpublished, axiom-free) |
| `lean-checked` | `lake build` + `#print axioms` (standard 3 only: `propext`, `Classical.choice`, `Quot.sound`) + optional `lake comparator` / `nanoda` | Applies to Lean 4 artifacts (`openrattle/lean/`, `x86-model/`, `mathwork/`), not Rattle `.rt` binaries |

Run the skill's non-mutating hygiene & toolchain preflight script before
claiming work is done:

```sh
"$RATTLE_SKILL_DIR/scripts/rattle-gates.sh" [PATH]          # human log + summary line
"$RATTLE_SKILL_DIR/scripts/rattle-gates.sh" [PATH] --json   # structured JSON report
"$RATTLE_SKILL_DIR/scripts/rattle-gates.sh" [PATH] --run    # also invoke available local checkers
```

It emits a single parseable line—`summary: kind=... host=... files=... hygiene=... errors=... warnings=... axioms=... tools=... live=... trust=... exit=...`—and checks:

- Project kind (`rattle-bazel`, `antt-project`, `antt-workspace`, `lean-companion`, `rust-driver`).
- Forbidden proof escapes across `.rt`, `.antt`, `BUILD.bazel`, `antt-project.json`,
  and `.lean`: `proved = False`, `unproved`, `rattle_join`, `--define checked=take`,
  AnTT `?` holes / `{! !}` probes / undeclared `axiom`, unapproved `antt-project.json`
  axioms, Lean `sorry`/`admit`/`native_decide`/`+native`/`bv_decide`/`opaque`/`@[extern]`/`implemented_by`/`unsafe`/`maxHeartbeats 0`,
  plus suspicious `.rt` contract pattern-binding traps (`Some LIMIT`, `Some 1u8`) and FFI `extern` blocks.
- Available toolchains (`bazel`, `antt`, `antt-core`, `rattle`, `lake`, `cargo`)
  without downloading toolchains or faking a pass when a checker binary is absent
  (`--run` exits `6` if a required checker is missing).

## Open references as needed

- [references/rattle-vs-rust.md](./references/rattle-vs-rust.md) — linear-by-default
  types, no-unwind aborts, arithmetic/float/index proof obligations, Swift-style
  optional monomorphization, 2-word unsized pointers, `Mutex<T, Leveled>`,
  built-in `&pin mut`, `#[dialect(Rust)]`, `unsafe` separation logic, FFI axioms,
  and Bazel vs Cargo gates.
- [references/antt-vs-lean4.md](./references/antt-vs-lean4.md) — Cartesian cubical
  type theory vs Lean 4 CIC, controlled unfolding (Gratzer et al.), bidirectional
  tactic terms vs `by` scripts, `Prim.Native.Nat` vs `std.Nat`, escape-hatch &
  second-kernel mapping, and Lean 4 vs AnTT A/B experiment protocol.
- [references/proof-workflow-and-tactics.md](./references/proof-workflow-and-tactics.md)
  — crate layout, standard import prelude, value mappings, invariants/measures,
  goal-answering idioms, ruleset catalog, and `ResourceLimit` triage.
- [references/trust-and-kernel-gates.md](./references/trust-and-kernel-gates.md)
  — full threat model, fresh-cache + `antt-core` commands, contract-review traps,
  unlinked-library/stale-cache holes, and FFI axiom audits.
- Upstream repo references (read only when needed):
  `skills/rattle/references/errors.md` (40+ exact error fixes),
  `skills/rattle/references/large.md` (scaling & O3/float/asm workflow),
  `skills/rattle/references/lemmas.md` (`native.List`, `Elements`, `Bits`, `Floats`).

## High-value diagnostics

- **`does not unfold here` / open `returns` on a simple spec**: add `unfolding f`
  under the signature (or make the spec `abbrev pub`). If `"cannot be unfolded
  here"`, import `f` from its defining module instead of a re-exporting `specs/Lib.antt`.
- **`a value that can't be dropped is lost here`**: Rattle types/generics/closures/`dyn`
  are linear. Add `#[derive(Drop)]`, `T: Drop`, `+ Drop + Unconditional`, or
  `Box<dyn S + Drop>`.
- **`expected ℕ, found std.Nat.ℕ` / `expected ℕ, found ℤ`**: mixed native vs
  unary `Nat` or signed vs unsigned. Import `ℕ`, `length`, `take`, `drop` from
  `RattleGenerated.Prelude` / `native.List`, and use `<ℤ`/`+ℤ`/`pos k` for signed.
- **`RefValue (List ℕ) (found)`**: `&T` needs `.now` in clauses and invariants
  (but **no** `.now` in termination measures!).
- **`is for whatever some types hide`**: hidden-type instance binder (`String`,
  `HashMap`). Paste the listed import and place `⦃h : ...-Hidden {𝓁}⦄` before
  generics in `proofs/Lib.antt` (not `Invariants.antt` unless requested).
- **`list a lemma about the terms that it did not look into — grind found no proof`**:
  `grind` does no induction (or the code/invariant is wrong). Prove a `pub`
  recursive lemma above `default_tactic` and add it to the ruleset.
- **`omega: the goal does not follow` on `for i in a..b` or `i + 1` vs `suc i`**:
  range steps wrap modulo `address_space target`—use `grind_qf` instead of
  `omega`. Join `i + 1` and `suc i` with `grind` or `ap f omega`.
- **`ResourceLimit` (exit 3)**: 50M step limit per declaration (cannot raise in
  Rattle). Fill unsolved `?N`, split into typed `let` steps with `grind_qf only (...)`,
  shorten `unfolding`, or `return` inside arms of large `match`es.
- **`this impl owes PartialEq's laws`**: define `abbrev pub impl-PartialEq-for-A-eq`
  in `specs/Impls.antt` and prove `cmp.IsPartialEquivalence` in `proofs/Impls.antt`.
- **Green build on wrong code**: suspect pattern-binding (`Some LIMIT`),
  impossible `requires`, saturating `ℕ` `-`, or opaque `Cell`/`Mutex` equality.

## Gotchas

- **Pattern names bind variables silently.** In clauses and `specs/`, `Some LIMIT`,
  `Some Color::Red` (on `Option<&Color>`), `Some 1u8`, `Some -1`, `Some 'a'`,
  `x∷[]` (missing spaces), and `refl` in a pattern all bind fresh variables and
  match everything. Write `result ≡ Some types.LIMIT`.
- **Arithmetic & spaces in AnTT**: spaces are mandatory around operators and
  inside list brackets (`[ 1, 2 ]`, `a + b`); `a - b` on `ℕ` saturates at `0`;
  `n / 0` is `0`; `--` starts a comment (but NOT after a tab or NBSP!).
- **Unlinked libraries can hide unproved code.** A `rattle_library` may contain
  `unproved` modules or bad `static` models; only trust contracts through a
  verified whole-program `rattle_binary` verdict (or `main-guarantee` `refl` check).
- **Stale caches and mid-build edits are known soundness holes.** Never edit
  files during verification. For any verdict of record, check into a fresh
  empty absolute `ANTT_CACHE_DIR` (never a source directory—AnTT deletes inside
  it!) or pass `--no-cache`, and recheck with `antt-core`.
- **Equality sees nothing inside interior-mutability cells.** `Cell`, `RefCell`,
  `Mutex`, `RwLock`, `Atomic*`, `Weak`, and `MaybeUninit` `None` carry no value
  in plain equality (`result ≡ a` can hold when returning a different `Cell`).
- **`println!` requires `#[unconfined]`**, which forbids `#[total]` and
  `ensures` on `main`. Put contracts on a called function, or model IO explicitly
  (copy `rattle/tests/programs/cat`).
- **Every FFI import is an axiom.** One false foreign contract voids memory
  safety and every theorem; audit `NAME.verdict.axioms` after every clean build.
