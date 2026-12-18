# RFC 08: Scaling Verification to Distributed Systems

> **Upstream open question (`README.md`):** *"Rattle currently verifies a single userspace Linux process. How can it scale up to theorems for large distributed systems?"*

## 1. Current State in the Codebase

Rattle's verification story ends cleanly—and explicitly—at a **single Linux process's system-call trace**, yet several building blocks for multi-process and distributed composition already exist in `x86-model/x86-user/` and `rattle/compiler/backend/refinement/`:

1. **What Rattle proves today (`rattle/logic/guarantees/README.md`, `rattle/compiler/backend/refinement/DETAILS.md`):**
   - A verified Rattle binary proves `IsVerified` + `IsCompiledFrom` for a **single process** running in a `World` (`x86-model/x86-user/lean/X86User/Machine/World.lean`).
   - Crucially, `rattle/compiler/backend/refinement/linux/lemmas/AnyWorld.antt` ALREADY lifts `main`'s claim from the unconstrained `outside` world to **any stateful `World` I/O automaton** that obeys `raises_only_sigpipe`, `grants_no_late_thread`, and answers promised calls!
   - `rattle/library/std/src/net/` (`net::dns`, sockets via `sendto`/`recvfrom`/`sendmsg`/`recvmsg`, `poll`) exists, and `rattle/library/std/README.md` notes tests tagged `needs_loopback`.
   - `x86-model/x86-user/` ALREADY supports **multiple processes** in `UserMachine` via `Scope` (`x86-model/x86-user/README.md#several-processes`), though Rattle's `IsCompiledFrom` instantiates `Scope.alone`.
2. **Explicit gaps blocking distributed systems proofs today:**
   - **No network or disk durability model:** `rattle/docs/THREAT_MODEL.md` and `rattle/compiler/backend/refinement/DETAILS.md` emphasize that *"a contract about IO describes a program's system calls rather than what ends up on disk"* or on the wire. Closing a socket may drop written bytes; a failed/unreplied call may have taken partial effect; `fsync` durability across power-loss/crash-recovery is unmodeled.
   - **No multi-node composition theorem:** There is no theorem composing `N` verified Rattle executables (each proved against its local `World`) with a formal **asynchronous network + crash-recovery automaton** into a global distributed invariant (e.g., linearizability, Raft log safety, two-phase commit atomicity).
   - **Weak socket/IO contracts in `std`:** `rattle/library/std/README.md` notes: *"Clocks, `sleep`, sockets, `process::id` and `process::exit` need an unconfined function... Nothing says that `poll` answers for each entry... or that `recvfrom` gives a sender."* Today `always io` is single-threaded session-0 oriented (`rattle/logic/README.md`), making multi-threaded event-loop servers awkward to specify.
   - **No `Command` / process spawning:** `rattle/library/std/README.md`: *"There is no `Command`, since the logic doesn't allow its calls."*
   - **Scale limits on proof checking & agent harnesses (Issue #31):** `rattle/docs/GUIDE.md` notes *"Very large functions and crates can also exceed AnTT's step limit"*, and `antt/docs/overview.md` warns about long `do` chains and `let` blocks hitting step/memory limits. Large distributed systems (10k–100k LOC across protocol, storage, RPC, and consensus crates) require strict modular decomposition so proofs stay small and checkable by non-frontier models.

## 2. Technical Barriers & TCB / Soundness Checklist

- **Barrier 1 — Composing `N` local `IsCompiledFrom` theorems across an asynchronous network.**
  Each verified Rattle binary gives an open-system guarantee: *"For every `World` I/O automaton matching `W_i`, node `i`'s syscall trace satisfies `Spec_i`."* To prove a distributed system property `GlobalInv`, we must construct a **distributed environment automaton** `NetEnv(N)` (packets delayed/duplicated/reordered/dropped, node crashes & restarts, persistent disk state surviving `fsync`) and prove a **composition theorem**:
  > `∀ i, Node_i refines Spec_i` ∧ `Compose(Spec_1, ..., Spec_N, NetEnv) ⊨ GlobalInv` ⇒ `RealCluster(Bin_1, ..., Bin_N, NetEnv) ⊨ GlobalInv`.
  The key soundness check: `NetEnv` must accurately project onto each node's `AnyWorld` assumptions (`raises_only_sigpipe`, valid syscall replies, no shared-memory backdoors).
- **Barrier 2 — Crash-recovery & storage durability semantics (Power-fail POSIX).**
  Real distributed systems (Raft, Paxos, replicated KV stores) rely on WAL + `fsync` + atomic `rename` surviving crashes (`SIGKILL` / power loss). `rattle/compiler/backend/refinement/DETAILS.md` already proves `always io` holds up to `SIGKILL`! What is missing is a **crash-consistent filesystem automaton** mapping a node's `openat`/`pwrite64`/`fsync`/`renameat` trace (before `SIGKILL`) to the set of possible on-disk states observed after restart.
- **Barrier 3 — Protocol-level state-space vs implementation-level complexity (IronFleet / Verdi / Grove pattern).**
  Verifying distributed protocols directly against raw byte-level `sendto`/`recvfrom` traces mixes two hard problems: (a) distributed consensus invariants (inductive invariants over message bags and quorums) and (b) systems-level parsing, framing, concurrency, and memory safety. Without a clean **abstraction boundary** (pure state-machine protocol spec ↔ verified Rattle byte-level codec/event-loop implementation), proof complexity explodes beyond what smaller/open models can handle!
- **Barrier 4 — Liveness under partial synchrony.**
  Safety (e.g., Raft election safety / log matching) only needs finite-prefix `always io` invariants—already supported by Rattle! Distributed **liveness** (eventual leader election / commit under GST partial synchrony) depends directly on [RFC 04](04-liveness-and-constant-time.md) (reactive liveness + clock/timeout bounds).
- **Barrier 5 — Unverified kernel network stack & hardware assumptions.**
  Just as `x86-user/docs/CLAIM.md` trusts Linux 6.18 for single-process syscalls, a distributed theorem trusts that the physical network + Linux TCP/UDP stacks + disks refine `NetEnv` (e.g., UDP delivers a subset of sent datagrams modulo corruption/duplication; `fsync`'d bytes persist across reboot). These assumptions must be stated in a dedicated `DISTRIBUTED_CLAIM.md` (mirroring `x86-user/docs/CLAIM.md`).

## 3. High-Leverage, Community-Feasible Steps (Without Frontier Models)

The classic **IronFleet / Verdi / Perennial** layered architecture fits Rattle **like a glove**, and lets open-source contributors + non-frontier models verify real distributed binaries **today** without changing `rattle/compiler/backend/` at all:

1. **Layer 1 — Pure Functional Protocol Core (`#[total]`, Zero IO, Zero FFI):**
   - Write the distributed protocol's step function (`fn step(state: State, event: Event) -> (State, Vec<Action>)`) as a **pure, `#[total]` Rattle crate** with zero syscalls!
   - Prove the **global distributed safety invariant** (e.g., Raft Log Matching, Primary-Backup Linearizability, 2PC Atomicity) over an abstract network bag of `Event`/`Action` values—either in AnTT (`specs/` + `lemmas/`) OR prototyped first in Lean 4 (`openrattle/lean/`)!
   - *Why community-feasible:* Pure functional state transitions avoid separation logic, raw pointers, and concurrency entirely; even smaller models can discharge algebraic invariants over pure data types (connecting to Issue #31 agent proof harnesses).
2. **Layer 2 — Verified Wire Codec & Crash-Safe WAL Shell (Rattle `always io`):**
   - Wrap the pure protocol core in a small, verified Rattle IO shell (`main` with `always io`) that:
     - decodes incoming UDP/TCP bytes via a verified parser (`#[total]`, zero panics),
     - appends to a WAL via `fsync`/`write`,
     - calls `step(state, event)`,
     - sends encoded `Action` packets via `sendto`/`write`.
   - Upgrade `rattle/library/std/src/net/` socket contracts (`sendto`, `recvfrom`, `poll`, `fsync`) so they can be called under an `always io` claim instead of requiring `#[unconfined]` (`rattle/library/std/README.md`).
3. **Layer 3 — Single-File Compositional `Cluster` Theorem over `AnyWorld.antt`:**
   - Write a reusable AnTT library (`openrattle/distributed/` or `rattle_logic`) defining:
     - `AsyncNetwork` (lossy, duplicating, reordering UDP automaton),
     - `CrashableDisk` (POSIX `write` + `fsync` crash model),
     - `ClusterCompose`: takes `N` proofs of `AnyWorld`-instantiated `IsCompiledFrom` binaries and lifts their per-node `always io` trace invariants into a global cluster safety invariant!
   - *Crucial win:* Because `rattle/compiler/backend/refinement/linux/lemmas/AnyWorld.antt` **already exists**, Layer 3 requires **zero compiler or backend proof changes**!
4. **Layer 4 — Modular Proof Harness & Benchmark Suite (Issue #31):**
   - Decompose distributed verification into small, checkable crates (`wire-codec`, `wal`, `protocol-core`, `node-bin`) so every crate checks well within AnTT's step/memory limits and can be verified iteratively by open-model agent harnesses.

## 4. Longer-Horizon Research & Lean 4 vs AnTT Prototyping

- **Lean 4 A/B prototype (`openrattle/lean/`):**
  - Build a clean ~300 LOC Lean 4 model (`OpenRattle/Statements/DistributedComposition.lean`) defining:
    - `NodeSpec` (I/O automaton matching `AnyWorld`'s trace interface),
    - `AsyncNet` (lossy/reordering network + crash/restart + `fsync` disk),
    - `ClusterRun` (interleaved execution of `N` nodes + `AsyncNet`),
    - **Master Composition Theorem:** If every node binary refines its local `NodeSpec` under `AsyncNet`'s projected world, and the abstract product `∏ NodeSpec_i ∥ AsyncNet` preserves `GlobalSafety`, then the real cluster preserves `GlobalSafety`!
  - Test the exact composition on a 2-node verified **Primary-Backup Key-Value Store** or **2-Phase Commit** in Lean 4 first, then port the composition library to AnTT atop `AnyWorld.antt`!
- **Longer-horizon research:**
  - **Multi-process `Scope` verification on a single host:** Connect `x86-model/x86-user`'s multi-process `Scope` (`fork`/`execve`/pipes/shared memory) to Rattle, enabling verified privilege-separated multi-process architectures (e.g., OpenSSH/nginx-style sandboxed workers, plus sandboxed FFI from [RFC 05](05-verified-ffi.md)).
  - **Distributed liveness & Byzantine fault tolerance (BFT):** Combine [RFC 04](04-liveness-and-constant-time.md) fair-trace liveness + real-time clock assumptions (`Instant::try_now` / `NeverGoesBack` in `library/std/README.md`) with cryptographic signature assumptions (using `Collide`-style explicit hash/signature predicates from `rattle/docs/REFERENCE.md`) to verify PBFT/HotStuff-style BFT protocols down to x86-64 executables.

## 5. Falsifiable Milestones

| Milestone | Verification Criterion |
|---|---|
| **M1 (Lean 4 Cluster Composition Theorem)** | Formalize `NodeSpec` + `AsyncNet` + `CrashableDisk` + `ClusterCompose` in `openrattle/lean/` and prove safety of a 2-node Primary-Backup protocol (`lake build` + clean `PrintAxioms.lean`). |
| **M2 (Logged Socket & `fsync` Contracts in `std`)** | Extend `library/std/src/net/` and `library/std/src/fs/` so UDP `sendto`/`recvfrom` and `fsync` work under `always io` claims (no `#[unconfined]` escape hatch). |
| **M3 (First End-to-End Verified Multi-Node Rattle Demo)** | Build and verify a real 2-node Rattle UDP Key-Value store (or Ping-Pong / 2PC) where each node produces an `IsCompiledFrom` executable verdict and `ClusterCompose` (in AnTT over `AnyWorld.antt`) proves global linearizability across crashes and packet drops! |
| **M4 (Verified Raft Core + Executable Node)** | Verify a minimal Raft consensus core (Election Safety + Log Matching) in pure Rattle, wired into an `IsCompiledFrom` executable node, benchmarked with open-model agent harnesses (Issue #31). |

## 6. Upstream Cross-References

- **Issue #31 (Agent proof harnesses):** Distributed systems are the acid test for modular agent proof harnesses—breaking a protocol into small pure-functional crates + verified wire codecs makes proof synthesis tractable for non-frontier models.
- **RFC 04 ([Liveness & Constant-Time](04-liveness-and-constant-time.md)):** Required to move from distributed *safety* (feasible now via `always io`) to distributed *liveness* (eventual commit / view change).
- **RFC 05 ([Verified FFI](05-verified-ffi.md)):** Multi-process composition directly enables verified privilege-separated IPC around unverified C/Rust libraries.
