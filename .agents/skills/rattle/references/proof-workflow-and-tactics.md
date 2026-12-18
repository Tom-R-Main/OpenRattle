# Rattle & AnTT Proof Workflow, Tactics, and Resource Limits

Operational cheatsheet distilled from `skills/rattle/SKILL.md`,
`skills/antt/SKILL.md`, `rattle/docs/GUIDE.md`, and upstream references
(`skills/rattle/references/{errors.md,large.md,lemmas.md}`).

---

## 1. Crate layout & `BUILD.bazel`

```text
my_crate/
├── BUILD.bazel           # rattle_library / rattle_binary
├── src/
│   └── lib.rt (or main.rt) # Rattle code + requires/ensures/ghost clauses
├── specs/
│   └── Lib.antt          # Spec definitions (`abbrev pub` or `unfoldable pub`)
├── proofs/
│   ├── Invariants.antt   # Loop invariants, measures (`loop-i-measure`), `f-size`, `f-LABEL`
│   ├── Lib.antt          # `default_tactic` ruleset + per-goal answers (`f-GOAL`)
│   └── Impls.antt        # Trait-law proofs (`PartialEq`, `Ord`, etc.)
└── lemmas/               # Optional reusable lemmas importable by other crates
```

Minimal `BUILD.bazel`:

```python
load("@rattle//bazel:rules.bzl", "rattle_library")

rattle_library(
    name = "sift",
    deps = ["@rattle//library/std"],
    # Optional flags:
    # const_eval = True,         # needed for thread_local! or library-calling const/static
    # o3 = True,                 # rattle_binary: verified O3 backend
    # whole_program = True,      # rattle_binary: whole-program optimization
    # axioms = ["Prim.Axiom.lem", "Prim.Axiom.ac"],  # only if explicitly approved
)
```

Start `src/lib.rt` with `#![targets("x86_64-linux")]` so every `usize` goal
does not also have to hold for 32-bit targets.

---

## 2. Standard import prelude for Rattle `.antt` files

AnTT imports **nothing** implicitly (not even `ℕ`, `≡`, `<`, `refl`, or
constructors); `×`, `→`, `⊥`, `¬`, `tt`, and `absurd` are built in. Unused
imports are harmless, so paste this block at the top of `specs/Lib.antt`,
`proofs/Invariants.antt`, and `proofs/Lib.antt` (drop or rename with `as` if a
name clashes):

```antt
from Prim.Native.Nat use suc, zero
from RattleGenerated.Prelude use
    Bool, Err, List, None, Ok, Option, Result, Some, [], bit_and, bit_or, bit_xor, cond, drop, eqb, false,
    inl, inr, leb, length, ltb, max, min, not, pos, refl, take, true, ℕ, ℤ, ⊤, ◌%◌, ◌&&◌, ◌*◌, ◌*ℤ◌, ◌++◌,
    ◌+◌, ◌+ℤ◌, ◌-◌, ◌-ℤ◌, ◌/◌, ◌<◌, ◌<ℤ◌, ◌>◌, ◌^◌, ◌||◌, ◌↔◌, ◌∷◌, ◌≡◌, ◌≢◌, ◌≤◌, ◌≤ℤ◌, ◌≥◌, ◌⊎◌
from Rattle.core.specs.Lemmas.Unsafe.Elements use
    at_back, at_bound, at_front, at_set, at_set_other, at_set_same, at_take, drop_next, has_some,
    swap_permutes, take_next
from native.List use
    elements, get_elem?, get_elem?-eq-get_or, get_elem?-eq-none, get_or, lengths, replicate, set
from std.List use Perm, append-nil, append_assoc, map, reverse
use std.List.Perm
from std.Path use ap, subst, sym, ◌∙◌
```

Proof-file header (required in `proofs/Invariants.antt` and `proofs/Lib.antt`,
and in any `proofs/NAME.antt` that cites a goal):

```antt
from RattleGenerated.Prelude use ThisTarget
mod proofs ⦃this_target : ThisTarget⦄ where   -- `mod invariants` in Invariants.antt
```

In `.rt` clauses, only `RattleGenerated.Prelude`, `specs.NAME`, `types.NAME`,
and names brought in by `ghost { from native.List use get_elem? as item_at };`
are in scope. Re-export submodules from `specs/Lib.antt` using
`pub from Sizes use *` (giving `specs.id`) or `pub use Rattle.CRATE.specs.Sizes as sizes`
(giving `specs.sizes.id`); `pub mod Sizes` alone does **not** expose names to clauses.

---

## 3. How Rattle values appear in clauses and specs

| Rattle code | In AnTT clause / spec |
|---|---|
| `u8`..`u64`, `usize` | `ℕ` (saturating `-`, `n / 0 = 0`) |
| `i8`..`i64`, `isize` | `ℤ` (`x <ℤ pos 100`, `x +ℤ pos 1`, `pos 0 -ℤ pos 5`) |
| `bool` | `Bool` (not a prop: write `b ≡ true` or `result ≡ ltb a 3`) |
| `Vec<T>`, `[T; N]`, `&[T]` | `List T`; indexing yields `get_elem? xs i ≡ Some v`, write yields `set xs i v` |
| `&str`, `String`, `char` | `List ℕ` (UTF-8 bytes; use `bytes "ab"` from `text.TextBytes`), `ℕ` |
| `x: &T` | `x.now` (in clauses & invariants; **plain `now.x` in measures!**) |
| `x: &mut T` | `x.old` (entry / current in invariant) and `x.new` (when borrow ends); in invariants, `now.args.x.old` is function-entry value |
| `Box<T>` | Transparently `T` |
| `(A, B, C)` / `P × Q × R` | Flat tuple with `.0`, `.1`, `.2` |
| `enum E`, `const K` | `types.Variant`, `types.K` (in submodules: `types.m-E.Variant`, `types.m-K`; in specs import `from Rattle.CRATE.types use m-E as E`) |
| `a & b`, `x << k`, `x >> k`, `!x` (`u32`) | `bit_and a b`, `x * 2 ^ k % 2 ^ 32`, `x / 2 ^ k`, `2 ^ 32 - 1 - x` |
| `f64` | `Float` (`RattleIeee.Float`, `le x y ≡ true`, `add binary64 x y`; default tactic knows no float laws) |
| `f(a, b)`, `xs.len()` | `f a b`, `length xs.now` (spaces around every operator!) |

---

## 4. Invariants, measures, and models

Write `proofs/Invariants.antt` definitions as `abbrev pub` (otherwise level
inference fails with `can't infer a level that is written as a blank`):

```antt
abbrev pub find {𝓁} : find-given {𝓁, _}
find = record {
  loop-i = λ now. (j : ℕ) → j < now.i → get_elem? now.items.now j ≢ Some now.key;
  loop-i-measure = λ now. length now.items - now.i;
}
```

Key rules:

- **Loop naming**: defaults to the `for` variable or the first variable in the
  condition (`n > i` makes `loop-n`). Prefer explicit labels (`'scan: while` ->
  field `scan`) so edits don't rename goals.
- **Iteration style**: `for &x in xs` exposes `now.x-iterator` (remaining
  suffix)—easiest to prove against a recursive list spec. Index loops over
  `0..xs.len()` expose `now.i` and `now.i-end`; pair them with `get_elem?`,
  `get_or`, or `take i`.
- **Termination measures**: `while` and `loop` under `#[total]` need
  `loop-i-measure` (`for` usually does not). Total recursive `f` needs
  `abbrev pub f-size`. Remember: measures take `now.xs` / `now.v` **without**
  `.now` or `.old`.
- **Frame preservation**: A loop remembers **only** what its invariant states.
  Restate bounds (`now.low ≤ now.high`), unchanged lengths, and modified
  struct invariants (`now.self.old.lo ≤ now.self.old.hi`).
- **Modeled types (`impl Model`)**: Clauses and invariants see `self` as its
  model `Value`; access concrete fields inside `Invariants.antt` via
  `now.fields_of-self.n`. Method names start with `impl-TYPE-`. A modeled
  type's invariant is only exposed in the body after a field is touched
  (`let _ = &self.n;`, not `let _ = self.n;`).
- **Generic functions**: Take generics first:
  `abbrev pub f {𝓁} : (g : _) → f-given {𝓁, _} g`.

---

## 5. Answering goals & structuring lemmas

- **Generated modules**: `Rattle.CRATE.crate.{needs,given,goals,contracts}` and
  `Rattle.CRATE.types` are compiler-generated (no source files exist). Discover
  exact field/goal names with `record { zzz = tt }` or by importing `f-zzz` or
  referencing `known.zzz`.
- **Answer only open goals**: Define individual `pub f-GOAL {𝓁} : f-GOAL-goal {𝓁}`
  answers rather than filling a full `f-needs` record. Never name a helper
  lemma identically to a function—a `pub` lemma with a function's name counts
  as its answer!
- **Branch splits after `if`/`match` joins**:
  ```antt
  elim known.if-x-y.branch [ inl way ↦ ... | inr way ↦ ... ]
  ```
  (Use `known.match-e.branch` for `match`; arm facts live on `way.STEP.FIELD`.)
- **Case splits on numbers**:
  ```antt
  let cases : (i < k) ⊎ (k ≤ i) = omega in
  elim cases [ inl lt ↦ ... | inr ge ↦ ... ]
  ```
- **Induction**: Tactics never do induction. Prove a `pub` recursive lemma
  *above* `pub ruleset default_tactic = (...)` and add it to the ruleset:
  ```antt
  pub below-append : (limit : ℕ) (xs ys : List ℕ) →
      below limit (xs ++ ys) ≡ below limit xs ++ below limit ys
  below-append _ [] _ = refl
  below-append limit (x ∷ xs) ys = grind (append_assoc, below-append limit xs ys)
  ```
- **Shared facts in bodies**: Insert `prove! { P };` inside a Rattle function
  body to discharge a shared fact once (`known.prove`) for all later goals.
- **Extra proof files**: Put longer lemmas in `proofs/NAME.antt` and expose
  with `pub mod NAME` in `proofs/Lib.antt` (never add `pub mod Invariants`).
  Keep pure mathematical lemmas free of `known`/goals so answers stay 1–2 lines;
  move cross-crate reusable lemmas into `lemmas/`.

---

## 6. Rulesets and lemma lookup

| Domain | Add to `default_tactic` or `grind (...)` | Import from |
|---|---|---|
| Lengths, linear ints, bit bounds | `auto` | `Rattle.core.specs.Lemmas.Auto` |
| `get_or`, `push`/`pop`, slice/`str` `==` | `with_elements`, `with_lists` | `Rattle.core.specs.Lemmas.Auto` |
| Shifts `1 << k` | `with_powers` | `Rattle.core.specs.Lemmas.Auto` |
| `get_or` over `++`/`take`/`drop`/`set` | `elements`, `lengths` | `native.List` |
| `get_elem?` index loops & swaps | `at_front`, `at_back`, `at_take`, `at_set_same`, `at_set_other`, `take_next`, `drop_next`, `swap_permutes` | `Rattle.core.specs.Lemmas.Unsafe.Elements` |
| Individual word bits (`test_bit`), masks | `digit_laws`, `bit_laws` | `native.Bits` |
| Iterator adapters & `collect` | `with_iterators` | `Rattle.alloc.specs.Lemmas.Collecting` |
| `HashMap` lookups | `with_maps` | `Rattle.std.specs.Lemmas.Lookups` |
| SIMD lanes | `lanes` | `Rattle.core.specs.Lemmas.Numbers.Simd` |
| Signed division | `signed` | `Rattle.core.specs.Lemmas.Numbers.Integers.Signed` |

Search existing libraries before proving a lemma (use `rg -L` or `grep -R`
because many files are symlinks):

```sh
# Rattle + AnTT lemmas
grep -RnE -A2 '^ *((abbrev|unfoldable) )?pub [^ ]*WORD' \
  antt/lib/native/src antt/lib/src/List* rattle/library/*/specs rattle/logic/{floats,sep}/src/Proofs

# Rattle std/core function contract
grep -Rn -A6 'fn swap' rattle/library/core/src/slice
```

---

## 7. `ResourceLimit` (exit 3) triage

AnTT enforces a **50,000,000-step limit per declaration** (in Rattle crates,
this limit **cannot be raised**). Hitting it says nothing against mathematical
truth—triage in this order:

1. **Fill unsolved `?N` blanks** if the error message prints one.
2. **Cut `grind` into typed steps with `only`**:
   ```antt
   let step : a ≡ b = grind_qf only (known.push.ensures.value) in
   grind only (step, ...)
   ```
   Pass arguments explicitly to quantified facts and lemmas.
3. **Shrink `unfolding` and avoid `abbrev` on large specs**: switch big specs
   from `abbrev pub` to `unfoldable pub` and prove explicit equation lemmas;
   avoid `refl` computing huge terms (prove equality on variables and rewrite).
4. **Split big proof terms & functions**: factor large goal answers into helper
   lemmas over `needs.f-at-GOAL` (the type of `known`); move long `where`
   helpers to top-level; add `=> return x` inside arms of large `match`es;
   split crates around ~1,000 lines since `bazel build` reproves the whole crate.
5. **Tactic budget**: in standalone AnTT, append `steps N` at the end of a
   tactic call only to **raise** it above default (lowering drops final tries);
   raise `--step-limit N` only when cost legitimately scales with input size.
6. **Don't compute on `subst`/`rw`-transported indexed values**, and never let
   `grind` unfold IEEE float ops (cite `RattleSep.Proofs.Ieee` /
   `RattleFloats.Proofs` lemmas instead).

---

## 8. Upstream references & examples to copy

- `skills/rattle/references/errors.md` — 40+ verbatim error messages and exact fixes.
- `skills/rattle/references/large.md` — 12-step playbook for fast verified programs, O3 notes, float error budgeting, and `asm fn`.
- `skills/rattle/references/lemmas.md` — full signature sheets for `native.List`, `Unsafe.Elements`, `Lists`, `std.List`, `Bits`, and `Floats`.
- Examples: `rattle/examples/{exprc,zlib,ray_tracer}`, `rattle/tests/programs/{cat,set,counter,forks,orders}`, `rattle/tests/programs/by_hand/slots`, `rattle/tests/programs/quadratic/roots`.
