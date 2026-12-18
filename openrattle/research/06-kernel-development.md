# RFC 06: Rattle for High-Assurance Kernel Development

> **Upstream open question (`README.md`):** *"Rattle is ideal for high assurance kernel development but needs a freestanding target, model of the hardware, and assembly stubs that don't conform to the calling convention."*

## 1. Current State in the Codebase

Surprisingly, **much of the foundational infrastructure for verified kernel development ALREADY EXISTS inside this repository**, split across two pieces that have not yet been wired together:

1. **The hardware processor model ALREADY boots real Linux (`x86-model/x86/`):**
   - Unlike `x86-model/x86-user/` (which abstracts the kernel away behind `Linux.kernel`), `x86-model/x86/` (`lean/` and `antt/`) is a full privileged small-step x86-64 machine model covering **Ring 0/3 privilege levels (CPL), page tables & TLB shootdowns, PCID, MSRs, x2APIC interrupt controller, `Delivery` (faults, traps, external interrupts, IPIs, EOI, task switches), `Reset`, and even Intel VMX + AMD SVM hypervisors (`Virt/Vmx/`, `Virt/Svm/`)**!
   - `x86-model/x86-examples/linux/run.sh` boots real Linux on 4 processors from reset to a shell, and `x86-examples/kvm/run.sh` boots a nested guest Linux inside a VM!
   - **What `x86-model/x86/` explicitly lacks (`x86-model/x86/README.md`):** *"Device memory (so also the xAPIC and I/O APIC), memory types [UC/WC/WT/WB/MTRR/PAT], machine checks and system management mode are not modelled."* (DMA-capable devices are partially represented as abstract `devices` with store buffers in `Machine/Memory`, and I/O ports + shared MSRs + interrupt messages live in `platform`.)
2. **MIR's `Target` abstraction ALREADY anticipates freestanding kernels (`rattle/logic/semantics/language/src/Target.antt`):**
   - Look at lines 39–43 of `Target.antt`! The authors explicitly wrote:
     ```antt
     -- What the environment provides. A kernel may have none of these, and still has atomics.
     pub has_system_calls : Bool
     pub has_mapping : Bool
     pub has_threads : Bool
     pub has_thread_locals : Bool
     ```
   - `rattle/logic/README.md` confirms: *"A target may lack mapping, threads, thread locals or system calls, and each rule asks only for the one that it uses."* (One small residual assumption: every compiled function currently requires `page_size` to be a multiple of 4096.)
3. **What is missing on the Rattle compiler/runtime/logic side:**
   - **No freestanding compilation / linking mode:** `rattle/compiler/backend/runtime/` and `rattle/compiler/backend/link/` always emit a Linux ELF userspace executable with `linux/inputs` (`argc`/`argv`/`envp` statics), `sysinfo`/`getrlimit`/`rt_sigaction`/`exit_group` startup, `mmap`-based witness-table reservation (`256 MiB table_space`), and `pwritev2` panic reporting (`rattle/compiler/backend/refinement/DETAILS.md`).
   - **No freestanding `IsCompiledFrom` against `x86-model/x86`:** `rattle/compiler/backend/refinement/linux/specs/Executable.antt` targets `x86-model/x86-user/` (`Linux.kernel`), **not** bare-metal `x86-model/x86/`. And `x86-model/x86-user/README.md` notes: *"It is not the `Step` of `../x86`: no theorem here relates the two."*
   - **No raw/privileged/non-ABI assembly stubs:** `rattle/logic/assembly/README.md` restricts `asm fn` to pure user-mode compute functions obeying the exact SysV calling convention (`rdi..r9`, `rbx/rbp/rsp/r12..r15` callee-saved, 1024-byte red-zone frame, no `push`/`pop`, no privileged instructions, no `iretq`/`sysretq`/`lgdt`/`lidt`/`invlpg`/`wrmsr`/`rdmsr`/`hlt`, no `cli`/`sti`, no touching globals/MMIO, and no signal/interrupt handlers!).
   - **No MMIO / volatile / memory-type semantics in MIR:** `rattle/logic/semantics/language/src/MemoryOp.antt` models regular RAM and atomics (with x86-TSO / RC11-like views), not uncacheable MMIO reads/writes with side effects (e.g., UART/PCIe/xAPIC registers where every read/write is an observable hardware event).
   - **No stack-overflow-freedom proof:** Kernel stacks are tiny (4–16 KiB) with no demand paging; a backend theorem that allows `SIGTRAP` at any call ([RFC 03](03-resource-bounds.md)) is unusable in Ring 0.

## 2. Technical Barriers & TCB / Soundness Checklist

- **Barrier 1 — Eliminating Linux-userspace runtime dependencies (`no_std` + static tables).**
  A kernel cannot call `mmap`, `sysinfo`, `getrlimit`, `clone`, or `exit_group`. Rattle's runtime witness-table allocation (`rattle/compiler/backend/abi/tables/`, 256 MiB virtual reservation) must either be backed by a kernel-supplied static `.bss` arena or eliminated via whole-program static specialization ([RFC 03](03-resource-bounds.md)).
- **Barrier 2 — Bridging MIR to bare-metal `x86-model/x86` (Paging + Privilege + Interrupts).**
  In Ring 0, code modifies `CR3` (page tables), `CR0`/`CR4`, IDT/GDT, MSRs, and kernel stacks. `x86-model/x86`'s `RunsAreEx86` theorem explicitly holds *only* on bytes that no page walk or implicit hardware update writes (`x86-model/x86/README.md`). Proving a kernel requires separating **normal kernel RAM** (where compiled Rattle MIR executes under x86-TSO refinement) from **page-table / MMIO / hardware-owned regions** manipulated via verified privileged transitions!
- **Barrier 3 — Non-ABI assembly stubs (boot, trap/interrupt entry, context switch, `syscall` entry).**
  Interrupt handlers (`ISR`), `syscall` entry (`swapgs` + stack switch), and context switches do *not* obey standard function call/return semantics: they save all volatile registers onto an interrupt frame, switch `%rsp` and `%cr3`, and exit via `iretq`/`sysretq`. They cannot be modeled as `asm fn` pure functions over arguments—they require **machine-state transition specs** directly over `x86-model/x86`'s `State/Regs` and `Delivery`.
- **Barrier 4 — Hardware / MMIO / Device models.**
  `x86-model/x86` currently omits MMIO device memory and memory types (`UC`/`WC`/`WB`, MTRRs/PAT). Any real kernel needs a formal **MMIO & I/O-port bus automaton** (mirroring `x86-user`'s `World` I/O automaton!) for UART, timer (x2APIC timer / HPET), NVMe/virtio, and DMA coherency.
- **Barrier 5 — Interrupt concurrency & re-entrancy.**
  On a single core with interrupts enabled (`IF=1`), an interrupt handler can preempt the current thread mid-instruction—breaking ordinary single-thread invariants unless interrupts are disabled (`cli`) during critical sections or modeled as asymmetric concurrent threads in the separation logic!

## 3. High-Leverage, Community-Feasible Steps (Without Frontier Models)

Attempting to verify a full Linux-like OS kernel from day one is unrealistic without massive resources. Instead, **a layered "microkernel / verified-subsystem" strategy** yields real, executable Ring-0 verified code quickly:

1. **Step 1 — Freestanding Target (`x86_64-none` / `#![targets("x86_64-freestanding")]`) in `Target.antt` & Linker:**
   - Define `x86_64_freestanding : Target` in `rattle/logic/semantics/language/src/Target.antt` with `has_system_calls = false`, `has_mapping = false`, `has_threads = false`, `has_thread_locals = false`.
   - Add a `--freestanding` mode to `rattle/compiler/backend/link/` + `rattle/compiler/backend/runtime/` that emits a flat/multiboot2 ELF kernel image with:
     - zero Linux syscalls,
     - static-only or fixed-`.bss` witness tables,
     - configurable panic handler (e.g., `hlt` loop or serial UART `report` stub),
     - caller-provided entry symbol (`_start` / `kernel_main`).
   - *Why community-feasible:* `Target.antt` and `library/core` + `library/bump` + `library/arena` are *already* OS-free (`rattle/library/os/` is cleanly separated!).
2. **Step 2 — Verify a Minimal "Hello UART" Kernel Booting on `x86-model/x86-run`:**
   - Boot a tiny Rattle freestanding kernel directly inside **`x86-model/x86-run`** (the executable Lean interpreter that already boots Linux in 5 minutes!).
   - Write the ~100 lines of boot/trap/context-switch stubs as explicit machine-code blocks verified directly against `x86-model/x86/lean` (using `x86-model/x86/example/` as template), while all kernel logic (page-table allocator, scheduler state machine, capability table, IPC router) is written in safe, `#[total]`, `#[no_heap_abort]` Rattle!
   - *Bonus:* Use `x86-model/x86`'s existing **I/O port** (`in`/`out` to COM1 `0x3F8`) and **x2APIC MSR** support first—both are *already* modeled in `x86-model/x86/lean/X86/Msr` and `platform`, completely sidestepping the unmodeled MMIO/xAPIC gap for v1!
3. **Step 3 — Split Kernel Verification into "Verified Kernel Core (Rattle MIR)" + "Verified Trap/Arch Shim (`x86-model/x86`)":**
   - Just like seL4 and CertiKOS: keep the Ring-0 kernel **non-preemptive** (interrupts disabled inside kernel mode, `IF=0`) so all Rattle kernel handlers execute as pure, sequential `#[total]` transitions over an explicit kernel state struct + physical memory pool!
   - Model hardware devices (serial port, timer, virtio) as **abstract `system_call`-like hardware operations** (using MIR's existing generic `system_call` log mechanism in `rattle/logic/semantics/denotation/src/Operations.antt`, which knows no Linux syscall by name!), discharging them at the bare-metal `x86-model/x86` boundary.
4. **Step 4 — Add Minimal MMIO Region & `volatile` Intrinsic Prototype:**
   - Extend `x86-model/x86/lean/X86/Machine/Memory.lean` with a parameterized `MMIORegion : PAddr → Bool` hook that routes reads/writes in designated physical address ranges to `platform` events (bypassing the store buffer, UC semantics) rather than RAM, and expose `mmio_read` / `mmio_write` as logged MIR operations.

## 4. Longer-Horizon Research & Lean 4 vs AnTT Prototyping

- **Lean 4 A/B prototype (`openrattle/lean/` + `x86-model/x86/lean`):**
  - Because `x86-model/x86/lean` is **already written in Lean 4** (and is the source of truth!), Lean 4 is the natural prototyping environment for bare-metal kernel semantics before mirroring anything into `x86-model/x86/antt`!
  - **Lean 4 Experiment:** Prototype the **interrupt/syscall trap-frame transition lemma** (`KernelEntry` → pure Rattle state transition → `KernelExit` via `iretq`/`sysretq`) and the **MMIO bus automaton** in Lean 4, proving:
    1. Isolation between user Ring-3 page tables and kernel Ring-0 memory (`CR3` invariant),
    2. Stack-bound safety on a fixed 8 KiB kernel stack (reusing `StackBound` from `openrattle/lean/OpenRattle/Statements/ContractModel.lean`),
    3. End-to-end refinement from a tiny verified microkernel running on `x86-model/x86` up to an abstract `UserMachine`-like process specification!
- **Longer-horizon research:**
  - **Closing the `x86` ↔ `x86-user` gap:** Prove that a small verified Rattle microkernel running on `x86-model/x86` actually *implements* an `X86User.Interface` / `X86User.Kernel` (`x86-model/x86-user/README.md`: *"an operating system has to be shown separately to match it"*). That would achieve a **full-stack verified OS + verified userspace Rattle binary** on a single formal hardware model!
  - **Verified Hypervisor / Isolation Monitor:** `x86-model/x86/lean/X86/Virt/{Vmx,Svm}` already models Intel VT-x and AMD-V! A small Rattle Ring-0 / VMX micro-hypervisor (like Hyperkernel / SeKVM) is a remarkably compact, high-impact target.
  - **Non-ABI `raw_asm` Verification Logic:** Generalize `rattle/logic/assembly/` from SysV functions to arbitrary register-state Hoare triples `{P regs mem} code {Q regs mem}` over `x86-model/x86` for boot, trap entry, and context switching.

## 5. Falsifiable Milestones

| Milestone | Verification Criterion |
|---|---|
| **M1 (`x86_64-freestanding` Target + Bare-Metal Boot)** | Compile a `#![no_std]` Rattle program (`library/core` only) with a freestanding linker script and boot it to a serial UART banner inside `x86-model/x86-run`. |
| **M2 (Verified Non-ABI Trap Stub in Lean 4)** | Prove register-preservation and stack-switch correctness for a minimal x86-64 `syscall`/`iretq` stub directly against `x86-model/x86/lean` (zero `sorry`, clean axiom audit). |
| **M3 (Verified Microkernel Core with Fixed Stack)** | Verify a non-preemptive Rattle capability + page-table allocator kernel core (`#[total]`, `#[no_heap_abort]`, static tables, certified stack bound ≤ 8 KiB from RFC 03) running inside `x86-model/x86-run`. |
| **M4 (MMIO + Device Automaton Extension)** | Add an explicit `MMIORegion` / UC-memory hook to `x86-model/x86` (Lean first, then AnTT) and prove a verified virtio-serial or xAPIC timer driver against it. |

## 6. Upstream Cross-References

- **RFC 03 ([Resource Bounds](03-resource-bounds.md)):** Hard prerequisite—fixed kernel stacks and static witness tables require ruling out `SIGTRAP` stack overflow and `table_overflow`.
- **RFC 05 ([Verified FFI](05-verified-ffi.md)):** Linking non-ABI assembly stubs with compiled Rattle MIR shares the same machine-level compositional refinement boundary.
- **RFC 07 ([More Targets](07-more-targets.md)):** `Target.antt` already abstracts OS capabilities (`has_system_calls`, `has_mapping`, `has_threads`, `has_thread_locals`); adding `x86_64-freestanding` exercises multi-target compilation before even adding a second CPU ISA!
