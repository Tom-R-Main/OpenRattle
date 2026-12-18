# Rattle vs Rust

Rattle borrows Rust's surface syntax, ownership/borrowing model (Polonius-style
path-sensitive borrow checking), MIR architecture, and standard-library shape,
but replaces Rust's implicit runtime semantics with **proof-carrying obligations**
and **linear types**. Coming from `$rust`, relying on Rust muscle memory causes
most first-week proof and type errors.

## At-a-glance comparison

| Dimension | Rust (stable / edition 2024) | Plain Rattle (`.rt`) | Rattle Rust dialect (`#![dialect(Rust)]` / `.rs`) |
|---|---|---|---|
| Type substructurality | Affine by default (implicit drop) | **Linear by default** (`#[derive(Drop)]`, `T: Drop` required to drop) | Affine by default (`implicit_drop` sugar) |
| Overflow / OOB / div-by-0 / shift | Panic (debug) or wrap (release); OOB/div-0 panic | **Proof obligations**; zero runtime check | Runtime check + abort (`checked_operations`) |
| Numeric casts (`as`) | Truncate / saturate | **Proof obligation** that value fits target type | Truncate / saturate (`lossy_casts`) |
| `f32` / `f64` NaN | Allowed everywhere | Arithmetic & `sqrt` prove **non-NaN** (`MaybeNan<f64>` opts in) | NaN allowed |
| Panics & stack overflow | Unwind (default) or abort; stack overflow aborts | **No unwind**: panic = `SIGILL` (no destructors), stack overflow = `SIGTRAP` | Same (`SIGILL` / `SIGTRAP`), but `panic!`/`assert!` print to stderr |
| Generics compilation | Always monomorphized | **Optional monomorphization** (Swift-style runtime layout + specialization); verified once | Same |
| Unsized types (`str`, `[T]`, `dyn T`) | DSTs with `?Sized` bounds | **Not types**; `&[T]`, `&str`, `Box<dyn T>` are 2-word library structs | Sugar (`unsized_syntax`), still not real DSTs |
| Traits & comparisons | Unverified traits; orphan rules; one impl per `(Trait, Type)` | **Lawful** `PartialEq`/`Ord`/`Hash`; **named impls** (`as ByX`); ghost trait members | Loose comparisons (`std::lang::rust::LooseOrd`, etc.) |
| `Mutex` & concurrency | `lock()`/`join()` return `Result`; deadlocks unchecked | `lock()`/`join()` return directly; `Mutex<T, Leveled>` proves deadlock-freedom under `#[total]` | Plain `Mutex` (may deadlock) |
| Pinning | Library `Pin<P>` + `Unpin` | Built-in `&pin mut` and `pin` fields (`Pin<&mut T>` is alias) | Same |
| `unsafe` | `// SAFETY:` comments, Miri, human review | **Proved in separation logic** (Iris/RustBelt/RefinedRust style) | Same (`unsafe` still proved if verified) |
| FFI (`extern`) | `unsafe extern`, ABI + provenance checked by humans/Miri | **Contract becomes an axiom**; verdict downgrades to MIR-only; audited in `NAME.verdict.axioms` | Same |
| Build & gates | Cargo / build driver (`x.py`, `xtask`, `justfile`, `rust-gates.sh`) | Bazel (`rattle_library`/`rattle_binary`, `.dev` vs `bazel build`, `rattle-gates.sh`) | Same |

---

## 1. Linear-by-default types (vs Rust affine-by-default)

In Rust, any value can be silently dropped at scope exit. In plain Rattle, there
are three classes:

- **Linear (default)**: must be consumed exactly once (e.g., passed by value or
  destructured by naming all fields). Letting a linear value go out of scope is
  a compile error (`a value that can't be dropped is lost here`).
- **`Drop` (affine)**: may go out of scope; runs its destructor (if any) and
  then drops each field. A struct with a linear field **cannot** implement `Drop`.
- **`Copy`**: may go out of scope and duplicate freely by `memcpy`; no destructor.

Consequences for everyday code:

- Structs and enums need `#[derive(Drop)]` (or `#[derive(Copy, Drop)]` / manual
  `impl Drop`) to behave like Rust types.
- **Type parameters are linear by default**: generic code that drops a `T`
  needs `T: Drop`.
- **Closures and trait objects are linear too**: write `impl Fn(u8) -> u8 + Drop + Unconditional`
  and `Box<dyn S + Drop>`.
- Wildcard discards on linear values fail (`Some(_) => unreachable!()` fails;
  bind `Some(_x) => unreachable!()` or consume it).
- Linearity does **not** guarantee leak-freedom: safe code can still store a
  linear value in a static or an `Rc` cycle.
- Recursive `#[derive(Drop)]` under `#[total]`: recursion through `Box<Self>`
  only needs `T-impl-Drop-drop-size` in `proofs/Invariants.antt`; recursion
  through `Vec<Self>` gets no total derived drop from the tactic—mark the type
  and dropping functions `#[derive(Drop)] #[partial] #[never_panics]`.

## 2. No unwinding: `SIGILL` panics and `SIGTRAP` stack overflow

- There is **no unwinding** (`catch_unwind` does not exist). A panic terminates
  the process with `SIGILL` without running any destructors.
- Standard library panics mostly print to stderr, but user `panic!` and
  `assert!` generally only print in `#![dialect(Rust)]`.
- A stack overflow silently kills the process with `SIGTRAP`.
- **Critical verification implication**: Rattle's backend theorem permits a
  stack overflow (or heap/thread OOM) at any call, and stack sizes cannot be
  stated or proved yet (e.g., O3 frames can overflow around recursion depth
  ~100 on some short programs; a single 5 MB local array can overflow). A
  program that immediately overflows satisfies any contract—even `#[total]`.
  Always execute the verified binary on representative inputs.

## 3. Proof obligations vs runtime checks

In plain Rattle, operators perform **no runtime checks**; instead they emit
proof goals that must be discharged before the binary builds:

| Operation | Plain Rattle proof obligation | Escape / alternative |
|---|---|---|
| `a + b`, `a - b`, `a * b`, `-a` | No signed/unsigned overflow | `wrapping_add`, etc. |
| `a / b`, `a % b` | `b != 0` and quotient does not overflow (`MIN / -1`) | Check divisor / range |
| `a << n`, `a >> n` | `0 <= n < bit_width(a)` | Mask shift amount |
| `a[i]` | `i < a.len()` | `get(i)` |
| `&a[i..j]` | `i <= j <= a.len()` (plus UTF-8 char boundaries for `&str`) | `.get(i..j)` |
| `n as u8` (etc.) | Exact value fits target type (`usize` may be 32-bit unless `#![targets("x86_64-linux")]`) | Narrowing helper / `#[targets(...)]` |
| `f32`/`f64` `+ - * /` and `sqrt` | Result is not NaN | `std::num::MaybeNan<f64>` (note: `mul_add`/`hypot` still allow NaN) |

- **`Simd<T, N>`** (`N` power of two up to 64): operators need **no** proofs—
  integer lanes wrap, float lanes may become NaN, and integer division panics
  on a zero divisor. Contracts see `Simd` as a `List` of lanes.
- **Unproved builds are unsafe**: under `proved = False` or `rattle build --unproved`,
  plain Rattle still inserts **no** bounds or overflow checks, AND the prover is
  skipped—so even safe Rattle code can corrupt memory (for example, lifetime
  soundness holes in closures/`impl Trait` that only the prover rejects).

## 4. Optional monomorphization & runtime layout limits

- Unlike Rust, which monomorphizes every generic function per concrete type
  argument, Rattle can compile a generic function **once** (Swift-style witness
  tables passing sizes and methods at runtime) and specialize selectively for
  speed. Either way, **verification runs once** generically for all types
  meeting the bounds.
- Because generic types may be laid out at runtime, a type that is too large,
  self-containing, or nested beyond the depth limit (default `128`, tunable via
  `--//bazel:max_type_depth`) can compile and then **abort at runtime**, even
  in a verified program.

## 5. Every type has a size (no real DSTs)

- `str`, `[T]`, and `dyn Trait` are **not types** in plain Rattle.
- `&str`, `&[T]`, and `Box<dyn Trait>` are **two-word library structs**.
- Generic code only accepts them if explicitly written for those pointer types
  (or via dialect `unsized_syntax` sugar, which still has subtle differences:
  e.g., `&P` for `P: ?Sized` is 1 word, and `impl<P: ?Sized> A for Box<P>` does
  NOT cover `Box<dyn Trait>` or `Box<[T]>`).
- For verification, `dyn Trait` loses totality (`CallsEnd`) and `dyn` in a
  struct field loses its trait's ghost members—prefer generics (`fn g<B: S>`)
  or an enum of concrete impls.

## 6. Concurrency, locks, and built-in pinning

- **Locks**: Plain `Mutex<T>` needs no proofs but may deadlock. `Mutex<T, Leveled>`
  assigns numeric levels and requires proving locks are acquired strictly
  high-to-low and every guard is released. Deadlock freedom is proved only when
  `main` is `#[total]` (which precludes IO).
- **Ergonomics**: `lock()` and `join()` do not return poisoning/panic `Result`s—
  no `.unwrap()` needed. Dropping a `JoinHandle` detaches the thread. `Relaxed`
  atomics behave like acquire/release in the memory model.
- **Pinning**: First-class language support via `&pin mut T` and `pin` struct
  fields (inspired by withoutboats's Pinned Places). `Pin<&mut T>` and
  `Pin<Box<T>>` are aliases for `&pin mut T` and `PinBox<T>`.
- **`async`**: `async` blocks accept the same contract clauses as `async fn`;
  `async` closures cannot yet carry clauses or lend captures.

## 7. Traits, laws, named impls, and closures

- **Impls cannot add contract clauses**: put `ghost` members, `requires`, and
  `ensures` on the `trait`, and supply the `ghost` definitions in the `impl`.
- **Lawful traits**: Handwritten `PartialEq`, `Eq`, `PartialOrd`, `Ord`, and
  `Hash` impls in plain Rattle must prove their algebraic laws (`specs/Impls.antt`
  and `proofs/Impls.antt`).
- **Named impls**: Multiple impls of a trait for the same type are allowed via
  `impl Ord for Point as ByX`.
- **Closure contracts**: Every `Fn`/`FnMut`/`FnOnce` carries a precondition;
  callers must prove `pre self.now arguments` unless the bound includes
  `std::marker::Unconditional`. Avoid closures capturing `&mut` and iterator
  chains (`.filter(..).count()`) when functional specs are needed—use `for`
  loops and `&mut` directly.
- **`Clone`**: A handwritten `Clone` promises nothing about equality unless
  you set `ghost is_clone = { λ a b. b ≡ a };` and require `IsEquality T-Clone.is_clone`
  (or `ExactClone`) in generic callers.

## 8. `#[dialect(Rust)]` and `.rs` interop

Use `#![dialect(Rust)]` (in `.rt`) or a `.rs` file to port existing Rust code
quickly or write code that only needs memory safety:

- Enables: `implicit_drop`, `implicit_unconditional`, `checked_operations`,
  `lossy_casts`, `loose_comparisons` (`std::lang::rust::LooseOrd` etc.),
  `unsized_syntax`, `private_in_interfaces`, `resetting_patterns`, and (on a
  `.rs` crate root) `unconfined_by_default`.
- **Limitations of `.rs`**: cannot contain contracts, `ghost`, or `#[total]`
  (rename to `.rt` + `#![dialect(Rust)]` to add contracts). A `.rs` file covers
  only itself; `.rt` submodules revert to plain Rattle.
- **Editions**: `.rs` defaults to Rust 2024 drop-order rules (`crate_edition`
  adjusts temporary drop order for 2015/2018/2021—important for lock guards!).
  Do not assume full rustc edition compatibility; method lookup follows Rattle's
  types and library first (`Trait::method(&x)` disambiguates).
- **Guarantee**: dialect code gets a verified memory-safety verdict (no UB),
  **not** panic-freedom, termination, or functional correctness. Plain Rattle
  and dialect modules can freely call each other.

## 9. `unsafe` and FFI

- **Rust `unsafe`**: guarded by human-written `// SAFETY:` comments, code
  review, and dynamic checks (Miri, sanitizers).
- **Rattle `unsafe`**: marks places where the borrow checker is insufficient;
  safety is **mechanically proved by hand** in Rattle's Iris/RustBelt-based
  separation logic (`rattle/docs/BY_HAND.md`). Prefer safe indices,
  `split_at_mut`, `Simd`, `std::slot::Slot`/`Slots`, or std collections before
  dropping to raw pointers.
- **FFI (`extern`)**: unlike Rust (where FFI is just `unsafe extern`), in
  Rattle **every foreign function's contract becomes an axiom** in the logic,
  and the verdict downgrades to **MIR-only** (no verified executable-bytes
  theorem; linker, libc, shims, and foreign code enter the trusted base).
  - Even a clause-free `safe` import assumes safety for all inputs, valid
    return values, no exit (unless `#[unconfined]`), and **no pointer writes**
    (a raw-pointer import like `memset` needs a starred `requires*` clause, or
    a `&mut` parameter, so callers don't falsely preserve old pointee values!).
  - Struct layouts behind raw pointers / `NonNull` are **not** checked against C.
  - A binary that foreign code calls into requires `proved = False`.
  - Always audit `NAME.verdict.axioms` after an up-to-date build.

## 10. Validation gates: Cargo/driver vs Bazel/Rattle

| Aspect | Rust (`$rust` skill) | Rattle (`$rattle` skill) |
|---|---|---|
| Authoritative driver | Repo driver (`x.py`, `xtask`, `justfile`) > Cargo (`rust-gates.sh`) | Bazel (`bazel build //PKG:NAME`), with `rattle-gates.sh` for hygiene + preflight |
| Fast iteration | `cargo check` / `cargo test -p pkg` | `bazel run //PKG:NAME.dev -- --only PREFIX` (no verdict, skips tests) |
| Release / perf | `cargo build --release` | `o3 = True`, `whole_program = True` in `rattle_binary` (check O3 notes & disassembly) |
| Missing toolchain policy | Disable rustup auto-install; report MSRV gap honestly | Never fake pass if `bazel`/`rattle`/`antt`/`antt-core` is absent; report exact trust level |
| Unsupported Rust features | — | No `static mut`, `union`, `repr(packed)`, `repr(C)` enums, `asm!` (use verified `asm fn`), `core::arch`, `include_bytes!`, proc macros, `build.rs`, or Cargo registry |
