# RFC 04: Proving Liveness & Constant-Time / Side-Channel Resistance

> **Upstream open question (`README.md`):** *"We can prove termination but can't show liveness or security properties around timing or side channels."*

## 1. Current State in the Codebase

Rattle's existing termination and concurrency machinery is already unusually sophisticated, yet stops short of both **general liveness** (progress of non-terminating / reactive systems) and **constant-time / timing-channel security**:

### A. What exists for termination & deadlock freedom
- **Obligations & credits (`rattle/logic/triples/`, `rattle/logic/descriptions/src/Mode.antt`, `rattle/library/os/`, `rattle/library/std/src/sync/promise.rt`):**
  - Follows Jacobs (ECOOP 2015), Leino et al. (ESOP 2010), and Reinhard et al. (CAV 2021) (*Ghost Signals*).
  - Threads carry an *account* of owed wake-up promises (`Obligation`) and shares of `running`. A thread that owes a wake-up (e.g., holds a `Mutex<T, Leveled>`) may only run code with a decreasing measure, ensuring total calls return under fair scheduling (`rattle/logic/semantics/machine/src/Fairness.antt`).
- **Explicit gaps documented in `rattle/logic/README.md` and `rattle/library/std/README.md`:**
  1. **Reactive servers cannot prove liveness:** *"A server is a partial loop round total calls. Nothing says that it has answered its input, that its workers lose no wake-up, or that its partial code never deadlocks."*
  2. **Async futures lack eventual readiness:** *"For an `async fn` [`#[total]`] means that each poll returns, and not that the future finishes... No contract says that a future ever becomes ready."*
  3. **Multi-producer/multi-consumer channels & fairness:** `rattle/logic/contracts/tests/src/Threads/Channel` requires a *pre-bounded* total number of items (all credits drawn up front), single sender/receiver, and fixed thread affinity because *"a futex has one level at a time and an obligation can't change threads."* `os::lock` is total under fair scheduling, *"not first come, first served, and nothing bounds how often a waiter is overtaken."*
  4. **No time bounds:** `rattle/compiler/backend/refinement/DETAILS.md` states *"Nothing bounds time. So `wait` may spin, or time out after any time, even where MIR gave no timeout."*

### B. What exists for constant-time / side-channel resistance
- **Literally nothing yet—by design of the current semantics:**
  - `rattle/docs/THREAT_MODEL.md`: *"We make no claims about time, memory usage or side channels."*
  - `rattle/logic/assembly/README.md`: *"Nothing defines constant time yet."* (Also lacks AES, SHA, and ADX instructions in `logic/assembly`, though `x86-model/x86` models a broad x86-64 ISA.)
  - **Crucial compiler barrier:** `rattle/compiler/backend/refinement/behavior/src/Behavior.antt` observes *only* system calls, exit status, and aborts. It does **not** record instruction-pointer traces (secret-dependent branches), memory-address traces (cache-line access patterns), or variable-latency instruction operands (e.g., `idiv`, `div`).
  - Therefore, the verified O3 optimizer (`rattle/compiler/backend/passes/optimize/` — `propagate`, `pick`, `control`, `inline`, and `codegen/optimizing/`) is **free to introduce secret-dependent branches or table lookups** while still satisfying `IsCompiledFrom`!

## 2. Technical Barriers & TCB / Soundness Checklist

### Liveness Barriers
- **Barrier L1 — Hyperproperties / temporal properties over infinite traces (`□◇`).**
  `rattle/logic/guarantees/src/Guarantee.antt` only expresses safety (`always` over finite prefixes of completed syscalls) and termination (`ends` on fair runs). Reactive liveness ("every request on socket `s` is *eventually* answered") is a `□◇` (always-eventually) property over infinite `ChoiceTree` / `UserMachine` traces that requires **coinductive / transfinite fair-trace reasoning** and **per-thread setback counts** (as `rattle/logic/README.md` notes, today's global finite-setback assumption breaks for a long-running server that retries).
- **Barrier L2 — Transferable obligations across threads and async tasks.**
  Proving an async executor or MPSC queue makes progress requires moving wake-up obligations between threads/tasks (beyond `Promise::spawn`'s one-shot spawn handoff) and bounding poll-to-ready progress in `Future::poll`.

### Constant-Time Barriers
- **Barrier CT1 — Leakage semantics is a 2-safety relational hyperproperty.**
  Constant-time security requires that for any two runs with identical public inputs (`pub_eq`) and arbitrary secret inputs, the **leakage traces** (PC sequence, memory addresses accessed, and variable-time op operands) are identical (`leak(run₁) = leak(run₂)`). Standard single-run refinement (`IsCompiledFrom`) does **not** preserve 2-safety hyperproperties in general (Barthe et al., *Secure Compilation of Constant-Time Programs*) unless refinement is **leakage-preserving** (or the leakage trace is added to observable behavior!).
- **Barrier CT2 — O3 optimizations destroy constant-time code.**
  `rattle/compiler/backend/passes/optimize/README.md` lists `propagate` (branch folding), `pick` (turning indexed loads into branches), and `control` (jump threading)—classic passes that turn branchless arithmetic (`cmov` / bitwise masking) into secret-dependent branches!
- **Barrier CT3 — Microarchitectural leakage beyond architectural CT.**
  `x86-model/x86` (`x86-model/x86/README.md`) models architectural instructions, store buffers, and TLBs, **not** speculative execution (Spectre v1/v2/v4), cache eviction sets, or frequency throttling. Any claim must explicitly state its leakage model (e.g., *architectural program-counter + memory-address + variable-latency-op CT*, cf. Jasmin / CompCert-CT) rather than overclaiming hardware immunity.

## 3. High-Leverage, Community-Feasible Steps (Without Frontier Models)

Attempting to retrofit constant-time preservation onto the entire verified O3 backend immediately is a multi-year effort. Instead, **two surgical, high-leverage entry points** work cleanly today with small teams and available models:

1. **Constant-Time Verification for `asm fn` First! (Huge Leverage, Minimal TCB Delta):**
   - Look at `rattle/logic/assembly/`: an `asm fn` is **never optimized or rewritten by O3**—its exact machine-code instruction list (`machine_code [...]`) is emitted verbatim into the binary and already modeled step-by-step in `logic/assembly/src/{State,Machine}.antt`!
   - Adding a **public/secret taint-and-leakage semantics** to `logic/assembly` (recording `(pc, mem_addr, is_var_time_op)` at every instruction step and proving `LeakageIndependent` of secret arguments) completely bypasses O3 preservation!
   - This immediately unlocks **end-to-end functionally correct + architectural constant-time verified crypto primitives** (Curve25519, ChaCha20, Poly1305, SHA-256, AES-NI once those opcodes are added to `logic/assembly`), matching Jasmin's sweet spot *inside* a general-purpose verified Rust-like language.
2. **`#[constant_time]` Attribute Bypassing Optimizing Passes (CompCert-CT / Baseline-or-CT-Safe Codegen):**
   - For non-assembly Rattle code marked `#[constant_time]`: introduce a secret wrapper `Secret<T>` (with no branch, index, or `div` operations allowed in MIR) and route `#[constant_time]` functions through a **dedicated non-branch-introducing lowering mode** (skipping `pick`, branch-introducing `propagate`, and short-circuit lowering in `rattle/compiler/lower/`), verified by a post-codegen binary leakage checker (like Pitchfork/Binsec-Rel or a symbolic taint check over emitted x86-64 CFG).
3. **Bounded-Progress ("Epoch Liveness") for Reactive Loops & Async Executors:**
   - Before tackling full coinductive `□◇` liveness in `rattle/logic/`, many real servers and async runtimes only need **step-bounded responsiveness**: *"Given a valid request in state `S`, one iteration of `handle_request` is `#[total]` and transitions `S` to a state where a response syscall was emitted."*
   - Formalizing this **request-response contract pattern** as a reusable `rattle/library/std/` + `specs/` pattern (combining `#[total]` handler + `always io` log delta) gives 80% of practical server liveness value using today's compiler!
4. **Extend `logic/assembly` ISA Coverage for Crypto:**
   - Add `adcx`/`adox`/`mulx` (ADX), `aesenc`/`aesdeclast` (AES-NI), and `sha256rnds2` (SHA-NI) to `rattle/logic/assembly/` using the already-tested instruction definitions in `x86-model/x86/lean/X86/Insn/` as ground truth.

## 4. Longer-Horizon Research & Lean 4 vs AnTT Prototyping

- **Lean 4 A/B prototype (`openrattle/lean/`):**
  - **CT Leakage Prototype:** Build a ~250 LOC Lean 4 module (`OpenRattle/Statements/ConstantTime.lean`) defining a small register machine with `Public | Secret` security labels, architectural leakage trace `(pc, addr)`, and non-interference (`CTSafe`). Prove:
    1. A static taint type system implies `CTSafe` (soundness),
    2. A branch-introducing optimization breaks `CTSafe` (explicit counterexample!),
    3. A leakage-preserving compiler pass (`LeakageRefines`) preserves `CTSafe` (2-safety preservation lemma).
  - **Liveness Prototype:** Formalize a fair transition system with **transferable obligations** (generalizing `Promise::spawn`) and a **per-thread setback counter** in pure Lean 4, proving that a bounded-queue MPSC server satisfies `□◇ (sent m → ◇ received m)` under weak fairness—before modifying `rattle/logic/triples/src/Obligations.antt`.
- **Longer-horizon AnTT research:**
  - **Leakage-preserving `IsCompiledFrom` (Rattle-CT):** Add an optional leakage trace to `Behavior.antt` for `#[constant_time]` regions (following Barthe et al. *CompCert-CT* and Jasmin's CT preservation) and prove `codegen/baseline` (then `codegen/quick`) preserves leakage equivalence.
  - **Fair-trace temporal logic over `ChoiceTree` / `UserMachine`:** Extend `rattle/logic/guarantees/src/Guarantee.antt` with a `Liveness` predicate over infinite fair runs (`Eventually`, `LeadsTo`) and upgrade `Future::poll` contracts to carry progress measures (`PollMeasure`) so verified `async` executors can prove eventual completion.

## 5. Falsifiable Milestones

| Milestone | Verification Criterion |
|---|---|
| **M1 (Lean 4 CT + Liveness Prototypes)** | Prove static-taint-implies-CT + leakage-refinement preservation AND transferable-obligation MPSC liveness in `openrattle/lean/` (`lake build` + clean `PrintAxioms.lean`). |
| **M2 (Constant-Time `asm fn`)** | Add architectural leakage predicate (`NoSecretBranch ∧ NoSecretAddr ∧ NoSecretVarTimeOp`) to `rattle/logic/assembly/` and prove functional correctness + CT for one real crypto primitive (e.g., ChaCha20 quarter-round or Curve25519 field multiply). |
| **M3 (Epoch-Liveness Pattern for Servers)** | Publish a verified echo/RPC loop demo under `openrattle/` proving every received frame produces a matching `write`/`sendto` response via a `#[total]` handler + `always io` invariant. |
| **M4 (CT-Safe MIR-to-x86 Subset)** | Implement `Secret<T>` + non-branch-introducing lowering for `#[constant_time]` functions, backed by an automated post-codegen x86-64 taint verifier in CI. |

## 6. Upstream Cross-References

- **RFC 03 ([Resource Bounds](03-resource-bounds.md)):** Time-bounded liveness and stack/heap abort-freedom are tightly coupled—a "live" server that can silently `SIGTRAP` on any call has vacuous liveness.
- **RFC 08 ([Scaling Verification](08-scaling-verification.md)):** Distributed systems verification depends directly on reactive liveness (`LeadsTo` across message passing) and fair scheduling across processes.
- **RFC 07 ([More Targets](07-more-targets.md)):** Constant-time hardware guarantees vary by ISA (e.g., ARM64 `DIT` / Data Independent Timing vs x86 `DOITM`), so CT leakage profiles must be parameterized by `ThisTarget`.
