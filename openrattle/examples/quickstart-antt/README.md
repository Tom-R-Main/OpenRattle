# OpenRattle Quickstart (`quickstart-antt`)

A small, self-contained AnTT project that verifies in under a second with zero axioms and zero holes. Every pattern here maps directly to how Rattle `specs/` and `proofs/` files work.

## What `src/Lib.antt` demonstrates

1. **Specification helpers (`abbrev pub`):** `larger` and `clamp` unfold automatically inside Rattle contracts and tactics.
2. **Bidirectional term tactics:** `larger_bounds`, `larger_comm`, and `clamp_in_bounds` proved by `grind` (not `by` tactic scripts).
3. **Controlled unfolding:** `double` stays opaque until explicitly opened with `unfolding double` (`double_three` by `refl`, `double_mono` by `omega`).
4. **Induction by structural recursion:** `below_append` proves list-filter distributivity by passing the recursive call into `grind`.
5. **Record invariants (like Rattle ghost fields):** `BoundedCounter` enforces `value ≤ limit` across `mk_counter`, precondition-checked `inc_checked`, and dependent runtime branching `inc_saturating` using `dec_lt`.
6. **Path algebra:** `double_congr` uses `ap` and `inc_saturating_stays_bounded` uses `subst` on cubical paths (`≡`).

## Run it

From the repository root, run the all-in-one setup script (builds `antt` on first run into `~/.cache/openrattle/antt-target`, then checks this project):

```sh
./scripts/quickstart.sh
```

Or invoke `antt` directly once built:

```sh
ANTT="${XDG_CACHE_HOME:-$HOME/.cache}/openrattle/antt-target/debug/antt"
cd openrattle/examples/quickstart-antt

# Full cold check (exit 0 means 0 errors and 0 holes)
"$ANTT" check --no-cache src

# Inspect a theorem's type
"$ANTT" type src/Lib.antt clamp_in_bounds

# Evaluate a closed term
"$ANTT" nf src/Lib.antt double_three

# Check formatting
"$ANTT" fmt --check src/Lib.antt
```

## Try the interactive proof loop (30 seconds)

1. Open `src/Lib.antt` and temporarily replace `grind` on `clamp_in_bounds` with a named hole `?step`:
   ```antt
   clamp_in_bounds lo hi x h = ?step
   ```
2. Run:
   ```sh
   "$ANTT" check --allow-holes src/Lib.antt
   ```
   AnTT prints the exact context (`lo`, `hi`, `x`, `h`) and goal (`⊢ lo ≤ clamp lo hi x × clamp lo hi x ≤ hi`).
3. Restore `grind` and re-run `"$ANTT" check --no-cache src` to return to exit `0`.
4. To practice Rattle's break-the-body check, temporarily change `double n = n + n` to `double n = n + 1` and watch `double_three` fail immediately; then revert it.
