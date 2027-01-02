# Cuditor for systems / OS work (freestanding mode)

The language was named Forge until 2026-11-16 (README, "Renamed"); the old `# forge:` pragmas were read until 0.22.0. The OS built with it is Incudela (`incudela-kernel 0.2.6`; README, "Renamed from Forge"). Licences: Incudela Apache-2.0, Cuditor MIT (LICENSE, REUSE.toml).

Enable with `# cuditor: no-runtime` at the top of the file or `cudc --freestanding in.cud out.s`.
The output is plain GAS assembly for x86-64 that can be assembled with `as` and linked with `ld` and a linker script.
It has no GC, no libc, no syscall runtime, no bigints, and no prelude. The entry point is whatever symbol you export.

## Language subset
- **Types:** `i8 i16 i32 i64 u8 u16 u32 u64 bool void`, plus the aliases `int isize uint usize addr byte char`. Also `ptr[T]`, fixed arrays `T[N]`, and `struct`/`class`.
- **Integers:** ints wrap at their width. `# cuditor: checked-ints` traps (`ud2`) on overflow instead. `/` and `%` truncate toward zero like C. Signedness follows the operand types, and comparisons and shifts use unsigned or arithmetic forms accordingly.
- **Structs:** C ABI layout and alignment. `@packed` removes padding and `@align(N)` raises alignment. Fields work through values and pointers (`p.field` auto-derefs).
- **Memory:** `addr(lvalue)`, pointer arithmetic scaled by `sizeof(T)`, pointer differences, `p[i]`, `sizeof(T)`, and `offsetof(S, f)`.
  - Loads and stores: `load8..64`/`store8..64`, plus volatile `vload*`/`vstore*`.
  - `memset`/`memcpy` use `rep stos`/`rep movs`.
- **Intrinsics:**
  - `asm("...", ...)` at statement or top level
  - `cli sti hlt pause int3 ud2 mfence lfence sfence wbinvd`
  - `inb/inw/inl outb/outw/outl`
  - `lgdt lidt ltr invlpg read_crN write_crN rdmsr wrmsr rdtsc`
  - `sqrt(x)` for an `f64` or `f32` (one `sqrtsd` / `sqrtss`, IEEE correctly rounded, NaN for a negative x; an integer
    needs `f64(x)` first; a program's own `def sqrt` wins). tests/fs/fsqrt, tests/errors/sqrt_int_fs (inv233)
  - `call_ptr(f, ...)` (SysV, up to 6 args) and `call_efi(f, ...)` (Microsoft x64: shadow space, args 5–9 on the stack)
  - Atomics (all `lock`-prefixed or implicitly locked, sequentially consistent; the address is a `u64`):
    `atomic_load32/64`, `atomic_store32/64`, `atomic_xchg32/64`, `atomic_add32/64` (returns the old value),
    `atomic_cas32/64(addr, expected, new)` (returns the old value), `atomic_or32/64`, `atomic_and32/64`.
    tests/fs/atomics runs 4 `clone` threads hammering one counter.
- **ABI:**
  - `extern def` declares C functions. `@export` makes a symbol global.
  - Narrow arguments and return values are normalized at the boundary, so mixed Forge/C code is safe (tests/fs/cabi).
  - Up to 16 parameter words: words 7+ go on the stack per SysV (word 7 lowest, rsp 16-aligned at the call), for extern, @export and Forge-to-Forge calls (tests/fs/cabi8). A slice parameter must fit in the first 6 registers; @efiapi/@interrupt functions are still limited to 6.
  - Structs pass by value per SysV (all functions): up to 16 bytes in one or two registers (or two stack words if registers run out), larger ones on the stack. A function may return a struct: up to 16 bytes in rax:rdx, larger through a hidden pointer in rdi. The result can initialize or be assigned to a struct local (`r = f()`), or be passed straight on as an argument; whole-struct assignment otherwise still needs memcpy (tests/fs/cabi_struct). Not with @efiapi/@interrupt.
  - Floats: `f64` and `f32` (values held as IEEE bits; arithmetic in SSE). Arguments go in xmm0-7 independently of the integer registers, the rest on the stack; returns in xmm0; `%al` holds the xmm count. Conversions are explicit (`f64(n)`, `f32(x)`, `i64(x)` truncates) except integer literals. Structs with float fields pass by value per SysV: each eightbyte of a struct up to 16 bytes is SSE (only floats: next xmm) or INTEGER (next GPR), returned in xmm0/xmm1 and rax/rdx; larger structs use memory (tests/fs/cabi_floatstruct). Floats aren't allowed with @efiapi (tests/fs/cabi_float).
  - `@interrupt` and `@interrupt_err` generate a register-saving `iretq` wrapper. The body gets `frame: ptr[u64]`, which points at the error code or RIP.
  - `@efiapi` generates an MS-ABI entry (up to 6 params, 5th/6th from the stack). `@naked` emits no prologue. `@section("...")` places the function in a named section.
- **Globals:** `name: T = init` goes in .data, otherwise .bss. Initializers can be constants, arrays `[..]`, strings, or symbols. An `f64`/`f32` global or array takes float or integer literals (`g: f32[3] = [0.1, -2, 1e-40]`): the compiler stores the IEEE bits, f32 rounded to nearest even as `cvtsd2ss` would (overflow to infinity, subnormals, -0.0), and anything but a literal is an error (tests/fs/fglobals). `NAME = constexpr` defines a constant. `include "file"` does textual inclusion (relative to the including file, or absolute).

## Demos (tested by `tests/os/run.sh`, also called from `build/forge-run-tests` / `run_tests.sh`)
- **`examples/kernel/`:** a higher-half x86-64 kernel (`boot bootinfo console sync mm cpu acpi apic sched smp user pci virtio fat .cudi` + `kernel.cud`).
  - **Layout:** linked at `0xFFFFFFFF80000000 + phys` with a small identity-linked `.boot` section at 1 MiB (Multiboot2 header, 32→64-bit trampoline, `FORGEKRN` header for the UEFI loader). The image is position-independent in physical memory: the loader may put it anywhere 2 MiB-congruent (`kdelta`).
  - **Two entries, one BootInfo:** `kmain_mb2` parses Multiboot2 tags (memory map, framebuffer, RSDP, EFI marker); `kmain_efi` copies the BootInfo filled by the Incudela UEFI loader. Both continue in the same `kernel_start`.
  - **Physical memory:** bitmap frame allocator (up to 16 GiB) over usable regions, reserving the low 1 MiB, the kernel image and the boot info.
  - **Paging:** the kernel builds its own 4-level tables: HHDM at `0xFFFF800000000000` (2 MiB pages, NX, PCD on the IOAPIC/LAPIC pages), kernel `.text` RX / `.rodata` R+NX / `.data/.bss` RW+NX in 4 KiB global pages, a 64 KiB kernel stack plus two IST stacks each with an unmapped guard page. The identity map is dropped (verified by a page walk). EFER.NXE and CR4.PGE are enabled.
  - **Heap:** `kmalloc/kfree` with 8 slab size classes (32–4096 bytes incl. header) and page-backed large blocks in their own virtual range; frees return frames (the test checks for leaks over three rounds).
  - **Demand paging:** #PF on the `0xFFFF900000000000` region maps a zeroed frame and resumes.
  - **Console:** COM1 + framebuffer text with an 8×16 font (`tools/mkfont.cud`, byte-identical to the reference `tools/mkfont.py` → `font.cudi`, rendered from DejaVu Sans Mono), from the GOP (Forge loader) or the Multiboot2 framebuffer tag (GRUB, BIOS VBE or UEFI GOP); VGA text as fallback.
  - **CPU:** GDT with a 64-bit TSS (`ltr`), IST1 for #DF and IST2 for NMI/#MC. The test overflows the kernel stack into its guard page; the #DF arrives on IST1, prints, and `iretq`s into a recovery continuation on a fresh stack.
  - **ACPI/APIC:** RSDP → XSDT/RSDT (checksums) → MADT (CPUs, LAPIC, IOAPIC, interrupt source overrides). The 8259 PIC is remapped and masked; the LAPIC timer is calibrated against PIT channel 2 and runs periodically at 100 Hz; the PIT's IRQ0 is routed through the IOAPIC using the override (GSI 2) and delivered once.
  - **Memory reclaim:** after ACPI is parsed, loader-owned (EFI loader code/data) and ACPI-reclaimable regions plus the boot-info copy are returned to the frame allocator (e.g. 6.2 MiB under the Forge loader).
  - **W^X:** separate PHDRS for boot RX/RW, `.text` RX, `.rodata` R, `.data/.bss` RW; no RWX segment (checked by `os/kernel-wx`; the Forge loader refuses W+X segments).
  - **SMP:** CPUs from the MADT are started with INIT-SIPI-SIPI through a position-independent real-mode trampoline copied into a free page below 640 KiB (mapped only during bring-up). Each CPU gets its own TSS, guarded kernel/IST stacks, LAPIC timer and syscall MSRs. The BSP waits up to 1 s per AP; an AP first claims its slot (`ap_claim`, decided by `atomic_swap` against the BSP), and one that has not claimed it by the deadline is sent INIT and parked before the trampoline page is unmapped, so a slow AP can neither fault in the vanished trampoline (which reset the machine, inv142 O0) nor join later behind the BSP's back. `forge.ap_delay=MS` on the command line delays the last AP by MS ms to exercise both paths.
  - **Scheduler:** preemptive kernel threads (100 Hz LAPIC tick on every CPU), per-CPU run queues (shortest-queue placement, local-first pop, work stealing), each under its own lock since 0.23.0 (`rql[q]`; `rq_lock` keeps wait queues, blocking and waking), `xchg` spinlocks with IRQ save/restore. No lock is held across `ctx_switch`: `Thread.on_cpu` stays set until the CPU that switched away from a thread has saved it, and a CPU waits for it before switching to that thread, so a thread can never run on two CPUs at once; dead threads are freed only once `on_cpu` is clear. Benchmark (`tests/os/schedbench.sh`, TCG on the box): with one lock, yields/s fell from about 280k on 1 CPU to 140k on 2 and 53k on 4; with per-CPU locks about 270k, 395k and 205k. Since Stage 3e the run queues own their READY threads (`nown[Thread]` heads and links), `current[cpu]` owns the running one, and `thread_adopt` refuses a second owner. Heap and frame allocator are locked. Test: 8 threads hammer a lock-protected counter on 4 CPUs (counter == sum of per-thread counts, every thread preempted, all CPUs used).
  - **User mode:** per-process PML4 (kernel half shared, all 256 kernel PML4 entries pre-created), ELF64 loader (bounds-checked, W^X, NX for non-exec segments), 64 KiB user stack, `iretq` into ring 3, `syscall`/`sysret` (STAR/LSTAR/FMASK; `swapgs` only to find the per-CPU kernel stack), syscalls write/yield/getpid/exit/ticks/cpu with user-pointer validation by page walk. Faults from ring 3 kill the process (exit code 0x100+vector), and its address space is freed (leak-checked). User programs are Forge (`examples/user/`, `ulib.cudi`).
  - **Drivers / FS:** PCI config mechanism #1 scan; legacy (transitional) virtio-blk over I/O BAR0 with one polled split virtqueue in contiguous DMA frames; GPT parsing (ESP, Microsoft basic data, Linux partitions recognized); read-only FAT32 (8.3 names, cluster chains). The kernel reads `\EFI\Incudela\init.elf` from the ESP, checks it, and runs it in ring 3.
  - **Kernel modules (Phase 2.1):** `module.cudi` loads ELF64 ET_REL objects (plain cudc + `as` output) from `\EFI\Incudela\mod\` into 1 MiB slots of a module area inside the top 2 GiB (page tables pre-built, so loads never leak table frames). Sections are grouped text RX / rodata R+NX / data+bss RW+NX. Imports resolve only against a versioned kernel export table (KABI 1.0; each export has a since-minor). Modules export `mod_abi/mod_init/mod_exit` and optionally `mod_save_state/mod_restore_state`. The boot test does 1000 load/call/unload cycles with zero leaks, a state transfer across reload, and rejects a truncated image, a wrong-major ABI, an unresolved import and an import newer than the module's ABI.
  - **Driver services (Phase 2.2):** `drv.cudi` runs the virtio-blk driver as the ring-3 process `blkd` (`\EFI\Incudela\bin\blkd`) with granted capabilities only: port I/O inside the device's I/O window, waiting on its MSI-X vector, one DMA region; requests arrive over a recv/reply IPC slot. A crashing driver is contained: the device is reset before its DMA frames are freed, the in-flight request fails with EIO, and the client keeps running. When a VT-d remapping unit is present, translation is enabled on every remapping unit after PCI scan (`iommu.cudi`) with default deny: only devices the kernel drives itself (pass-through) and DMA grants have context entries, every other requester ID is blocked, and an audit of all 65536 requester IDs checks that; a DMA grant is remapped to a non-identity IOVA whose second-level page table maps only those pages, and drv 403 returns that IOVA. The kernel-iommu boot uses a modern (non-transitional) virtio-blk with ACCESS_PLATFORM so device DMA actually goes through the IOMMU; transitional virtio in QEMU bypasses it. Without a remapping unit, 403 still returns the host physical address. Broader device grants stay gated.
  - **Supervisor (Phase 2.3):** a kernel thread restarts a dead `blkd` from its cached image, and the in-flight read is replayed from the kernel's request journal. The boot test crashes the driver in the middle of a 96 KiB read; the bytes still hash identically and the restart count is reported.
  - **tty hot-swap (Phase 2.4):** the line discipline is a module (`tty1.ko` / `tty2.ko`) that can be swapped while typing is in progress. Queued input moves across in a versioned state blob under rq_lock, and the boot test checks that no keystroke is lost across about 120 swaps.
  - **Live patching (Phase 2.5):** `@patchable` functions start with a 5-byte nop that is swapped for a `jmp` under stop-machine on all CPUs, with a hash check before the patch and after a revert, and a pre-install and post-install self-test with automatic rollback. `sys_getpid` is patched and reverted 25 times on 4 CPUs while it is being called, with 0 wrong results. A CPU parked for one stop-machine round that answers the next round from its park loop stays parked for that round (before the fix it went back to running code and could execute a half-rewritten entry: `#UD` in `sys_getppid`, kbs-s1 boot 30); `stop_machine stress` checks that no other CPU runs inside a round.
  - **kexec handoff (Phase 2.6):** syscall 409 (test hooks only) loads `\EFI\Incudela\kernel.elf` into free RAM, serialises the calling process (user pages, brk, args, FPU, syscall frame, console fds) into a hashed handoff region with a new `BOOT_KEXEC` BootInfo and page tables, quiesces devices and APs from the BSP, and jumps. The successor boots fully, restores the process, frees the region and resumes it with return value 1. Nothing is written to disk (checked by disk-image hash).
  - **kexec v2 hardening:** `kexec next` boots `kernel-next.elf` (version `incudela-kernel 0.2.6-next`); every non-driver user process is parked at a syscall boundary and carried with its pages, FPU, pid, parent links, pending syscall and open fds (shared Files deduped); versioned 448-byte header with data+metadata hashes; drivers restart in the new kernel. Tested with background `bg` reading a file across the swap. Cross-version: tests/os/kexec-compat.sh boots a kernel built from an older commit (61b3e85 by default) and requires this tree's `kernel-next.elf` to adopt its handoff and hand over again.
  - **kexec from an older build:** tests/os/kexec-compat.sh builds an older commit (`KXC_OLD`, default 61b3e85, before the Stage 3e/3f record conversions) with this tree's seal key, boots its ISO and kexecs into this tree's `kernel-next.elf`, then once more into itself. The same-source handoffs elsewhere in the suite cannot catch a layout change made on both sides; this one requires the new kernel to adopt the old kernel's v5 handoff, v2 process-state records and driver-state record (`os/kexec-compat-build`, `os/kexec-old-to-new`). `KXC_BUILD_ONLY=1` stops before QEMU. The old tree gets one line changed before it is built: old build plus the 411b601 self-test teardown fix (tlb_test reaps its workers); the handoff format is untouched. The old disk keeps the pre-rename `\EFI\Forge\` layout, so it also covers the new kernel reading an unmigrated ESP (its init.elf is the old build's and is run, not compared).
- **`examples/efi/loader.cud` → `incudelax64.efi`:** the native UEFI boot loader, written in Cuditor.
  - LoadedImage → SimpleFileSystem reads `\EFI\Incudela\kernel.elf` from its own volume. It then loads the PT_LOAD segments at a 2 MiB-congruent base below 1 GiB and finds the entry through the `FORGEKRN` header.
  - It keeps the firmware GOP mode when it is RGBX/BGRX and at least 1024×768; otherwise it picks GOP 1024×768 when offered, finds the ACPI 2.0 RSDP in the configuration table, and builds identity (0–4 GiB) plus −2 GiB tables.
  - It runs GetMemoryMap → ExitBootServices (retried when the map key is stale), converts the map into BootInfo, switches CR3 and jumps to `kentry64`.
  - It is linked directly by `ld -m i386pep --subsystem 10`. `mkgpt.cud` (Cuditor port of `mkgpt.py`, byte-identical) builds a GPT disk with an ESP plus placeholder Microsoft basic data and Linux partitions.
- **Reproducible ESP and ISO (plan v1.8 item 7):** With `SOURCE_DATE_EPOCH` set, `examples/efi/build.sh` / `build.cud` pin the FAT volume serial (`tools/repro-mformat`, and its Cuditor port `tools/repro-mformat.cud` / `build/repro-mformat`; low 32 bits of the epoch) so `esp.fat` and `disk.img` are byte-identical across clean builds (`INCUDELA_GUID_SEED` already pins the GPT GUIDs). The BIOS+UEFI GRUB ISO is built through `tools/repro-mkrescue`, which substitutes an epoch-derived UUID for grub-mkrescue's wall-clock one and rebuilds with `xorriso --modification-date` / `--set_all_file_dates` and a pinned El Torito FAT serial. `tests/efi-build/esp-reproducible` and `tests/kernel-build/iso-reproducible` build twice and compare sha256 (both builds with the same, empty, CUDC_FLAGS). With `-C`, `tools/repro-mformat` also zeroes the new image's last sector: mformat sizes a created image by writing that sector, and before mtools 4.0.48 it wrote it from an uninitialized buffer, so with Ubuntu 24.04's mtools 4.0.43 two clean builds differed there (`tests/efi-build/mformat-last-sector` checks the helper against a shim for the old behaviour). Images made with 4.0.43 and 4.0.48 then differ only in the boot sector's OEM name (`MTOO4043` / `MTOO4048`, and its backup copy). ESP contents are unchanged: the loader still writes only under `\EFI\Incudela\` (the test disk also has `\EFI\BOOT\BOOTX64.EFI` as a removable-media fallback).
- **Tests:** `tests/os/boot.py` boots each path headless, checks the serial markers, issues QEMU monitor `stop` after the `KERNEL OK` line, takes `screendump`s until two in a row decode identically (so a scroll redraw in progress is never checked; tests/os/boot.cud, inv128), decodes every framebuffer text row against the font (KERNEL OK must be on screen, so console scrolling is checked), then queues `q` on COM1 and `cont`s so the kernel exits. The `stop` is required because the kernel bounds that 5 s wait with `rdtsc` (`tsc_per_ms * 5000`); a host box suspend can jump guest TSC so the wait expires and qemu_exits mid-dump (inv236 `os/bootpol-config-strict`, a 38 s suspend, debug-exit 5846 ms, no ppm). If a stopped dump is mid-flush (`putc` writes serial before the framebuffer), the harness briefly `cont`s and tries again. A failed screendump still FAILs (`os/boot-harness-early-exit`). Each dump is also waited for until it is complete (`grab_rows` / `shot_wait` in tests/os/boot.cud: header parsed, at least width x height x 3 data bytes, same size on two polls 0.1 s apart, up to 10 s of running time `clk()`, which a box suspension does not use up); a file that is still short is deleted and requested again, at most 3 requests in all, then the same `truncated screendump` error and FAIL as before. The monitor command returns before QEMU has finished writing the PPM, and gate-0242b O2 `os/lxtcpic-virtio-net` (and inv277 O2 `os/usb-uefi`) read it mid-write after a host pause (1433600 of 2359312 bytes). A file that never appears or is empty is not waited for or re-requested (QEMU gone). Check: harness self-test `screendump-complete`. `os/boot-harness-delay-after-ok` delays 6 s after KERNEL OK and FAILs on the pre-stop harness. The three paths are BIOS+GRUB, OVMF+GRUB, and OVMF+incudelax64.efi on GPT, all with `-smp 4` and a read-only virtio-blk copy of the GPT disk (its removable-media fallback loader removed so firmware never boots it).

Monitor replies (speed-0255, 2026-12-30): `monitor()` stops reading when the reply is complete. QEMU's readline monitor prints `(qemu) ` again after each command, so the reply is complete when the output, after `strip_esc`, ends with that prompt and contains one prompt per command in the call (`mon_done`). A call that sends `cpu 0` and then a memory read waits for both prompts. The call's wait is still the bound if the prompt never comes back, and the text returned to the caller is filtered exactly as before. `tests/os/boot.py` opens a new monitor connection per command, so it also counts the greeting prompt QEMU sends on connect.

Input pace (gate-0254 os/desktop): the `FORGE_BOOT_INPUT` injection must not ride on the monitor wait. QEMU's PS/2 mouse queue holds only a few packets, and when `mouse_move` and `mouse_button` arrive faster than the guest drains it, QEMU adds the motion to the next packet, so a button change is reported at the wrong position. Before speed-0255 the 0.3 s monitor wait spaced the 36 commands over 11 s; with the early return they went in 0 s and the drag released at 484,273 instead of 500,178, with 21 of 25 moves. Each command now takes `INPUT_STEP` = 0.3 s in all (`input_pace` sleeps the rest after the reply), the pace from before. The self-test `boot-harness input-paced` checks it, and the freeze accounting (`step_gap`) is unchanged.

UDP echo (speed-0255): with `FORGE_BOOT_UDPECHO=PORT`, the harness sends one datagram to `127.0.0.1:PORT` whenever serial shows another `UDP echo: listening on 10.0.2.15:7`. `tests/os/lxtcp.sh` sets that on the two slirp boots and forwards the port to guest port 7. The guest ends `net_udp_echo` when the datagram arrives. The send is not repeated: a datagram that arrived after the echo ended would be counted as `for no socket`, and those boots require that count to be 0. If the datagram is lost, the guest still waits its full 20 s and prints `no datagram in 20 s`.

Combined stream-netdev lxtcp boots (speed-0255, 2026-12-30): `tests/os/lxtcp.sh` runs all 7 stream-netdev scenarios (`tcpin6` + `synflood`, `udpbc`, `udpmc`, `udpfr`, `udpicmp`, `udpur`, `reuse` + `tcpab`) sequentially in one boot per NIC (`lxtcp-stream-virtio-net`, `lxtcp-stream-e1000`), reducing `os/lxtcp` from 16 boots to 4 (2 slirp + 2 stream). `tests/os/streammux.py` holds QEMU's single `-netdev stream` TCP connection, starts each existing peer binary in turn, relays complete 4-byte-length-prefixed Ethernet frames, and writes `peer N ready (NAME)` to `FORGE_BOOT_PEER_READY`. `hold_seen` in `tests/os/boot.cud` and `tests/os/boot.py` supports `file:PATH:TOKEN`, so each guest scenario starts only once the previous peer has exited and the next peer is connected. Every marker, per-peer log and check, fresh-peer HANG retry, and full shell session + shutdown tty hot-swap + kexec check is preserved.

### Boot timeouts (tests/os/boot.py)
Every boot line reports its wall time (`[76s]`). A boot that reaches its timeout is classified instead of
being reported as a bare `qemu rc=-9` (which was just the harness's own SIGKILL):
- **SLOW**: serial output was still arriving, so the deadline is extended (up to 2x the timeout) and the
  line says SLOW with the time used.
- **HANG**: no serial output for 60 s (`FORGE_BOOT_STALL`) of harness time. The harness clock is CLOCK_MONOTONIC (`clk()` in tests/os/boot.cud), which does not advance while the box VM is suspended whole; the wall clock does, and with it inv167 and inv171 reported HANGs (60 s and 172 s of "silence") after 12 s of real guest silence. A suspension seen on the wall clock is logged as `[harness: box suspended Ns by the wall clock, not counted]`, and a loop pass over 3 s (the harness not scheduled) as `[harness: box frozen Ns, not counted]`, now also when it happens between a pass's first check and its stall check. The vCPU state (`info cpus`,
  `info registers -a`, 64 words at each vCPU's stack: RSP (ESP before long mode) is parsed from the register dump and read with `cpu N` + `x/64gx 0xADDR`, because QEMU's HMP has no `$rsp`, so the old `x/64gx $rsp` only printed "unknown register") is saved to `LOG.hangN`, followed by the interrupt-delivery state: `info pic` (8259 and IOAPIC, with masks), `info irq` (per-IRQ counts) and `info lapic N` for every vCPU (IRR/ISR/TPR and LVT masks), so a hang with interrupts enabled (inv167's lost keyboard input after kexec) shows where an IRQ stopped, and the guest's own input counters: every kernel prints one `hang probe:` line at boot with the slid addresses of `kbd_irqs`, `ps2_rd` (keyboard bytes read from port 0x60 by `ps2_drain`), `ps2_timer_rd` (those taken by the CPU 0 timer drain rather than IRQ1), the input journal (`kb_in`, `kb_head`, `kb_ack`, `kb_take`, `kb_commits`, `kb_restarts`, `kb_dropped`, `kb_up`, `kb_ready`, `kb_quit`), `tty_pushed`/`tty_popped` and `lapic_ticks`, and the dump reads those of the last such line (a kexec'd kernel prints its own) with `x/1gx` on cpu 0 in one monitor round trip (inv203: QEMU counted 99 IRQ1 against 115 in a passing boot, and whether the guest had read the missing bytes was not in the dump). CPU 0's LAPIC timer now also calls `ps2_drain`, so a missed edge-triggered IRQ1 still delivers scancodes left in the 8042 (inv289c `os/bootpol-iommu-kexec`); every 8042 reader holds `ps2_lock`, because IRQ1 targets the CPU that ran `input_init` and two unserialized readers duplicate a byte (inv289d). `os/hang-probe-live` runs the same reads at KERNEL OK of the kernel-bios boot (`FORGE_BOOT_PROBE=1`) and needs every counter read back, keyboard ones non-zero. Gate-0242 follow-up (2026-12-08, evidence only): the probe line also names `kx_in_step` (carried input-service progress after kexec: 1/2 before/after the kbdd image read, 3/4 kbdd2, 5/6 the driver start, 7 state carried reported, 8 adopted threads runnable, 9 `kexec_resume` in `proc_reap`), `vb_last_used` and `vb_used_va` (the used ring, whose idx bits 16..31 the dump compares with `vb_last_used`), `vb_sleeps`, `vb_polled`, `blkd_mode`, `blkd_up`, `rq_state`, `vb_msix_en`, the thread registry `dbg_thr`/`dbg_thr_wq` (64 slots) with the static wait queues `wq_*`, and the TSC calibration (`tsc_per_ms`, `pit_tsc_10ms`, `hpet_tsc_10ms`, `tsc_cal_src` 1 PIT 2 HPET, the poll guards, `tsc_cal_gen`). The dump adds the sections `carried input-service progress`, `virtio-blk state`, `threads (registry: state, wait queue)` and `TSC calibration` (with the harness's `box frozen` notes placed against the calibration lines; a note is written before the serial that arrived during the freeze is drained, so its place does not prove an overlap). Kernel addresses are parsed as bigints in the harness. A HANG is always a FAIL: the boot
  Monitor evidence since gate-0242d (2026-12-09): the dump commands go through `dmon`, which sends Ctrl-E Ctrl-U first so a stale readline edit buffer cannot turn a probe into another command (gate-0242d: nine stray `s` made every probe read `?`); `strip_esc` plays QEMU's readline redraws (`ESC [ K`, `ESC [ D`) through a one-line terminal model, so a reply shows the final command and its output; a reply or probe with no result line is marked `[note: ...]`. Every typed script line is logged (how, text, prompt count, send result, time) to `LOG.typed` and into the dump with the next untyped line, never into the serial log.
  is retried once only for information (`FLAKY os/NAME ... informational retry PASS`, `[retry PASS; a HANG
  always fails, dump kept ...]`), so a real hang can never be hidden by a lucky second boot.
  `FORGE_BOOT_NO_RETRY=1` skips the retry.
  Before the first HMP command the dump also records QEMU's threads from the host side
  (`tests/os/hostcap.sh`, appended as `---- host: QEMU pid ... ----`): per thread its name, state, CPU
  ticks used over a 2 s window, the box CPU it last ran on, wchan, the syscall (`running` or the number, 202 = futex), its
  kernel stack when `sudo -n` works, and gdb backtraces when gdb is installed. It is taken first because
  the monitor needs QEMU's global lock and earlier stalled guests resumed right after the monitor dump.
  It also records the box side over the same window (steal ticks per box CPU, since the box is itself a
  VM; memory/cpu/io pressure; load; other QEMU processes; the top CPU users).
  The box is at times suspended whole by its own hypervisor (90-145 s seen; its kernel logs "crng reseeded
  due to virtual machine fork"), and QEMU stops with it. The harness counts a loop pass over 3 s as such a
  freeze: that time is not guest silence, run time or timeout, and the log gets "[harness: box frozen Ns, not
  counted]" on a line of its own (at a line boundary in place, else with the end-of-log notes: inv235 os/kaslr
  missed a kexec when the note was glued to the front of the guest's `kexec:` line). Before this, every freeze longer than the 60 s silence limit was reported as a guest HANG.
  The `FORGE_BOOT_INPUT` injection (os/desktop: 36 HMP mouse and key commands, about 11 s of the guest's 30 s
  input window) is checked the same way, step by step: a command that took over 3 s more than its 0.3 s echo
  wait is a freeze, logged as "[harness: box frozen Ns during input injection, not counted]" next to
  "[harness: 36 input commands sent in Ns]". Any freeze also shows on the result line ("; box frozen Ns, not
  counted"), so a gate's `grep 'box frozen'` over the suite log sees it. Before this (inv224) the injection
  loop never checked: a box stall inside it let the guest's input window run out with the last 6 commands
  unsent, and os/desktop failed with no freeze reported. The result still fails: a freeze is reported, never
  excused.
  The QEMU stream-netdev host peers of `tests/os/lxtcp.sh` (tcpin6peer, fragpeer, mcastpeer, bcastpeer,
  icmppeer, unreachpeer; 2026-12-06) count their windows the same way: every window (the 300 s wait for the
  guest's ready signal, the 120 s wait for QEMU's connection, the per-step waits) is counted time, CLOCK_MONOTONIC
  minus every freeze, where a freeze is a poll(2) that came back over 3 s later than its timeout. The budgets are
  unchanged and time lost anywhere else is still counted, so a window grows only by what the box was measurably
  frozen. Each freeze is logged in the peer's log as "PEER: [host stall: box frozen Ns inside peer window, not
  counted; counted +Ts]", and a FAIL line ends "[host stall: box frozen Ns inside peer window]"; the result stays
  FAIL. Before this (inv312) a 334 s / 283 s freeze used up the fixed 300 s window, the peer gave up before the
  guest's ready signal, and the guest then blocked for ever. Two more pieces: `run lxipc tcpin6` / `udpfr` stop
  (print why, "lxipc: MODE FAIL (F of N checks failed)", exit nonzero) after a failed ready signal or 30 s with
  nothing from the peer, instead of blocking in accept or a datagram wait into a 60 s HANG; and the one6 / onef
  boots run with `FORGE_BOOT_NO_RETRY=1` and, after a HANG, make the informational retry themselves with a fresh
  peer on a new port (`peer_retry`; boot.cud's own retry reran the same QEMU arguments against the first boot's
  peer, which had exited). A HANG still always fails. Since the gate-0242 follow-up (2026-12-08) the onei (icmppeer)
  and oneb (bcastpeer) boots do the same: `FORGE_BOOT_NO_RETRY=1`, and `peer_retry` with a fresh icmppeer /
  bcastpeer after a first-boot HANG (gate-0242's retries of lxtcpic-virtio-net and lxtcpbc-e1000 had reached the
  exited first-boot peer; harness only, the retry is made once and only after a HANG). Peer checks that waited a fixed settle time now end at a
  marker that provably follows the guest's handling: icmppeer's "no SYN after the guest moved on" and
  unreachpeer's ARP round trip after each burst (the guest handles frames in order on one NIC thread).
The kills seen so far (g11 bios, g52 bios-smp1, g64 uefi) were all of this second kind: the serial log
stops mid-boot at different points (after the blkd restart, after the Linux personality line, inside the
module load/unload cycles) and nothing follows for minutes, while the same boot alone takes 65-85 s and
no OOM was logged. That is an intermittent guest stall, not slow emulation; the dumps are for finding it.
The g67 bios-smp1 HANG stopped after the kexec handoff: the shell printed `sh$ ` but `kexec_resume` never
printed "kexec: input service state carried", so the boot thread was stuck inside `kbd_service_start_from`
(two sleeping virtio-blk reads of kbdd/kbdd2, then `kbd_start_l`). On the carried path it now prints
`kexec: input service: reading kbdd` / `reading kbdd2` / `starting kbdd` / `kbdd started`, so the next
such HANG's serial log plus its per-vCPU stacks show which step stalls (suspect: a lost virtio-blk completion).
The efi-loader-gpt 60 s stall after `KERNEL OK` (open after inv78) was the guest `hlt()`-ing for the
harness's `q` while the LAPIC timer was not firing and COM1 had no RX interrupt, so the CPU slept
through the character. The wait is now TSC-bounded and uses `cpu_relax()`; the kernel prints
`debug-exit N ms after KERNEL OK` and `os/efi-loader-gpt-post-ok` requires N < 8000.
Fail-fast stall checks (`sync.cudi`, after inv134): a spinlock wait longer than 10 s (TSC) and a
scheduler-test worker whose `lapic_ticks` have not reached `work_until` 20 s later both print one
`PANIC-STALL:` line (every CPU's lock wait as a link address, the lock word, the kernel slide applied,
and whether `lapic_ticks` moved over 300 ms) and panic, so a lost lock or a stalled cpu0 timer fails in
seconds with its own evidence instead of a 60 s HANG and a single register snapshot. (inv134 kernel-bios
gen-3 dump: all 4 CPUs in the scheduler test, two in `spin_lock` on `counter_lock`, two in `irq_save`.)
Interrupts-off watch (`apic.cudi`, after inv203, diagnostic only): CPU 0 takes one `rdtsc` per LAPIC timer
interrupt and keeps the longest gap between two of them for the shell session (the timer stays pending while
IF=0, so the gap bounds the longest interrupts-off stretch on the only IRQ1 target), printed as `irq-off watch:
cpu0 longest gap between timer interrupts N ms (at tick T), gaps over 250 ms: K; guest not running (gaps of
5 s or more): S, longest M ms` and carried by the hang probe (`i0_stalls` too). It never fails a boot and does not
use `tsc_counted`: under QEMU the TSC follows host time while the guest is not run, so a box freeze shows as
one long gap (kbs-s1: 126 s, 304 s and 140 s gaps, each the freeze the harness measured); gaps of 5 s or more
are counted apart as "guest not running" and kept out of N and K. `os/irq-off-watch` needs the full line and
logs the numbers.
Gap ring and TIME_WAIT clocks (next-0243, `kdebug.cudi` only, evidence): the last 16 gaps over 250 ms are also kept (the
tick each ended at, `lapic_ticks`, and its length; "guest not running" ones included, marked `*`) and printed as
`irq-off gaps: N over 250 ms, last K as tick:ms (...): T:ms ...` right after the `irq-off watch:` line (`none over 250 ms`
when there was none). Next to it, each TIME_WAIT Tcb (`tcp.cudi`) is stamped with `lapic_ticks` and `rdtsc` when its 2 MSL
starts or restarts and when the worker frees it, and `tcp_reap` prints `tcp: TIME_WAIT clocks: ...` (min and max of ticks
ms minus TSC ms, then up to 16 entries). TIME_WAIT runs on the TSC, `nanosleep` on the 100 Hz ticks, and a periodic LAPIC
timer does not replay ticks lost while the guest is not run, so a negative difference shows a tick sleep that ran long
against TIME_WAIT (gate-0243: os/lxtcp-e1000 tcp6 saw the port free after 1400 ms of ticks). Nothing judges these lines;
`krelease.cudi` has empty stubs.
TCP Tcb ownership (next-0243): only the TCP worker creates (passive open), advances and frees a Tcb in TS_SYNR or TS_EST
(`tcp_syn_open`, `tcp_proc`, `tcp_out`, `tcp_synr_drop`, `tcp_drop`); user code touches a Tcb only in `tcp_open` (claim),
`tcp_abandon_l` (free a TS_ARP or TS_SYN one, a close during EINPROGRESS) and the port-use scans, all under `rq_lock`. So
what the worker reads of a TS_SYNR or TS_EST Tcb needs no lock; what it reads of a TS_ARP or TS_SYN one is re-checked under
`rq_lock` (`tcp_syn_take_l`, and in `tcp_proc` that `used` is still set, as `tcp_find` ran without the lock). Boot
self-tests: `kdbg_tcp_abandon`, `kdbg_tcp_stale`.
The TS_ARP to TS_SYN move (an ARP reply or a Neighbor Advertisement, `tcp_arp_in`, `tcp6_icmp`, `tcp_out`) is one function,
`tcp_arp_move_l`, under `rq_lock`: it writes the MAC only into a live TS_ARP Tcb of that family that waits for that next
hop, since the slot may have been closed and reused for another connection since the caller looked; the ARP / NS retry
counters are set by `tcp_arp_take_l` before the request is sent. Boot self-test: `kdbg_tcp_arp`.
PS/2 AP watchdog drain (`proc.cudi` `ps2_ap_tick`, after inv313): IRQ1 goes to CPU 0 and the inv289 timer drain ran on
CPU 0 only, so a CPU 0 that kept interrupts off (or was not run by the host) for more than the 16 bytes QEMU's PS/2
queue holds dropped typed keys (QEMU `ps2_queue_noirq` discards new bytes when the queue is full; inv313's O2
lxtcp6in-e1000 hang lost the line's Enter). Every other CPU's LAPIC timer now compares CPU 0's tick count with the
value it saw last tick (one compare per tick normally); after `PS2_HB_MISS` (2) of its own ticks without a CPU 0
tick it tries `ps2_lock` with `spin_trylock` and drains the 8042 like CPU 0's timer does. It never waits (a busy
lock is counted, `ps2_lock_busy`) and takes no other lock first, so the `ps2_lock` -> `rq_lock` order is unchanged;
the drain is in both the test/debug and the release kernel. After the shell session the test/debug kernel prints
`ps2 drain: X bytes by IRQ1, T by the CPU 0 timer, A by other CPUs while CPU 0 was out (P polls, longest M AP ticks
without a CPU 0 tick), lock busy B, CPU 0 test stalls S, IRQ1 moved to CPU 0 for them R`; the hang probe adds `ps2_ap_rd`, `ps2_ap_polls`,
`i0_stall_max`, `i0_stall_tick` and a 64-entry ring of the last bytes read (ms, CPU, source, byte; `LOG.hangN`
prints it oldest first). A boot self-test (`kdbg_ps2_wd_test`) checks the 2-tick rule and its reset.
`os/ps2-stall` arms `crash s 3000` (syscall 408 b=5) and types `hello Stall Line OK 1234567` at the normal pace
while CPU 0 holds IF=0 for 3 s after the first byte (the hook first routes IRQ1 to CPU 0, which is not always
the CPU that ran `input_init`, so the stalled CPU is the IRQ1 target as in inv313); every key must arrive, and `os/ps2-stall-drain` needs the
report line to show bytes drained by other CPUs and one test stall.
Both checks count only check-to-check TSC gaps up to 1 s (`tsc_counted`): the box running QEMU is itself a
VM that is at times suspended whole (90-145 s), and the guest TSC jumps by the freeze on resume. Without this, a
freeze during a lock wait or the worker window would raise a false PANIC-STALL. Skipped jumps are counted in
`clock_jumps` and printed on the PANIC-STALL line; a boot self-test (`stall_clock_test`, before the scheduler
test) checks that a 2000 ms jump is skipped and 5 ms counted.

## Compiler tooling (Phase 3)
- `--diagnostics=json`: one schema-v1 JSON object per error (file/line/col span, code, message, fix-its); goldens in `tests/diag`.
- Hosted runtime source: `selfhost/runtime.cud` (naked Forge functions, inline asm; v1.3 item 9). `build/forge-build` (and the `build.sh` reference) compiles it with the seed to `build/runtime.s`, which `build/embed` splices into cudc. `tests/rtport/run.sh` checks it assembles to the same instruction/data stream as the reference `selfhost/runtime.s`. To change the runtime, edit runtime.cud (and keep runtime.s in step or retire it).


### Slices and bounds checks (Phase 4.1)

- `slice[T]` (freestanding backend) is a 16-byte (ptr, len) header. Make one with `slice(p, n)` or `x[a:b]` (bounds optional) on an array or slice; `len(x)` reads it (arrays give their constant length). Slice params take two argument registers (ptr, len); slices copy on assignment. Array and struct params are passed by address and copied into the callee's frame on entry, so they are values: a callee's writes never reach the caller, and a parameter can be passed on to another function (tests/fs/aggparam.cud).
- Array and slice indexing is bounds-checked: `cmp len,%rcx; jb ok`, else `forge_bounds_fail(line, idx, len, file)` if the program defines it, then `ud2`. The line and file are the original source position, even through `include`. Constant out-of-range array indices are compile errors. `ptr[T]` indexing is unchecked.
- Checks are elided for `x[v]` inside `for v in range(len(x))`, `range(C, len(x))` or `range(K)` with K ≤ the array length, when the body never assigns v or x or takes their `addr()`. Three more facts (2026-11-24, from the bounds-bench CPU probe): a local `n` written once, by `n = len(x)` at the top level of the function body before the loop, where x is a slice parameter the body never writes, counts as `len(x)` (so `range(n)` and `range(C, n)` elide too); `while v < n:` and `while v < len(x):` with v an unsigned local whose `addr()` the function never takes drop the check on `x[v]` directly in that loop's body up to the first statement that writes v (a nested loop or a `<=` guard keeps it); and inside `range(C, ...)` with a literal C, `x[v - K]` is elided for a literal K ≤ C. tests/bounds/elide_alias.cud has a positive and a negative function for each rule, tests/bounds/oob_while.cud traps after a write to v and tests/bounds/oob_addr.cud after a call writes v through `addr(v)` taken before the loop. `cudc … --bounds-stats` prints the counts on stderr; `--no-bounds` or `# cuditor: no-bounds-checks` disables checks. Since 2026-12-30, loop-proven range analysis (`fs_brng_minlen`, `fs_brng_guard`, `fs_bsafe`) extends these facts with scoped length guards (`if len(s) >= M:` / `>` and early-exit `if len(s) < M: return` / `<=`) for guarded `len(s) - M` headroom (`s[v + K]` / `s[K + v]`, `K <= M`), strided wide-lane `len(s) // S` bounds (`s[v * S + K]`, `0 <= K < S`), and fixed-array affine indices; unguarded subtraction, out-of-range offsets, and mutated indices or slices keep their checks (`tests/bounds/elide_range.cud`, `tests/bounds/oob_range.cud`). A `for` loop fact also requires that the function never takes `addr()` of the loop variable or the slice (an `addr()` taken before the loop can be written by a call inside it), that the step is at most 1000000 and a constant bound at most 9*10^18 (so the index cannot wrap), and that a pre-declared loop variable is 8 bytes wide. An early-exit guard counts `panic(...)` or `qemu_exit(...)` as an exit only when the program does not define a function of that name, because a user-defined one may return (`tests/bounds/oob_user_panic.cud`). Elision (these loop facts and in-range constant array indices) is the default; `-O0` keeps every check (see "Optimization levels" below). Reseeded.

### No null (Phase 4.2)

- `ptr[T]` is non-null; `nptr[T]` may be null (same 8-byte representation, ftsg=1 on the ptr type). `fs_conv` rejects literal 0 and unnarrowed nptr → ptr; deref of nptr is rejected in `fs_postfix`.
- Narrowing is a per-local flag `fsl_nn` (set means "this nptr local is non-null here"). `fs_primary` gives a narrowed local the `ptr[T]` type. Sources: `fs_nnscan` (if/while conjuncts), `fs_andor` (rhs of `and` / `x == 0 or`), `fs_nulltest`+`fs_exits` (early-exit ifs), stores in `fs_lhs_store` / typed decls. `fs_suite` ANDs facts with the entry snapshot on exit; `fs_loopkill` clears facts for locals a loop assigns (reuses `fs_bodyok`).
- `fs_die` maps include-expanded lines back to file:line.

### Unsafe regions (Phase 4.3)

- State: `fs_unsafe` (depth; function-level from decorator bit 128 or naked bit 8 in the `fs_function` wrapper around `fs_function1`, block-level from `with unsafe:` in `fs_stmt`). `fs_unsafe_op(what)` counts an op when inside, else dies (or, with `--unsafe-fix`, prints `unsafe-fix: FILE:LINE fn` once per function via `fsf_ln`).
- Gate points: start of `fs_intrin` (list `FS_UNSAFE_FNS`), int→ptr in `fs_conv`, explicit pointer casts, non-`[0]` ptr indexing. `ptr[T](0)` is rejected before the unsafe check.
- Provenance (plan v1.3): `fs_provsite` marks every integer-to-pointer site (fs_conv and `ptr[T](n)` casts); `--provenance-lint` prints `prov: FILE:LINE fn int->ptr ok|OUTSIDE @unsafe` and a `provenance: N int->ptr sites, M outside @unsafe` summary, and fails when M > 0, so a `with unsafe:` block cannot mint pointers from integers. At an extern call a pointer argument for an integer parameter is rejected (`fsf_ext`): pointers given to C stay pointers. Run over all baseline programs by tests/unsafe/run.sh.
- Report: `--unsafe-report` per region + summary (`fs_ufn`, `fs_ublk`, `fs_utot`, `fs_ubare`); baseline in tests/unsafe/baseline.txt.

### Typed atomics (Phase 4.6)

`fs_atyped` (called from `fs_intrin` before the raw `atomic_*32/64` block) handles `atomic_load/store/swap/fetch_add/cas/fence`. `fs_aptr` checks the pointer (non-null, integer element, no writes through `ref[T]`), `fs_aord` reads the ordering word (`FS_ORDN`), `fs_asfx`/`fs_areg` pick the b/w/l/q suffix and sub-register. Mapping on x86-64 (TSO):

| op | relaxed | acquire | release | acq_rel | seq_cst |
|---|---|---|---|---|---|
| load | mov | mov | error | error | mov |
| store | mov | error | mov | error | xchg |
| swap / fetch_add / cas | xchg / lock xadd / lock cmpxchg (all orderings) |||||
| fence | error | (none) | (none) | (none) | mfence |

### Kernel use of typed atomics and std Vec/Map

- sync.cudi: `spin_lock(l: ptr[u64])` = test-and-test-and-set with `atomic_swap(l, 1, acquire)` / `atomic_load(l, relaxed)`; `spin_unlock` = `atomic_store(l, 0, release)` (a plain mov on x86). Callers pass `addr(lock)`.
- kernel.cud includes ../../std/vec.cudi and map.cudi; `forge_alloc` = kmalloc, `forge_free` = kfree (size ignored). Usable from any context that may take heap_lock (not from IRQ handlers that already hold it).

### Generics (Phase 4.5b)

```
@generic(T)
struct Pair:
    a: T
    b: T

@generic(T)
def psum(p: ptr[Pair[T]]) -> T:
    return p.a + p.b

p: Pair[u64]
psum(addr(p))        # inferred: psum__g<N> with T = u64
width[u16]()         # explicit type arguments
```

Generic defs/structs are recorded at prescan and skipped; an instance is created the first time a type tuple is used (struct layout computed then; function signature registered and the body emitted by the normal function loop with a binding frame T -> concrete type). Inference dry-runs the argument expressions (no code kept, move/borrow/unsafe state rolled back) and unifies them with the declared parameter types. There are no trait bounds; errors in a body are reported per instance.

### Vec / Map stdlib (Phase 4.5c)

- `include "std/vec.cudi"` / `"std/map.cudi"`; the program defines `forge_alloc(bytes: u64) -> u64` (0 on failure) and `forge_free(p: u64, bytes: u64)`.
- Storage is held as u64 addresses inside the struct and reinterpreted as `ptr[T]` inside `@unsafe` library functions; the public calls take `ptr[Vec[T]]` / `ptr[Map[K, V]]` (from `addr(x)`, safe) and are themselves callable from `# cuditor: safe` code.
- Vec grows x2 (min 4); Map grows x2 (min 8) at 75% occupancy counting tombstones; hash is `u64(k) * 2654435761` folded with `>> 29`, mod capacity.

### defer (Phase 4.5a)

- `with defer:` in `fs_stmt1` records the suite position in `fs_dfp` (and the unsafe depth in `fs_dfu`) and skips it; only allowed when `fs_sdep` (suite depth, maintained by the `fs_suite` wrapper around `fs_suite1`) is 1. `fs_rundefers` (called by `return` and by `fs_function1` when the body falls through) pushes %rax, ends block borrows (`fs_bkill(0)`, state restored afterwards), re-parses each block newest first with the move state snapshotted around it, then pops %rax.

### Ownership and borrows (Phase 4.4)

- Types: `ft_bptr(el, sg)` with `ftsg` 2 = own, 3 = ref, 4 = mut (all `fsk` 1, non-null) and 5 = nown (may be none; `ft_isnn` is `ftsg` not 1 or 5, `ft_isaff` is `ftsg >= 2`, `ft_isowner` is 2 or 5, `ft_isnown` is 5). Pointer arithmetic on ftsg >= 2 and a whole-element `p[i]` of a pointer to an affine element are unsafe operations. Parsed in `fs_type`/`fs_istype` only when followed by `[` (the kernel has a field named `ref`).
- Per-local state set in `fs_newlocal`: `fsl_mv` (move line, 0 = live), `fsl_bf` (owner a borrow local borrows from), `fsl_bk` (1 shared, 2 mut), `fsl_sh`/`fsl_mu` (live borrows of this owner), `fsl_bl` (line of the last borrow), `fsl_dead` (borrow outlived its block).
- `fs_lchk` (from `fs_primary` local resolution) does the move/use/reassign checks; whole value = next token is not `.` or `[`. `fs_borrow` handles borrow()/borrow_mut(): in call arguments (`fs_argd` > 0) it pushes a temporary onto `fs_tb`/`fs_tbk`, released at the end of `fs_args`; otherwise it sets `fs_bpend`/`fs_bpk`, which `fs_battach` attaches to the new local (typed decl or `fs_lhs_store` new-local path). `fs_wstore` checks stores through ref/borrowed own. `fs_bconv` handles conversions.
- Flow: `fs_stmt` wraps `fs_stmt1` and resets `fs_term` (set by return/break/continue/panic). `fs_mvsnap`/`fs_mvset`/`fs_mvor` join moved states over if branches; loops keep `fs_lb0` (entry) and `fs_lbm` (break union) and `fs_mvloop` rejects moves of outer values. `fs_suite` ends borrows declared inside it (`fs_bkill`).
- Safe mode: `fs_safe` from `# cuditor: safe`; `fs_safechk` uses `fsx_f` so only the main file is restricted.
- Owner fields (build-plan item 2 Stage 2): `fs_newlocal` gives each direct `own[T]` field of a named struct local a synthetic local right after it, named `q.head` (a dot, so it never matches a source name), with `fsl_o` at the field's offset and `fsl_mv` = -1 (uninitialised; 0 live, a line number moved). `fs_flocal(l, k)` finds it. Because they are ordinary entries of the `fsl_*` arrays, `fs_mvsnap`/`fs_mvor`/`fs_mvloop`, `fs_borrow` (`borrow(q.head)`) and `fs_lchk` (a whole-value read moves the field) work on them unchanged. `fs_postfix`'s `.` branch routes an owner field there: the assignment target (`fs_lhs_store` sets `fs_fwriting` = 1, augmented assignment 2; `fs_postfix` takes it into a local and clears it at entry, so only the outermost postfix is the target) needs a moved or uninitialised, unborrowed field and is marked live after the store (`fs_fslot`); an own field as the direct target of `op=` is refused; `q.head.x`/`q.head[i]` is a place access (refused while mutably borrowed, and for writes while shared-borrowed). `fs_ownerfield(t)` (direct or transitive owner field) refuses owner-bearing structs by value in `fs_sig`, `fs_args`, `fs_function2`, `return` and `fs_primary`, and as globals, array/slice elements and nested fields. Hosted `parse_type` refuses `own[`/`ref[`/`mut[` in every type position, generic arguments included (`hosted_affchk`). `addr()` of an affine value (own/ref/mut local or own field) is an unsafe op (`fs_unsafe_op`), since `p[0]` would copy the owner. Arrays and slices of own/ref/mut are refused by `fs_type` in every position (`ft_elem_aff`, any depth) and by `slice(p, n)` over a `ptr[own[T]]`: no per-element move state exists, so `a[0]` read twice would be two owners. `fs_postfix` sets `fs_viaref` when the place it compiled went through a `ref[T]` dereference (`.` or `[`), and `addr()` of such a place is an unsafe operation (a raw pointer would be writable through a shared borrow).
- Owner fields through pointers (Stage 3a): in `fs_postfix`, an own field whose base is a local of pointer kind `own`/`mut`/`ref` (ftsg 2/3/4) is compiled as a place (`add $off,%rax`, mode 1) and must be followed by `.` or `[`; a `ref` base refuses it as an assignment target, a raw `ptr`/`nptr` base is refused outright. Invariant relied on: converting a raw pointer to `own[S]`/`mut[S]`/`ref[S]` (an unsafe operation) promises that every `own[T]` field of the pointee is initialised and has no other owner; safe code cannot empty such a field through a pointer, so the promise is kept afterwards. Only a named base counts: after any postfix the base name is empty, and an empty name must not resolve to an unnamed frame temporary. Formatting note: a comment directly under a block opener (`def`, `if`, `while`, ...) sits at the opener's indentation; `build/fmt --check` (fmt-repo-clean) enforces it.
- Nullable owners (Stage 3b-min): `nown[T]` (ftsg 5) goes through every own path by explicit kind, never by `ftsg >= 2` alone: `fs_lchk` moves it like `own` (and does not treat it as a borrow on reassignment), `fs_battach` ignores it, returns and struct fields accept it, globals and arrays refuse it. Narrowing reuses `fsl_nn`: `fs_nnname` accepts a bare `nown` local only in the `o != 0` / `o == 0` forms (`fs_nowncmp`, which also makes that test a non-moving read in `fs_lchk` and the only allowed use of a `nown` field through a pointer); `fs_primary` types a narrowed `nown` local as `own[T]` while `fs_lchk` keeps the move state on the local. `fs_bconv`: own to nown is a move, nown to own is "may be none", nown to ref/mut needs narrowing and borrow(). `fsl_mv` -2 is "initialised, none" (a `nown` declared without initialiser or assigned the literal 0, `fs_vzero`, and every `nown` Stage 2 field slot of a fresh zeroed struct): reads are allowed, a store does not leak; `fs_mvor` joins -2 with live as live and with moved as moved, `fs_mvloop` treats an entry state of -2 like live. -2 only ever relaxes the leak check; nothing reads it as a non-null or null proof, so imprecision there (for example after a loop resets states to the entry snapshot) can leak but cannot duplicate or dereference an owner. Invariant added to the raw-to-owner promise: every `nown` field of the pointee is none or uniquely owned (zeroed memory qualifies).
- Known false rejection (Stage 3b-min, loops): because `fs_mvloop` treats an entry state of -2 like live, a `nown` slot that is none on loop entry and is stored and then moved inside the body is refused ("`h.slot` is moved inside a loop ..."), even though each iteration refills it first. Example: `h: Holder` then `while i < 3: h.slot = make(); x = h.slot; ...`. This is intentional: the loop end resets move states to the entry snapshot, so -2 cannot be trusted across the back edge. Workaround: move it out with `take(h.slot)` (Stage 3c), which leaves the slot none instead of moved, or declare the struct or local inside the loop body, so each iteration starts from a fresh none slot. A loop that moves a none local and stores `0` back (`x = o; o = 0`) is accepted. Pinned as `adv/p7b_loop_field_store_then_move.cud` in the review probes.
- Place intrinsics (Stage 3c): `take(place)`, `replace(place, v)` and `swap(a, b)` are compiled by `fs_xfer` (from `fs_intrin`, only when `fs_func(name) < 0`). `fs_place` resolves an operand by token shape alone (a name, or `name.field`, then `,` or `)`), with no code and no state change, into a frame slot (an own/nown local or a Stage 2 field slot: `fs_plk` 1, state local `fs_pll`) or an owner field through a local `own`/`mut`/narrowed `nown` pointer (`fs_plk` 2, root `fs_plr`, field offset `fs_ploff`); `ref` roots, raw roots, globals and every other shape are refused there. `fs_plchk` then checks the root and slot (dead, moved, uninitialised, shared or mutable borrow, including `fs_tb` call borrows). Code is only `mov` between the slot (or `off(%rcx)` after loading the root into `%rcx`) and `%rax`/`%rdx`, the forms `--fs-opt` promotion understands. `replace` evaluates `v` first and re-resolves and re-checks the place after it, so a `v` that moves or borrows the place is caught. `swap`'s distinctness proof is syntactic: different root locals never alias (unique `own`, exclusive `mut`, `ref` refused), and one root's different fields are different words. After the operation frame-slot move states follow (take or `replace(x, 0)`: -2; replace: 0; swap: exchanged, a pointer partner counting as live) and `fsl_nn` of a changed local is cleared; `fs_bodyok` treats `take(o`/`replace(o`/`swap(.., o` as an assignment (loop-entry kill), and `fs_nnscan`/`fs_nulltest` narrow nothing in a condition that calls one of them (`fs_hasxfer`). Plain reads of a Stage 2 `nown` field stay tracked moves; the use-after-move error names `take`. Invariant kept: through pointers an owner is moved out or stored only by these operations, so an `own` field behind a pointer is always live and a `nown` field is none or uniquely owned.
- Ownership fix (mut pass while shared): `fs_lchk` refuses passing a `mut[T]` local whole as an argument while `fsl_sh` of it is above 0; the call's mutable reborrow (`fs_tb_push(l, 2)`) must never overlap a live shared borrow.
- Ownership fix (swap prefix): `swap`'s disjointness proof is `fs_plpre` on the operand tokens: different root names are disjoint (unique own, exclusive mut, ref refused); under one root neither path may be a prefix of the other (equal, or `x` and `x.next`).
- Pointer-root borrows (Stage 3d): `fs_chain(p, q, what)` resolves `name.f1...fn` by tokens to a root local (`fs_chr`; a local struct's first own field resolves to its Stage 2 slot, `fs_chslot`), the field offsets (`fs_cho`, `fs_chn`) and the end type (`fs_cht`), refusing raw roots, unchecked `nown` roots and non-`own` intermediate steps. `fs_rborrow` (from `fs_borrow` when the operand has a `.`) checks the root like a whole borrow (dead, uninitialised, moved, mutably borrowed, shared-borrowed for `borrow_mut`; `borrow_mut` through `ref` refused), emits the root load and one `mov off(%rax),%rax` per step, types the result `ref`/`mut` of the end field and records the borrow on the root with `fs_tb_push` (call argument) or `fs_bpend` (borrow local). `fs_postfix` continues a 3a/Stage 2 owner path through further own fields (`pv`); `fs_place` uses `fs_chain` and `fs_plbase` reloads the intermediate pointers into `%rcx` before `take`/`replace`/`swap`.
- `nown` globals and arrays: a global declaration sets `fs_tglob` so its top-level type may be `nown[T]` or `nown[T][N]` (`fs_gnown`); no initializer. `fs_primary` refuses such a global unless it is tested for none (`fs_nowncmp`) or, for an array, indexed; `fs_postfix` refuses an element of a `nown` array unless it is tested for none or it is the place `fs_pladdr` is computing (`fs_plend`), and refuses slicing it. `fs_place` resolves a global (`fs_plk` 3, symbol `fs_plg`, loads and stores `sym(%rip)`) or an element `a[...]` (`fs_plk` 4: no code at resolve time; `fs_xfer` computes the address once with `fs_pladdr`, keeps it in a frame temporary and accesses `(%rcx)`). `fs_plchk` has nothing to check for globals. `fs_plpre` compares number tokens by value.

### Test blocks, forge test, forge verify

- `test "name":` + block at top level (column 0) is a unit test. cudc rewrites each header line to `def __cud_test_N():` before lexing (line count unchanged, so diagnostics keep their line numbers); without `--test` they are uncalled functions and the program is unchanged. Test blocks in imported modules are renamed the same way (global counter) and never run from the importer.
- `cudc in out.s --test` appends a runner: `--forge-test-list` prints `--forge-tests--` then one name per line; `--forge-test-run N` runs test N; exit status is the result (a failed assert exits 1 with `error: line L: assertion failed`). The program's own top-level code runs first in both modes.
- `cuditor test [files]` (tools/cud_test.cud, built to build/cud_test; tools/cud_test.sh is the reference and tests/testblocks/run.sh checks they match; default tests/unit/*.cud) builds with `--test`, runs each test in its own process with a 10 s timeout and prints `{"cud_test":1,"files":[{"file","build":"ok|fail","tests":[{"name","status":"pass|fail","exit","message","ms"}]}],"passed":N,"failed":M}`; exit 1 on any failure.
- `cuditor verify [files]` (tools/cud_verify.cud, built to build/cud_verify; tools/cud_verify.sh is the reference and tests/testblocks/run.sh checks they match, except that fas/fld stdout no longer leaks into the JSON) runs, per file, parse (frozen grammar, ast-json), fmt --check, build (typecheck+codegen+as+ld) and test (if the file has test blocks), and prints `{"cud_verify":1,"files":[{"file","checks":{"parse","fmt","build","test":{"status":"ok|fail|skip"[,"message"]}}}],"ok":bool}`; exit 1 if any check fails.
- `cuditor verify --model-check [spec.mc...]` (`tools/modelcheck.cud`, built to `build/modelcheck`) runs BFS state-space exploration on kernel locking models (`model locks`: deadlock, self-deadlock, mutual exclusion, unlock-of-unheld, lock leaks across interleavings) and TCP state-machine models (`model tcp`: `tcp.cudi`/RFC 793 transition legality, data-only-in-`TS_EST`, reverse reachability to `CLOSED`), reporting shortest counterexample traces in JSON (`{"cud_verify":1,"model_check":1,"models":[...],"ok":bool}`) and exiting 1 on any violation. With no arguments it checks the built-in hand-authored abstract models `builtin:kernel-locks` (modeling `rq_lock -> heap_lock -> pmm_lock`) and `builtin:tcp-state` (modeling `examples/kernel/tcp.cudi`'s 7 TCB states; not yet auto-extracted from `.cudi` source) (`tests/modelcheck/run.sh`).
- Tests: tests/testblocks/run.sh (in run_tests.sh).

### forge fmt

`cuditor fmt [--check] [files]` runs tools/fmt.cud (token-level, comment-preserving, AST- and line-number-preserving). `--check` exits 1 and prints `would reformat F` for any file not in canonical form. The CI file set is `build/fmt --list` (a Forge walk of the repo; tools/fmt_files.sh is kept as the reference and tests/fmt/run.sh checks the two lists are identical); tests in tests/fmt/run.sh.

### Grammar freeze
- docs/GRAMMAR.md is the frozen grammar (v1); the strict `a_*` parser behind `--emit=ast-json` is its reference implementation, and changing either needs a version bump of both.
- tests/grammar/{valid,invalid} plus tools/grammar_fuzz.cud (reference: grammar_fuzz.py; `--seed N --n COUNT`, writes to build/fuzz) check it; see BUILD_PLAN Phase 3 item 3.

### AST export (`--emit=ast-json`, `--emit=pretty`)
- Entry: `forge_main` sees the flag and calls `ast_main`, which lexes only the named file with `ast_raw=1` (`add_id` then skips std-module renaming), parses it with `ast_parse` into flat node arrays (`ak` kind, `av` value, `al` line, `acs`/`acn` child slice into `akid`), and writes JSON (`ast_json`) or source (`pp_s`/`pp_e`).
- Schema v1: `{"forge_ast":1,"file","pragmas":[lines],"root"}`, nodes `{"k","l"[,"v"][,"c"]}`. Kinds: Module Block Expr Assign AugAssign(v=op) AnnAssign Pass Break Continue Return Raise Global Nonlocal Import ImportFrom Alias Assert Del Include Def(Decorators, Params, ret|Empty, [Effects(Effect v=name ...)], Block; Effects only with a v1.2 `uses` clause, rejected by the checker with E0106) ExternDef Class/Struct(Decorators, Bases, Block) Decorator If(v="elif" in chains) While For Try Handler Else Finally With WithItem Param(v=[*|**]name; type, default) Params Empty Name Const Num Float Str BinOp BoolOp Not Unary Compare(v=comma-joined ops) IfExp Lambda Call Kw Star DStar Attr Sub Slice Tuple List Set Dict Pair ListComp SetComp GenExp DictComp CompFor CompIf Yield YieldFrom Test(v=name; Block).
- Num values are decimal; values with 19+ digits print back as hex so the lexer reproduces the same 64-bit pattern. Parse errors in this mode use the normal diagnostic path (`expected ...` is code E0105). A `uses` effect clause (grammar v1.2, reserved) parses and pretty-prints, but compiling it fails with E0106.

## Capabilities (Phase 5.1)
- File descriptors are handles with rights: `fdr[16]` in `Proc`, next to `fds`. The bits are CAP_READ 1, CAP_WRITE 2, CAP_LOOKUP 4, CAP_DUP 8 and CAP_XFER 16, and CAP_ALL is 31.
- Spawned processes get console fds 0–2 with CAP_ALL. When the FAT is mounted, non-driver processes also get a root-directory handle at fd 3 (CAP_ROOT_FD). Driver processes get no root capability.
- Checks:
  - read and getdents need READ, and write needs WRITE (EPERM otherwise).
  - open, stat and exec work only if fd 3 is a directory handle on `fs_root` with LOOKUP. If not, they return EACCES and `cap_deny` logs `cap: pid N denied open|stat|exec (no root capability)`.
  - `path_ok` (safe, slice-based) rejects `.` and `..` components on every path.
- Syscalls: 420 `dup(fd, rights)` needs DUP, and rights must be a subset of the old ones. 421 `openat(dirfd, path)` is a relative lookup from the directory's cluster through `fs_lookup_at`; it needs LOOKUP, takes no absolute paths, and the new handle gets the directory's rights minus WRITE. 422 `rights(fd)`.
- fork copies the rights, and close and exit clear them. kexec stores `(file index + 1) | rights << 32` in each fd slot of the v2 handoff record.
- Test: `examples/user/captest.cud` (safe mode) checks a read-only dup, widening, DUP-less dup, relative and escaping openat, and a no-LOOKUP directory. It also forks a child that closes every handle except a read-only one; that child's write, open, openat(3) and exec are all denied.

## IPC channels (Phase 5.2, `examples/kernel/chan.cudi`)
- An endpoint is a `File` of type F_CHAN. `clu` is an index into the static `chans: Chan[16]` table and `pos` is the end (0 or 1). Each `Chan` has per-direction rings: `head`, `cnt`, `mlen`, `mh`/`mr` (moved File and its rights) and `mdata` (64 bytes per slot). It also has `open[2]` and the wait queues `rq0`/`rq1` (receivers) and `sq0`/`sq1` (senders blocked on a full ring). Everything is guarded by `rq_lock`, and blocking goes through `wq_block_l`.
- Syscalls:
  - 423 `chan(u64[2])` returns two fds, both with READ|WRITE|DUP|XFER.
  - 424 `send(fd, buf, n, h)` takes n in 1..64. h is `NO_HANDLE` (~0) or an fd with XFER; it cannot be the endpoint itself. The handle is moved, not copied. Sending to a closed peer returns EPIPE.
  - 425 `recv(fd, buf, n, &h)` blocks while the ring is empty. It returns 0 when the peer is closed and nothing is queued. A moved handle is installed in the lowest free fd; if there is none, the handle is dropped and EMFILE is returned.
- The user-side 4th argument travels in r10 (`syscall4` in ulib; `syscall3` now wraps it, so ulib's unsafe count is unchanged).
- Closing: when an endpoint File's last reference goes, `file_put` calls `chan_end_close`. That wakes the peer and, once both ends are closed, drops any queued handles and frees the table slot. `chan_live` counts open channels, and `sys_kexec` fails while it is nonzero.
- Test: `examples/user/chantest.cud` (safe mode).
- Fix found by chantest: `cur_thread()` now reads the CPU id and `current[]` with irqs off. Before, a preemption that migrated the thread between the two loads returned another CPU's (idle) thread, so `cur_proc()` was 0 and caused a #PF in `fd_get`.

## App sandboxes (Phase 5.3)
- Manifests live in `\EFI\Incudela\apps\<app>.mf` (read-only ESP, inside the Incudela directory). The format is one grant per line: `read PATH` or `dir PATH`. `#` lines and unknown lines are ignored.
- Launch (`sh.cud` `run_app`): fork. The child opens each grant (fds 4.. in order), narrows each with `restrict(fd, rights)` (427; it can only drop rights) and calls `exec_sandboxed(path, args)` (426). If a grant fails to open, the child exits 126 before exec.
- Kernel (`sandbox_enter` in proc.cudi): after a successful exec the root capability at fd 3 is closed, and the pid is recorded in `sb_pid[]`/`sb_name[]` beside the Proc table. That table is kept outside Proc so Proc stays in its 512-byte slab class. Fork inherits the record, `proc_destroy` clears it, and `sb_live` counts live records. `cap_deny` logs denials for sandboxed processes with the app name, operation and path. `sys_kexec` fails while `sb_live != 0`.
- Leak check fix: the shell-session check now leaves out slab pages (`slab_pages`) and kernel page-table pages (`kpt_pages`, counted in `pt_next` for `kernel_pml4`). Both are kept by design. Adding the apps directory moved allocation peaks and showed them as 1–2 false 'leaked frames'. Objects are still checked exactly through `heap_live`.

## Dual boot
- The loader and kernel install into their own vendor directory on an existing ESP: `\EFI\Incudela\incudelax64.efi` and `\EFI\Incudela\kernel.elf`. Add a firmware boot entry, e.g. `efibootmgr -c -d /dev/sdX -p N -L Incudela -l '\EFI\Incudela\incudelax64.efi'`, or `bcdedit /copy {bootmgr}` + `/set {id} path \EFI\Incudela\incudelax64.efi` on Windows.
- Nothing else is touched: not `\EFI\Microsoft`, not `\EFI\<distro>`, not the MBR, and no repartitioning. The loader only reads its own kernel file. The kernel's disk access is read-only: it reads only GPT headers and files under `\\EFI\\Incudela\\` on the ESP and never writes. `\EFI\BOOT\BOOTX64.EFI` is used only on the throwaway test disk.
- **Moving from `\EFI\Forge\` (before the 2026-11-16 rename).** Disks installed before the rename keep booting: the loader opens `\EFI\Incudela\kernel.elf` and, only if that is missing, the old `\EFI\Forge\kernel.elf` (printing `Incudela UEFI loader: no \EFI\Incudela\, booting the old \EFI\Forge\kernel.elf`); the kernel's FAT32 lookup resolves `EFI/Incudela` to `EFI/Forge` on such a disk (`ESP: no \EFI\Incudela\ yet, reading the old \EFI\Forge\`), read-only as before. The one-time move is `tools/espmigrate.cud` (docs/tools-espmigrate.md): `copy` writes `\EFI\Incudela\` as a verified copy and keeps `\EFI\Forge\`; `finish` removes `\EFI\Forge\` only with a boot log showing `ESP: kernel files under \EFI\Incudela\` and `KERNEL OK` and only while both folders are identical. Its write guard allows writes under `\EFI\Incudela\` and that one delete of `\EFI\Forge\`, nothing else. The firmware boot entry then points at `\EFI\Incudela\incudelax64.efi` (re-run the `efibootmgr`/`bcdedit` step above). The kexec test from an older build (tests/os/kexec-compat.sh) boots an unmigrated disk and checks the alias.
- The kernel can also be started from an existing Linux GRUB with a `multiboot2 /boot/forge/kernel.elf` entry (see examples/kernel/grub.cfg, which loads `all_video` so the framebuffer tag works on both BIOS and UEFI GRUB). GRUB can also chainload `incudelax64.efi` (`chainloader /EFI/Incudela/incudelax64.efi`).
- If `incudelax64.efi` fails, it prints the reason and returns to the firmware boot manager, so the next boot entry (Windows/Linux) still works.

## Roadmap
The full phased plan is in docs/BUILD_PLAN.md; the items below are the kernel subset.

1. ~~**Memory:** memory map, frame allocator, 4-level higher-half paging with guard pages and NX, kernel heap, ExitBootServices with the UEFI app as the loader, GOP framebuffer console.~~ **Done.** Reclaim done. Buddy allocator done (Phase 8). Virtual range allocator and PCID done (Phase 8).
2. ~~**Interrupts and time:** PIC off, LAPIC/IOAPIC via ACPI MADT, LAPIC timer, IST stacks for #DF/NMI.~~ **Done** (atomics landed in the language too). x2APIC done (Phase 8). HPET calibration cross-check and TSC-deadline timer done (Phase 8; TSC-deadline not offered by QEMU TCG). Calibration guard (2026-12-08, after gate-0242 O0): of two PIT/HPET windows more than 25% apart the shorter is used, a window outside 100 MHz..20 GHz loses to the other, none in bounds means one re-measure (apic.cudi `tsc_cal_pick`, self-test `kdbg_tsc_cal`). Still open: MSI.
3. ~~**Scheduler + SMP:** preemptive kernel threads, spinlocks, INIT-SIPI AP bring-up.~~ **Done.** Since done: xsave/fxsave FPU state per thread, TLB shootdown IPIs, pinned threads, wait queues, sleeping mutexes, condvars, sleep_ticks. Since done: per-CPU run queues with work stealing. Since done: per-queue locks (0.23.0). Still open: priorities.
4. ~~**User mode:** TSS, ring 3, `syscall`/`sysret`, ELF loader, per-process address spaces.~~ **Done.** Since done: SMEP/SMAP with copy-in/out #PF fixups; Proc objects with fork (eager copy), exec, wait4, exit, brk, anonymous mmap/munmap, getargs; an interactive `sh` from `\EFI\Incudela\bin\`. Still open: copy-on-write fork, signals, env, file-backed mmap.
5. ~~**Drivers:** PCI, virtio-blk, read-only FAT32.~~ **Done** (legacy virtio). Since done: MSI-X completions with sleeping requests, FAT32 long names + case-insensitive lookup, a VFS with fds (open/read/close/stat/getdents), PS/2 keyboard and COM1 RX interrupts feeding a tty line queue. Still open: richer modern virtio 1.0 (multiple queues / packed rings), multiple requests in flight, AHCI/NVMe, virtio-net, ext2. A minimal modern 1.0 path (one split queue, ACCESS_PLATFORM) is used for virtio-blk when the device has no legacy I/O BAR, so VT-d can confine blkd DMA.
6. **Language and compiler:**
   - Weaker memory orderings (acquire/release) and `unsafe`-scoped raw pointers.
   - Slices with bounds checks, generics for containers, `defer`, and a register allocator for fs mode (the IR backend currently covers hosted code only).
     Since started (Phase 12.1 step 1): `--fs-opt`, opt-in, keeps scalar locals in registers (caller-saved ones in leaf functions, callee-saved ones saved in the frame elsewhere) and removes stack-machine push/pop pairs, and divides by literal constants with a multiply (see BUILD_PLAN Phase 12.1). Since step 3 the kernel and kernel-next are built with it (examples/kernel/build.cud, build.sh and tests/dwarf/run.sh pass `--fs-opt`), since step 4b with `--fs-live`, which adds liveness-based register sharing over the same registers and rules, and since step 4c with `--fs-temps`, which only rewrites compiler-generated argument and constant pushes (no hand-written asm line), so the audit below covers it unchanged. `--fs-ssa` (step 4d; the kernel is built with it since the step 4d kernel switch, and like every `--fs-*` pass it skips functions with an `asm()` statement) treats any instruction it has no semantics for, and every column-0 line other than an `.L` label, as a barrier that reads and writes every register; see "Kernel asm and --fs-opt" below.
   - Debug info (DWARF line tables), so GDB works on QEMU's gdbstub.
7. **Toolchain independence:** a built-in assembler and an ELF64/PE32+ writer and linker in Forge, which removes `as`/`ld`/`objcopy`, plus linker-script equivalents (section placement, entry, image base). Assembler done (Phase 7.1, `tools/fas.cud`); linker done (Phase 7.2, `tools/fld.cud`): the build no longer uses as/ld/objcopy past the bootstrap seed.
8. **ARM64 target:** an AArch64 backend for fs mode, UEFI on ARM (AAVMF in QEMU `virt`), PL011 serial, GIC, and the generic timer.
9. **Secure Boot:** sign `incudelax64.efi` (sbsign/MOK) or chain through shim so it coexists with distro and Windows Secure Boot setups.
10. **Never reboot (BUILD_PLAN Phase 2):** 1 module ABI, 2 isolated driver services, 3 supervisor restart, 4 tty hot-swap, 5 live patching, 6 kexec handoff — done.

## Optimization levels (freestanding mode)

| Flags | What runs |
|---|---|
| (default) | bounds-check elision (constant indices, `range`/range-analysis loop facts); baseline `x86-64` CPU level (no AVX2) |
| `--cpu-level=x86-64-v3` | opt-in AVX2 target (256-bit `vpxor`/`vmovdqu`/`vzeroupper` for `>= 32`-byte aggregate zero/copy and `memcpy`, `fas` 3-byte VEX encoding, reproducibility stamp in asm and `.rodata`; kept off for the whole image when it has an `@interrupt`/`@interrupt_err`/`@efiapi` function or is a kernel module (`mod_abi` and `mod_init`), and by `# cuditor: no-avx`; baseline `x86-64` remains default) | Reseeded.
| `-O0` | nothing: every bounds check is kept (the out-of-range constant-index compile error stays) |
| `--fs-opt` / `--fs-live` / `--fs-temps` / `--fs-ssa` | the default plus the opt-in passes: register allocation, its peepholes, magic-number constant division; liveness; register temporaries; SSA folds of constants, compares and branches (step 4d) , removal of register writes nothing reads (step 4e) and copy propagation (step 4f), with the callee-saved registers tracked since step 4h (a call preserves them, `ret` reads them), and single-use moves (step 4i) and straight-line ranges (step 4j, zeroing starts since step 4k) computed straight in their copy's register, and straight-line `push`/`pop` round-trips kept in a free register (step 4l); up to eight rounds per function (FS_SSRND; twelve since step 4p); a call reads %rax only when an argument goes in %xmm, so call arguments are computed straight in their registers (step 4m); copy propagation reaches memory operands and stored values (step 4n); the `push`/`pop` round-trips also cross a bounds check's failure path, which never returns (step 4o); a round re-parses only the lines a pass rewrote (a row cache per entry; same output); a copy into %rax that feeds an `add`, an `imul` by a constant or a `push` becomes `lea`, three-operand `imul` or `push %rS` (step 4p); push/pop round-trips across a call with only an alignment pad keep the value in a callee-saved register, and unread-high-half `mul` by a constant becomes three-operand `imul` (step 4q); a shift by a constant in %rcx becomes an immediate count (step 4r); a redundant `test %rax,%rax` after `and`/`or`/`xor` into %rax is dropped (step 4s); arithmetic shifts by a constant use an immediate count when a later call only falsely counts as reading %rcx, and `sub $N,%rax` after a copy into %rax becomes `lea -N(%rS),%rax` when the flags are unread (step 4t); alu/cmp by a fit immediate folds through the same rcx_lo check (step 4u); `mov $N,%rcx; mul %rcx` with the multiplicand already in %rax and an unread high half becomes `imul $N,%rax` (step 4v); `and $N,%rax` whose value only feeds setcc becomes `test $N,%rax` (step 4w); `setCC; movzbl; test; je|jne L` becomes one `jCC` when L does not consume flags (step 4x); store-then-reload of the same register from the same slot drops the reload (step 4y); `add $0,%rsp` after calls is dropped (step 4z); a one-use `xor`/`mov $N,%rax` into MEM or `%rD` becomes `movq $N,MEM` / `mov $N,%rD` (step 4aa); a one-use `lea`/`mov MEM,%rax` copy into `%rD` is retargeted (step 4ab); a one-use `imul $N,…,%rax` or `mov %rS,%rax; mov %rax,MEM` goes straight to `%rD`/MEM (step 4ac); unread-flag `add`/`sub` through `%rax` become `lea` into `%rD` (step 4ad); `setCC; movzbl; test; je|jne L` where L is `je|jne F` (same sense) jumps straight to F (step 4ae); a line right after an unconditional `jmp`, with no label between, is never run and goes (step 4af); a `jmp` to one of the labels straight after it goes (step 4ag); an index `imul $8` read once by the add or lea that forms an address becomes its scaled index (step 4ah); a `lea` read once by the next mov as its memory operand folds into that mov (step 4ai); `ud2` ends a path, so a bounds check keeps its index register (step 4aj); a constant index goes into the displacement (step 4ak) |
| `-O0 --fs-…` | the named opt-in passes, with every bounds check kept |
| `--no-bounds` | no bounds checks at all (nothing to elide) |

The `--fs-*` passes are opt-in, so naming one wins over `-O0`; the kernel build names `--fs-ssa` (since the step
4d kernel switch; `--fs-temps` before) unless `$CUDC_FLAGS` has `-O0`: since inv233 the O0 gate pass
(`CUDC_FLAGS=-O0 ./run_tests.sh`) and CI's boot-o0 job build the kernel with the plain freestanding code generator
(exactly `cudc -O0`, checked by kernel-build/O0-no-fs-ssa) and every bounds check kept (2275 of 2275 sites checked
vs 1667 by default); before, the O0 kernel was `--fs-ssa -O0`, so the O0 gate never booted unoptimized kernel
code. An `--fs-*` flag in `$CUDC_FLAGS` still applies. The user programs, modules and EFI loader keep `--fs-ssa`. Until 2026-11-13 `-O0` was ignored in
freestanding mode. New optimizer passes follow the landing rule in docs/tools-optcov.md.

**SSA stop rule.** After register allocation and the temporaries peepholes, `--fs-ssa` rebuilds the SSA form of
each function and applies its rewrites (`fs_ssa_run`) again and again, because a fold can expose another. It
stops at the first round that rewrites nothing, or after `FS_SSRND` rounds (12; selfhost/compiler.cud), whichever
comes first. The cap bounds compile time and the output still depends only on the source and flags; every round
applies only rewrites that are correct on their own, so stopping early leaves correct but less folded code. Inside
a round the order is fixed: constant folds (`fs_ssa_fold`), copy propagation only if nothing folded, then dead
writes, unreachable lines and jumps to the next line; retargeting (`fs_ssa_retarget`) and the push/pop round-trips
(`fs_ssa_pushpop`) run only in a round where neither folds nor copies changed anything. So a function that keeps
folding until round 12 never reaches the push/pop rewrite and keeps pairs a later round would remove. Measured at
inv233 (selfhost at 89305ae; kernel instruction lines `^    [a-z]` of `cudc kernel.cud --fs-ssa`): 45 kernel
functions still rewrite in round 12; 12 rounds give 87,350 instructions, 16 give 87,240 (-110 in 31 functions, 10
of them with fewer push/pop lines: sys_kexec 40 to 30, od_open 5 to 1, tss_install 5 to 3, sha_compress 27 to
25), 24 give 87,232; kernel compile about 2.53 s at 12 and 2.59 s at 16 rounds (3 s budget). 12 is kept for now:
raising it, or running the push/pop rewrite in every round, changes kernel code and is an SSA step of its own
(optcov, fsfuzz --combos, the full fs-ssa section).

Limits: one fs function holds at most 4096 locals (FSLMAX; every block's names, compiler temporaries and own-field
slots count, nothing is reused); past that the compiler stops with "too many locals in one function" at the
offending line (tests/limits).

## Kernel asm and --fs-opt (Phase 12.1 step 3)

`--fs-opt` keeps Forge locals in caller-saved registers (r8–r11, rsi, rdi) in leaf functions and in
callee-saved registers (rbx, r12–r15, saved in the frame) elsewhere. That is only safe if every piece of
hand-written assembly the kernel runs keeps the SysV rules: an asm routine called from Forge must preserve
rbx, rbp and r12–r15, and anything that interrupts Forge code must save every caller-saved register. The
compiler side is conservative: a function with any instruction outside a short whitelist (so every `cpuid`,
`rdmsr`, `rep movs`, `lretq`, port I/O or other intrinsic or inline asm) is left alone, a register the body
names anywhere is never used, and a jump out of the function keeps callee-saved registers out.

Audit checklist (2026-11-12; kept complete by tests/asm-audit/run.sh, which lists every `@naked` function, every
top-level `asm(...)` block and every ordinary function with inline asm, and fails on any routine missing here, any
unchecked `- [ ]` line, any name no longer in examples/ or the compiler, or any asm in examples/modules or examples/efi):

Kernel (examples/kernel):

- [x] `_start`, `kentry64`, `switch_stack` (boot.cudi), `enter_ring3` (user.cudi), `ap_tramp` (smp.cudi): never return to Forge; no contract.
- [x] `krel_apply` (boot.cudi): touches rax, rcx, rdx, r8, r9 only (caller-saved).
- [x] `cpuid4` (cpux.cudi): saves and restores rbx around `cpuid`.
- [x] `xsetbv0`, `fpu_save`, `fpu_restore`, `fpu_reset` (cpux.cudi): rax, rcx, rdx only.
- [x] `hw_rand` (cpux.cudi, inv228): RDRAND or RDSEED into rax (emitted as `.byte`; fas has no mnemonic), rcx as the
  retry count; rax, rcx and the flags only, and memory only `hw_rand_ok`.
- [x] `hw_rng_caps`, `hw_rng_read` (cpux.cudi): `hw_rng_caps` saves and restores rbx around `cpuid` and uses rax, rcx, rdx, r8, r9 only; `hw_rng_read` uses rax, rcx, rdi, rsi and the flags only, writing only `out.value` and `out.ok` via rsi.
- [x] `lx_none_bytes` (cpux.cudi): rcx, rdx, rsi, rdi only (`cld; rep movsb`), leaving DF clear.
- [x] `copy_user`, `copy_str_user`, `smap_probe`, `uaccess_labels` (cpux.cudi): rax, rcx, rdx, rsi, rdi, r8, r9 only; the #PF fixups only rewrite rip.
- [x] `smep_probe` (cpux.cudi): **fixed** in step 3. It calls user bytes in ring 0 (a self-test that SMEP blocks it), so it saves rbp, rbx, r12–r15 around the call and restores them on both the return and the `smep_blocked` fixup path; a CPU without SMEP cannot corrupt kernel registers.
- [x] `ctx_switch`, `thread_start_addr` (sched.cudi): `ctx_switch` saves all callee-saved registers on the thread stack; `thread_start` only calls Forge.
- [x] `syscall_entry`, `syscall_entry_addr`, `fork_child_entry_addr`, `kx_resume_entry_addr`, `kx_restart_entry_addr` (user.cudi): the entry frames hold every user register and `syscall_dispatch` is ordinary Forge; the `*_addr` helpers return a label address in rax.
- [x] `read_rsp`, `uimg` (kernel.cud), `ksym` (mm.cudi), `ap_off` (smp.cudi), `read_rflags` (sync.cudi): rax and their argument only.
- [x] `gdt_load` (cpu.cudi): an ordinary function with inline asm (far return to reload cs, then the data segment registers); rax only, and `lretq` is outside the pass's whitelist, so the function keeps every local in memory.
- [x] `user_hello_elf` (kernel.cud), `ksyms` (mm.cudi): data-only blocks (embedded images, the symbol table); no code.
- [x] `@interrupt` wrappers (compiler, `fs_wrapper`): push all nine caller-saved registers before the body and pop them after (generated, so not listed by the test).

User programs (examples/user, built with `--fs-opt` since step 3c):

- [x] `syscall4`, `user_nop`, `read_cs` (ulib.cudi): caller-saved registers only (`syscall` itself clobbers rcx and r11).
- [x] `xmm_yield_check` (ulib.cudi): pushes rbx and r12 before using them and pops them before `ret`.
- [x] `lsys`, `fs_read`, `_start` (lxtest, lxfs, lxexec, lxsig, lxthreads): syscall shim and `%fs` load use caller-saved registers only; `_start` never returns.
- [x] `regs_kept` (lxtest.cud): pushes rbx, rbp, r12–r15 first and pops them before `ret`.
- [x] `restorer` (lxsig.cud): signal trampoline, `rt_sigreturn` then `ud2`; never returns.
- [x] `probe_rd`, `probe_wr` (lxsig.cud): rax, rcx, r11 and the argument only.
- [x] `cas32`, `xchg32`, `dec32` (lxthreads.cud): rax and the arguments only.
- [x] `tclone` (lxthreads.cud): the parent returns rax; the child clears rbp, calls the thread function and exits, never returning.

Modules (examples/modules) and the native UEFI loader (examples/efi/loader.cud) have no asm and are
built with the flag too since step 3b; the loader's Microsoft-ABI entry wrapper saves rdi/rsi, and firmware
preserves rbx, rsi, rdi and r12–r15. User programs (examples/user) are built with it since step 3c: their
only asm is naked syscall stubs, and the one hazard, a resumed page-fault signal handler getting rcx and r11
back clobbered by sysret, went away when rt_sigreturn started leaving by iretq. Tests: the full QEMU boot suite (BIOS, UEFI, native loader, SMP and single CPU, IOMMU, kexec,
live patching, drivers, forgefs, objstore) at O2 and O0 with the `--fs-opt` kernel, and `dwarf/*` builds
the `-g` kernel with `--fs-opt` too (the image must not change with `-g`).

Step 4a (promotion next to frame aggregates) adds `rep movsb`/`rep stosb` (rsi/rdi then stay out of the free
set), `lock`, `xchgq`, `pause`, `mfence`, `rdtsc` and `cld` to the instructions the pass accepts; none of them
touches an allocatable register implicitly. Functions with unsafe operations (all hand-written asm callers)
keep the step 1-3 rules: any frame address still stops promotion there.

## User W^X (Phase 5.4a)
- `elf_load` (user.cudi) rejects a PT_LOAD with PF_W|PF_X, and rejects a segment that lands on an already-mapped page whose W/NX bits differ from its own, so no page is ever writable and executable or silently gets weaker permissions. Rejections bump `elf_wx_rejects`.
- Text pages are mapped read-only + executable; everything else (data, bss, stack, brk, mmap) is NX. User programs are linked with `-z separate-code -z noexecstack`.
- Tests: `user_wx_test` in kernel.cud (crafted images built in a static buffer, safe code) and `wxtest` from the boot shell (four forked children; each must exit 0x10e from #PF).

## Kernel stack guard pages (Phase 5.4b)
- `kstack_alloc(np)` / `kstack_free` (mm.cudi) map np pages at `KSTACKS_BASE` + bump offset with one never-mapped page below; VA is never reused, so a stale pointer into a freed stack faults too. The range shares the big heap's PML4 slot, so every user address space already sees it.
- Overflow: push into the guard page -> #PF cannot deliver -> #DF on IST1. `thread_guard_hit(cr2)` (sched.cudi) matches the current thread's guard page; the handler iretqs to `thread_overflow_exit` with rsp = the thread's stack top, and the thread exits. Any other #DF without a recovery point still panics.
- Test: `guard_test` (kernel.cud) after the scheduler test.

## Stack canaries (Phase 5.4c)
- Compiler (selfhost/compiler.cud, freestanding backend): pragma `# cuditor: stack-protector` sets `fs_sp`; each frame reserves -8(%rbp). Functions with a buffer local (`fs_hasbuf`) get `mov stack_canary(%rip),%r11; mov %r11,-8(%rbp)` after the frame setup and `mov -8(%rbp),%r11; xor stack_canary(%rip),%r11; jz ok; call stack_smashed` at the single return label. `stack_smashed` itself is never instrumented. Programs without the pragma compile byte-for-byte as before (FIXPOINT unaffected).
- Kernel: `stack_canary` global, `canary_init` (no buffer locals, so it is not instrumented) seeds it first thing in `kmain_high`; `stack_smashed` panics, except in the armed self-test, where it kills the thread.
- Not covered: user programs and modules (no pragma yet); the canary is per boot, not per thread.

## KASLR, partial (Phase 5.4d)
- `canary_init` (kernel.cud) also sets `heap_big_next` = HEAP_BIG_BASE + rand16 * 2 MiB and `kstack_next` = KSTACKS_BASE + rand16 * 2 MiB, before the first big allocation or thread. Both stay in PML4 slot 384, so user address spaces created later share them. Logged as `KASLR: big heap at ..., thread stacks at ...`.
- Fixed: KSTACK_TOP/IST stacks, the HHDM, DEMAND_BASE. Entropy is the TSC (no RDRAND yet).
## Image KASLR (Phase 5.4e)
- Build (examples/kernel/build.sh `klink`): `tools/fld --format kernel` writes `.krel` (u64 entries `offset_from_KBASE | kind << 56`; kind 1 u64 += s, 2 u32 += s, 3 i32 -= s) from the relocations it applies, as the last PT_LOAD (R); the shipped ELF has no .rela sections. (Until Phase 7.2: `ld -q` + tools/krel.py + a second link; tests/fld/run.sh still checks fld's table equals that reference.) Currently 15 entries (ksyms, the boot stub's high jump target, rodata function tables).
- Boot (kernel_start): `kaslr_pick` -> `paging_init` (both aliases, same frames; `kv2p` subtracts kslide for slid addresses) -> `paging_activate` -> `krel_apply(HHDM + kdelta, kslide)` (asm in boot.cudi) -> `switch_stack(KSTACK_TOP, kmain_high + kslide)` -> `kaslr_unmap` in kmain_high. `check_mapping("unslid .text")` must report unmapped.
- FORGEKRN header: entry, phys start, phys end, krel start, krel end. The Incudela UEFI loader and kexec refuse a kernel whose table is empty; kexec'd kernels pick a fresh slide.
- Limits: slide granularity 2 MiB, about 9 bits of entropy; the low boot stub at 1 MiB (phys) is not randomized; physical placement (kdelta) only varies under kexec.

## Speculative-execution policy
IBPB, VERW (MD_CLEAR) and retpoline are not implemented. The kernel does not program
`IA32_PRED_CMD` or `IA32_SPEC_CTRL`, does not flush buffers with `verw`, and the
compiler does not emit retpoline thunks. Process page tables keep the kernel half
mapped (`as_new`). The statement of what is and is not present is
[spec-exec.md](spec-exec.md). SMEP/SMAP, W^X, canaries, guard pages and KASLR above
are not substitutes for those mitigations.

## Kernel core interface (plan v1.3 item 8)
The contract of the scheduler, IPC channels and the two capability layers is specified in
[kernel-core.md](kernel-core.md) (spec v1); changing any of it bumps that version.
Appendix A of that file is the verification scope (what the tests pin, the known DMA/IOMMU gaps, verifier-ready conventions).

## Process-state format (plan v1.3 item 7)
`examples/kernel/pstate.cudi` defines the single versioned record of one user process, **process-state
v2** (v2 added the checksum, v1 reservation 4). The kexec handoff (format v5) writes one record per process and adopts nothing else; checkpointing,
migration or record/replay must reuse it and bump `PS_VERSION` instead of defining another format.
- Two pages: the record page and the FPU page (fxsave/xsave image; the container records its size).
- Record words: pid, ppid, state, exit code, brk_base, brk, mmap_next, flags (is-caller | caps << 8 |
  abi << 40), user page count and first page, the syscall in progress (5 words), FS base, 16 fd slots
  ((file index + 1) | rights << 32), args (128 B), syscall frame (128 B). Offsets are the `PS_*` constants.
- Header word at +512: `PS_MAGIC << 32 | PS_VERSION` ("FPST", v1). `ps_hdr_ok` accepts
  `PS_MIN_VERSION..PS_VERSION`; kexec panics on a record that fails it rather than adopting a misread
  process (the container header itself is still versioned separately: `KXH_VERSION` 5).
- Checksum at +520 (v2): the FNV-1a word hash of the 64 words at +0..+504 (`kx_hash(r, PS_HDR)`), with the
  header word folded in last (`ps_sum_fold`), so the record verifies on its own, outside any container. kexec
  writes the header and checksum last, once the record is final, and refuses (panics on) a v2 record whose sum
  does not match (`ps_sum_ok`); v1 records carry no sum and are still adopted (`PS_MIN_VERSION` 1). The FPU page
  stays covered by the container's metadata hash only.
- User pages, the page index and the shared file table belong to the container (the handoff region) and
  are referenced by index.
- Boot check: `ps_selftest` (run before the kexec session) prints `process-state: format v2 (adopts
  v1..v2), header and checksum checks OK (64 of 64 flipped bits caught)` after checking that its own header
  passes, wrong-magic, version-0 and newer-version headers are refused, an intact record's checksum passes, each
  of 64 single-bit flips in the body (one per word) and a flip in the header is caught, and a v1 record (no
  checksum) is still accepted.

## Nondeterminism hook (plan v1.3 item 6)
`examples/kernel/nondet.cudi`. Every nondeterministic input the kernel takes goes through one function,
`nd_hook(kind, a, v) -> v`:
- `ND_SYSCALL`: `syscall_dispatch` is a thin wrapper around `syscall_do`, so every syscall result
  (native and Linux personality) passes the hook (a = number, v = result).
- `ND_TIMER`: `on_lapic_timer`, on every CPU (a = cpu, v = `lapic_ticks`).
- `ND_SCHED`: `schedule_l`, after the next thread is chosen (a = cpu, v = the thread).
- `ND_RNG`: `nd_rand(site, v)` at every random site: KASLR slide (1), stack canary and heap/stack
  KASLR (2), Linux AT_RANDOM (3), object-store key entropy (4).

The hook returns v unchanged; it is the single point where a later replay mode can substitute recorded
values. Recording (`nd_rec`) is **off by default**: the hook then reads one global and returns. When on, it
counts events per kind and appends (kind, a, v) to a fixed 256-entry ring (slot taken with an atomic
fetch-add, so CPUs never share a slot). Nothing is persisted or exported yet.

Boot self-test (`shell_test`): nothing may be recorded before the shell session (`nondet: recording off by
default`); the shell session (which also runs the Linux-ABI programs) is recorded and must contain all
four kinds, the ring may only hold known kinds, and nothing is recorded after recording is switched off
(`nondet hook OK`). No unsafe code was added (the new file is safe Forge; unsafe counts unchanged).

## Proof manifests (Phase 6.1)
Every user ELF is sealed at build time by `tools/cudseal.py`, which is the verifier gate: it compiles the program with `--unsafe-report` and refuses to seal unless the program has no unsafe code or its counts are within the audited `tests/unsafe/baseline.txt` entry. It appends a 128-byte trailer: `FORGEPRF`, version 1, safety level (0 none, 1 audited, 2 audited ulib only), unsafe ops, declared caps (`# cuditor: caps(fs, spawn, ipc, drv, kexec, probe, ktest)`), ELF length, own-file unsafe ops, SHA-256 of the ELF and HMAC-SHA256(key, trailer[0:96]). The key is 32 random bytes per build tree (`build/user/seal.key`, never committed) and is `.incbin`'d into the kernel. The kernel (`seal.cudi`, safe SHA-256/HMAC; 3 new casts offset by moving `elf_load` onto `Ehdr`/`Phdr` struct views) refuses any image that fails, in `sys_exec` (ENOEXEC, logged `verify: PATH refused: REASON`) and `proc_spawn_args`. The W^X self-test loads its crafted images with `elf_try` directly. Limits: MAC not signature; modules unsealed.

## Capability grants (Phase 6.2)
A process holds exactly the capability bits its sealed manifest declares (fs=1, spawn=2, ipc=4, drv=8, kexec=16, probe=32, ktest=64, grant=128 for the 10.2 grant syscalls 428/429 and the 10.3 audit syscall 430, gfx=256 for the screen step 5 window syscalls 431-433); exec can only narrow them (declared ∩ held), fork copies them, kexec hands them over (handoff v3). Base syscalls (read/write/close/mmap/munmap/brk/yield/getpid/exit/ticks/cpu/getppid/getargs/dup/rights/restrict/kx_gen) need none. The check sits at the top of `syscall_dispatch`, before the handle-rights and sandbox checks, which still apply.

## Refusal paths and the Linux ABI gate (Phase 6.3, 6.4)
- Reason codes from `image_verify`: 1 no manifest, 2 bad version, 3 length mismatch, 4 bad signature, 5 hash mismatch, 6 Linux ABI image outside the compat sandbox.
- Reason 6 is checked after the seal succeeds: an image whose ELF EI_OSABI byte is 3 is refused while `compat_sandbox_ready == 0`. Nothing sets it today; Phase 11 will set it only for processes launched in the compat sandbox.
- The shell test runs unsealed, tampered, forged, linuxabi (all refused, exit 127) and capdeny (fork and probe get EACCES).

## Ed25519 seal (Phase 6 gap 1)
- Trailer v2, 160 bytes: +0 "FORGEPRF", +8 version 2, +16 level, +24 unsafe ops, +32 caps, +40 ELF length, +48 own ops, +56 reserved, +64 SHA-256(ELF), +96 Ed25519 signature over trailer[0:96].
- Build: `cudseal --pub seal.key > seal.pub` (`build/cudseal` from tools/cudseal.cud; cudseal.py is the reference); the kernel `.incbin`s seal.pub (uimg(4)). The private seed never leaves build/user.
- Kernel: `ed25519_verify(sig, pk, msg, n)` in ed25519.cudi; rejects S >= L and keys that are not curve points. One verification costs two 256-bit scalar multiplications (it adds about 15 s to the whole OS test run, which execs dozens of images).

## Seal v3 (plan v1.3)
- Trailer v3, 384 bytes, the default from `tools/cudseal.cud` / `tools/cudseal.py` (`--v2` still writes the 160-byte v2 trailer, which the kernel still accepts): +0 "FORGEPRF", +8 version 3, +16..64 as v2 (level, unsafe ops, caps, ELF length, own ops), +64 SHA-256(ELF), +96..128 reserved proof slot (must be zero, else reason 10), +128 signature count 1..3, +136 zero, then 3 slots of 80 bytes at +144: algorithm ID (1 = Ed25519, the only one implemented; anything else is reason 9), 8-byte key ID, 64-byte signature.
- Signed message (96 bytes, the verifier's limit): trailer[0:64] || SHA-256(trailer[64:144]). The kernel accepts the image if a slot whose key ID matches the built-in key verifies. One `SealTail` view covers v2 (+224) and v3 (+0); net unsafe ops go down by 1.
- seal_test also checks: a v2 image accepted, an unknown algorithm ID refused (9), a set proof slot refused (10); cat carries a second signature by another key.

## Sealed kernel modules (Phase 6 gap 2)
- examples/modules/build.sh seals each .ko (`--module`, kind word 1). `image_verify(img, len, kind)` checks kind (reason 7, "wrong image kind") after the signature; `mod_load` calls it with SEAL_MODULE and parses only the first `len - 160` bytes.
- Seal cache: up to 8 signed trailer prefixes (96 bytes) that already passed Ed25519; a hit skips the signature check only, never the image hash.
- `tty_swap_to` now returns 0 on a refused module instead of panicking, and the current line discipline stays installed.

## Built-in assembler (Phase 7.1)
`build/fas` (tools/fas.cud): `fas [-I dir] [-o out.o] in.s`. Byte-identical to GNU as on everything the toolchain emits (compiler output, kernel incl. asm blocks, krel stubs, EFI loader, modules, user programs); tested by tests/fas/run.sh (which compiles the network peers of tests/os/lxtcp.sh itself, so every run compares them; fas-peers-0259). Layout rules it mirrors: file offsets aligned to min(sh_addralign, 8); NOBITS takes an aligned offset without advancing; no symtab/strtab when there are no symbols; locals relocated against section symbols; PLT32 for calls unless the target was a defined local when the call was assembled; GNU relax_segment jump relaxation with alignment regions. Unsupported directives/instructions fail with `fas: file:line: ...`.

## Language server (Phase 7.5)
`cuditor lsp` runs an LSP server on stdin/stdout (point the editor's client at the command `cuditor lsp`). It provides diagnostics from cudc (parse first, then the full compile), go-to-definition, hover, references, rename and completion, with incremental text sync and UTF-16 positions. Definitions come from the `--emit=ast-json` tree and cover locals, parameters, module globals and sibling-module imports. Unsaved buffers are compiled from a hidden `.<name>.lsp<pid>.cud` file next to the original, which is deleted after each run.

Freestanding sources (the kernel, the EFI loader, modules) work through `include`: a name not defined in the file is looked up among the top-level defs, structs, `extern def`s and globals of the files it includes (transitively), and for a `.cudi` also in the `.cud` next to it that includes it and everything that root includes. A `.cudi` cannot be compiled on its own, so it is checked through that root: the include chain from the root down to the file is written as hidden siblings that point at each other, and the root is compiled with the unsaved buffer in place. cudc reports an error inside an include as `NAME.cudi: message`; the server shows it in that file without the prefix, and a file further up gets one diagnostic on the `include` line that leads to it (`in util.cudi line 6: ...`). A missing include file is shown on the line that names it. Saving a file rechecks the open documents that include it, its root, and the other open `.cudi`s of that root. Included files are parsed once per on-disk text and cached. An edit that changes only blank or comment lines is parsed again (for a fresh tree) but not compiled again: the last full compile's diagnostics move to the new line numbers. Any code line, and any change to a file the compile reaches through include or import (open buffer or disk), compiles again. Limits: cudc stops at the first error, so an error elsewhere in the root hides one in the `.cudi`. References and rename take in every `.cud` and `.cudi` next to the document (each occurrence kept only if it resolves to the same definition), completion offers the names the includes define, and `p.f` resolves struct fields when `p` is annotated with a struct or a pointer to one (`ptr[S]`, `own[S]`, `ref[S]`, `mut[S]`, `nown[S]`). On the kernel the first references request parses every include once (about 5 s); later ones take about 0.5 s. See tests/lsp for the scripted sessions (`tests/lsp/fsproj` for include files).

## Packages (Phase 7.4)
`cuditor pkg lock` / `cuditor pkg build` in a directory with a cuditor.toml. Dependencies come from a local registry directory (`<name>/<version>/cuditor.toml` and sources) and are pinned with SHA-256 content hashes in cuditor.lock; `build` verifies every hash before staging the sources into target/stage and compiling, so the same lock gives the same binary hash. See tests/pkg for fixture packages and a project.

Each package has a signed index, `<name>/index` (format v1): after the header `# cuditor index v1: version published yanked sha256`, one line per published version gives its publish time (Unix seconds, never decreasing), a yank flag (0/1) and its package hash. `<name>/index.sig` is an Ed25519 signature (128 hex digits) over `cuditor-index-v1 ` + sha256(name, newline, index), so every publish time and yank flag is signed and an index cannot be moved to another package. The project pins the registry's public key in cuditor.toml (`[registry]` `key = "<64 hex digits>"`, recorded in cuditor.lock as `registry_key`); `lock` and `build` refuse an index that is unsigned, edited or signed by another key, and package files that no longer match the index hash. `cuditor pkg publish --key SEEDFILE [--time UNIX] [DIR]` copies a package into the registry, appends it and re-signs; a published version never changes, and only the holder of the key that signed the current index can add to it. `cuditor pkg yank --key SEEDFILE NAME VERSION` sets the flag: `lock` never newly selects a yanked version (the error says how many matching versions were yanked), while `build` still stages one a cuditor.lock already selects, with a warning. Signatures are made and checked by the tools/ed25519.cud CLI (`hexsign`, `verify`: the kernel's verifier), which `cuditor pkg` builds to build/edsig. Dependency cooldowns use the signed publish times: with `[registry]` `cooldown_days = "N"` in cuditor.toml, `lock` does not newly select a version published less than N days (N × 86400 s) before `--now` (default: the current time); `cooldown_exempt = ["name", ...]` lists packages it does not apply to, for example to take an urgent fix at once. Like yanking, the cooldown only limits new selection: a cuditor.lock that already has a younger version still builds, and the lock does not record the time, so locks that select the same versions are byte-identical. If nothing is old enough the error says how many matching versions are inside the cooldown. Rollback protection: cuditor.lock (lock_version 2) records for each package the newest publish time and the number of yanked versions in the index it was made from (`index_newest`, `index_yanked`). Both only grow, so `build`, and a later `lock` while a cuditor.lock exists, refuse an index with a smaller value: an older index that is still validly signed, such as a stale mirror or a registry that rolled back a yank. This protects a project relative to the state it has seen; a first lock has nothing to compare with. A lock_version 1 lock must be relocked. `cuditor pkg vendor [DIR]` (default ./vendor) checks cuditor.lock as `build` does, copies exactly the locked versions and their signed indexes (byte for byte, so the signatures still verify) into a new directory, and checks the lock against the copy; `cuditor pkg --registry vendor build` then works offline and gives the same binary hash. A relock from a vendor directory only works while the resolution picks versions it holds. Not yet: fetching from a remote registry and key rotation.

**Trust on first use.** `cuditor pkg` checks every index signature against the `[registry] key` in cuditor.toml,
but it cannot tell whether that key is the registry's real key: whoever first writes it into cuditor.toml decides
what the first `cuditor pkg lock` trusts (the lock records it as `registry_key`). Get the key from the registry's
operator out of band and review changes to that line like any other code change. `build`, `stage` and `vendor`
compare the lock's `registry_key` with cuditor.toml's `[registry] key` before reading any index and refuse a
mismatch ("cuditor.lock was made with registry key ... but cuditor.toml has [registry] key ... (a registry key
change needs `cuditor pkg lock`)"), so changing the key always takes a deliberate relock.

**Key rotation (a manual process; there is no rotate command).** (1) The operator makes a new Ed25519 seed and
re-signs every `<name>/index` with it (`build/edsig hexsign` with the new seed, over the same `cuditor-index-v1 ` message
that publish signs), replacing each `index.sig`; the index text and publish times do not change, so rollback
protection is unaffected. (2) The operator publishes the new public key out of band. (3) Each project changes
`[registry] key` and runs `cuditor pkg lock` once, which records the new key. A registry has one `index.sig` per
package, so it cannot serve the old and the new key at once: projects that have not switched fail with "not
signed by the registry key" until they do, and a project that changed the key without relocking gets the
registry-key mismatch above. (4) The old seed is destroyed. Threshold-signed roles and a
transparency log are planned later (Master Plan V2).

**Migration to lock_version 2 (0.23.0).** cuditor.lock is now `lock_version = "2"` (rollback protection records
`index_newest` and `index_yanked` per package). `build`, `stage` and `vendor` refuse a version 1 lock with
"cuditor.lock is lock_version 1; this cuditor pkg writes 2 (rollback protection): run `cuditor pkg lock`". Run
`cuditor pkg lock` once per project and review the new lock (a fresh lock picks versions by the usual rules,
so newer published versions can be selected).

## Debug info (Phase 7.3)
`cudc -g` emits DWARF 4 line tables and subprogram DIEs for the kernel; `.Lfsd<n>` labels mark each statement and the line program uses `fixed_advance_pc` label differences, so fas and GNU as produce the same object. `-g` does not change the code: a function's markers are taken out of its output while the `--fs-*` passes run and put back in their slots afterwards (before inv234 the passes ended their windows and SSA blocks at them, and the kernel's `--fs-ssa` text grew by 0x110 bytes); dwarf/image-unchanged-by-g requires memimg's `SAME` line. fld keeps `.debug_*` as non-alloc sections after the loaded segments. To debug: boot with `-gdb tcp::PORT`, read the slide from the `KASLR: kernel image at ... (slide 0x...)` serial line, then in gdb `symbol-file -o 0x<slide> build/dwarf/kernel.elf`, `target remote :PORT`, `hbreak schedule`. Line info only so far.

## Built-in linker (Phase 7.2)
`build/fld` (tools/fld.cud): `fld [--format exec|kernel|pe] [--base ADDR] [-e SYM] [--subsystem N] [--image-base ADDR] -o OUT in.o...`.
- `exec`: GNU ld's default static layout (headers R at base, .text RX at base+0x1000, .rodata R on the next page, .data/.bss RW at next page + offset remainder, .bss end aligned to 8, PT_GNU_STACK RW); hosted programs use `--base 0x100000000000`. Images are laid out at 0 and the base is added only while bytes are written (fld itself runs at the hosted base, whose runtime would read integers in its own heap range as objects).
- `kernel`: the linker.ld layout built in (linker.ld and tools/krel.py stay as the reference that tests/fld/run.sh compares against); the .krel table (u64 `offset_from_KBASE | kind << 56`, kinds as in the KASLR section) is collected during relocation of high-half sections and appended as the last R PT_LOAD; its size is counted first, so `__krel_end`/`__kernel_phys_end` are final before any byte is written. No ELF relocation sections are emitted.
- `pe`: PE32+ EFI application, SectionAlignment 0x1000, FileAlignment 0x200, image base 0x10000000, subsystem 10, DllCharacteristics 0x160; .text/.rdata/.data(+bss), a .reloc DIR64 table when there are R_X86_64_64 sites (the loader has none).
- Build bootstrap: binutils links only the seed (stage2, and stage2-built fas/fld); build.sh then checks self-built fas/fld reproduce stage3 byte-for-byte.

## Buddy allocator (Phase 8)
Per-order free bitmaps (4 KiB..4 MiB) on top of the authoritative `frame_bits` map in `examples/kernel/mm.cudi`: allocation takes the lowest valid block of the smallest sufficient order and splits it; frees coalesce with free buddies. Stale entries (frames grabbed by direct `frame_bits` edits) are detected on take and dropped, so a double allocation is impossible; an empty map triggers one rebuild from `frame_bits`. `buddy_test` checks alignment, odd-size tails, coalescing back to the starting 4 MiB block count and zero leaks on every boot. Unsafe counts unchanged.

## vmalloc (Phase 8)
Big-heap VA comes from a coalescing first-fit free list of ranges (each with a top guard page); freed ranges are reused. `vmalloc_test` runs 2000 alloc/free cycles with bounded VA growth and no frame leaks. The bounds-overhead benchmark in `tests/bounds/run.sh` interleaves checked/unchecked runs, alternating which goes first each round, in 21 pairs of 3 rounds each and takes the median of the 21 per-pair ratios (best checked / best unchecked within the pair; the runs of a pair are close in time, so they see the same load, and the median ignores outlier pairs). Single-run pairs were tried first and were too noisy on the box (medians from 0.997 to 1.067 with identical code); best of 3 per pair measured 1.009-1.023. Before that it compared the best checked run with the best unchecked run: best of 7 until inv138, where box load gave 6.7% with byte-identical code, then best of 21 until inv156, where one fast unchecked run (286 ms against 287-334 ms in the ten gates before) gave 6.95%. The 5% limit is unchanged.

## PCID (Phase 8)
The shootdown vector (VEC_TLB 0xF0) gets its IDT gate before the first `sti`, together with the timer, PIT and spurious gates: after kexec the successor's LAPIC can still hold a VEC_TLB latched while the previous kernel had interrupts off (answered by `tlb_poll`, never delivered). `sys_kexec` latches one on purpose so the boot tests check that the new kernel handles it (`TLB IPI: 1 stale shootdown IPI(s) ...`).

Per-CPU PCID slots (1..63, from the PML4 frame) let a context switch keep TLB entries when the slot still belongs to the incoming address space; any user shootdown, `user_unmap` or address-space teardown forgets the slot on all CPUs. Enabled only when CPUID reports PCID; not exercised under QEMU TCG (no PCID), so only the bookkeeping is boot-tested.

## x2APIC (Phase 8)
When CPUID offers it, every CPU runs its local APIC in x2APIC mode. Register access goes through MSRs behind the old xAPIC offset interface; IPIs are one 64-bit ICR write to MSR 0x830 with the destination taken from a per-CPU copy of the ICR-high value. Tested on every boot under QEMU (BIOS, UEFI, kexec).

## Hardware drivers (Phase 8)
All device register access goes through checked accessors in `mmio.cudi` that only allow registered MMIO/DMA windows and port ranges (others panic). Since perf-0256, windows made by `dma_alloc` are marked as DMA RAM (`mmio_dma`). `dma_range_ok(a, n)` is 1 only when the whole range lies in one such window (computed without overflow, re-reading the table each call, so windows dropped by restoring `mmio_n` are not used). `net_sum` uses 8-byte reads for such ranges: aligned `mmio_rd(a, 8)`, or for unaligned addresses two aligned 8-byte reads inside the same DMA window combined by shifts, with a byte tail. `vn_send` copies the frame with `dma_copy`, which writes 8-byte chunks with aligned 8-byte stores or, when 2-aligned, four 2-byte stores. Since the review fix, a destination that is not 8-byte aligned (the virtio-net transmit copy writes at offset 10) is first brought to 8-byte alignment by a checked byte prefix, so the rest is stored with single aligned 8-byte stores. Every bulk access repeats the range check and goes through the existing checked `mmio_rd`/`mmio_wr`, so unregistered memory still panics and no unsafe operation is added (kernel unsafe report unchanged, 169 / 0 / 660 / 7). Ranges that are not wholly inside one DMA window, including ranges spanning adjacent windows and device windows, keep the original byte loops. Device-register access widths are unchanged. Host test: `tests/dmabulk/run.sh` (20 checks: the differential test under five backends, plus three window-check panic cases per backend). It checks sentinel bytes around every copy, every byte of overlapping copies, 65,535-byte ranges, DMA slots reused for device windows, and unchanged destinations after refused copies. `tests/dmabulk/dmabulk.cud bench` times the checksum and the virtio-style copy on request. NVMe and AHCI are read-only (identify + read; NVMe I/O completions arrive on MSI-X vector 0x53 and sleeping readers are woken by it, polled before the scheduler runs or with interrupts off; AHCI command completions arrive on MSI vector 0x54 the same way), xHCI enumerates one device (device and configuration descriptors) and configures a HID boot keyboard (SET_CONFIGURATION, SET_PROTOCOL(boot), SET_IDLE(0); then Configure Endpoint for its interrupt IN endpoint and polled boot reports decoded to text; then MSI-X vector 0x52 delivers reports and the keys are pushed into the tty, so the shell reads USB key presses (the interrupter is enabled before the polled phase's leftovers are drained, since an event posted with interrupts off leaves Event Handler Busy set and blocks every later MSI-X; fixed in inv230); stays polled when interrupt remapping is on), e1000 and virtio-net exchange an ARP request/reply and then an ICMP echo with the QEMU gateway (checksums and payload checked), then serve one UDP echo on port 7 that the test sends through a QEMU hostfwd port. Tested by `tests/os/drivers.sh`, which checks the disk images are unchanged.

## Framebuffer console (Phase 8)
The loader keeps a firmware RGBX/BGRX GOP mode of at least 1024x768; from a smaller mode or a non-linear format it sets a 1024x768 GOP mode when offered. The kernel keeps two cell grids (wanted and drawn) and draws only changed cells; scrolling never reads the framebuffer. The boot tests decode the screen and check the console's consistency line above KERNEL OK.


## Desktop graphics (screen step 1)
examples/kernel/gfx.cudi draws into a back buffer in ordinary memory (`gfx_buf`, u32 per pixel, up to 2560x1600 and at most 4,194,304 pixels)
and copies only the damaged bounding box to the screen (`gfx_present`). Every framebuffer store, from the console
and from gfx, goes through `fb_px` in console.cudi, which drops any offset outside the mapped pitch x height bytes;
gfx itself has no unsafe code. Colours are 0xRRGGBB; `gfx_px` converts them to the framebuffer's byte order
(BGRX: byte 0 is blue, the same number; RGBX swaps red and blue). The byte order comes from the GOP pixel format
(UEFI loader) or the multiboot2 red field position (16 = BGRX, 0 = RGBX). `incudela.desktop` on the command line turns
it on; console text then goes to serial only. tests/os/desktop.sh reads the desktop's text rows back from a QEMU
screendump and checks the colour bars pixel by pixel. Step 2 adds a terminal in the back buffer (a cell grid at a pixel origin, scrolled
by moving back-buffer rows); it opens on the text console's last rows and receives console text from then on. Step 3 adds input.cudi: PS/2 mouse packets and keyboard scan codes go into one event queue (the
shared PS/2 handler sorts bytes by the controller's aux bit; port access only through `ps2_io`), and the desktop moves
an arrow cursor drawn over the back buffer. Step 4 adds wm.cudi, the compositor: a window list with a z-order (the
terminal is window 0, full width under the labels; About and Help float over it), and nothing draws into a window
directly. A change marks a rectangle and `wm_paint` rebuilds it from the models inside a clip rectangle (`gfx_clip`,
honoured by `gfx_fill` and `gfx_char`): desktop background, each intersecting window bottom to top (title bar,
edge, content; the terminal's content is drawn from its cells, so text under another window stays hidden), then
the cursor. A left click raises and focuses the topmost window under the cursor; pressing on a floating window's
title bar drags it. In compositor mode the terminal repaints through `wm_paint` instead of drawing or scrolling
pixels itself. Step 5 adds appwin.cudi: a program whose sealed manifest declares `gfx` may open one window (sys 431,
at most 320 x 160 then; desktop-0261: see below) and fill rectangles (432) and draw text (433) in it; the kernel keeps the pixels in its own canvas,
clips every call to it, and only the opening process may draw (any other handle or process: EBADF). The compositor
shows the canvas as one more window, which outlives the program. Without `gfx` the call never gets past the
syscall boundary (EACCES, logged by cap_sys_deny). Desktop mode runs gfxdeny (caps(fs)) and gfxapp (caps(gfx))
before the desktop starts. Step 6 adds the desktop shell, panel.cudi: a 32-pixel taskbar along the bottom (the
terminal ends above it, 128x37 cells) with a Forge button that opens a launcher listing every window, and one button
per window, the focused one highlighted. `wm_paint` draws the taskbar and an open launcher after the windows, so they
are always on top, and windows are dragged only above it. A press on a window's button raises and focuses it; on the
focused window's button it minimizes it (`wm_hid`: not drawn, not hit; focus moves to the topmost visible window).
Choosing a launcher entry restores and raises that window and closes the menu; a press anywhere else closes the menu.
Every focus change repaints the taskbar. The shell is kernel code for now; a user-space shell and event delivery to
apps are later Desktop-track items.
Several larger program windows (desktop-0261, commit 1). appwin.cudi now keeps up to `APP_N` = 4 program windows
system-wide, each up to 960x688 pixels, in one canvas pool of 480000 pixels (1048576 since desktop-0262) (`app_buf`): a window owns one contiguous
range (`app_off`, `app_cap`) found first-fit, so the pool bounds the total area (ENOMEM when no gap fits, EBUSY when
all 4 slots are open). The handle is the slot + 1 and only the opening process may use it (`app_slot`; EBADF
otherwise). Canvas writes (fill, text) and the compositor's `app_blit` all run under `wm_lock`. When a program
exits, `proc_exit` calls `app_proc_exit`, which clears the owner: the window stays with what it drew. The
compositor adds one `WM_APP` window per program window (`wm_add_app`, first position by slot, kept on screen);
a window opened while the desktop runs is added by the desktop input loop (`wm_attach`), so compositor state keeps
one writer.
Input events for program windows (desktop-0261, commit 2). While the desktop input loop runs, keyboard and mouse
input over the focused window goes to that window's program when it is a program window whose owner still runs
(`wm_app_focus`): `wm_key` turns scan codes into `WEV_KEY` events (`app_key`: characters with shift, ctrl+letter
as 1..26, `KEY_` codes for the 0xE0 keys; releases and modifiers are taken but not queued), `wm_moved` sends
`WEV_MOVE` over the content, and `wm_button` sends `WEV_DOWN`/`WEV_UP` for button changes over the content (a press
the program took also gets its release; title-bar presses stay with the compositor). Coordinates are content pixels.
Each window has a 64-event queue under the leaf lock `app_evlock` (full: dropped and counted). The owner reads it
with sys 434 `win_event` (never blocks) and asks for a repaint with sys 435 `win_present`; both need `gfx` and the
caller's own handle, so a program can neither read nor inject another's input. Keys go to the kernel desktop only
when no running program's window has the focus. At the end of the input window (now 60 s) `app_settle` waits up to 5
s until every running program has taken its events and asked again, then the `apps:` line reports the totals.
Closing and resizing (desktop-0261, commit 3). Program windows, About and Help draw a close box at the right of the
title bar. A press on it neither raises nor drags: a running program gets `WEV_CLOSE` and decides (sys 436
`win_close` releases the window and its canvas range; the input loop's `wm_attach` then closes the compositor
window), while a window whose program exited, About and Help close at once (`wm_hid` 2: not drawn, not hit, no
taskbar button; About and Help stay in the launcher, which reopens them). A running program's window has a
three-dot grip in its bottom-right 12x12 corner: pressing it raises the window and starts a resize; moves draw a
2-pixel outline (`wm_overlay`, drawn by `wm_paint`; only the outline's border is repainted), clamped to 64x32 ..
960x688 content and the screen above the taskbar; the release calls `app_resize`, which relays the canvas in its
own range when it fits, grows it in place when the pool after it is free, or moves it to a free gap (`app_relayout`
copies forward or backward so an in-place move never overwrites a pixel before reading it); with no room the
window keeps its size. The program gets `WEV_RESIZE` with the new content size and redraws. The taskbar and the
launcher number their buttons and entries over the listed windows, so with nothing closed the layout is unchanged.
Interactive sample (desktop-0261, commit 4). Desktop mode starts `deskpad` (caps(gfx) only) after gfxapp and lxfb
and does not wait for it (`app_start`); the boot waits at most 10 s for its two windows, which the compositor shows
at their slot positions (20,400 and 20,640). tests/os/desktop.sh drives it through the PS/2 monitor commands: a
click focuses it and is delivered at content 179,84; five keys give the text `Hi!`; the close box of "Close me"
reaches the program, which closes that window; a grip drag resizes Deskpad to 455x245 and it redraws; a second
click lands at 409,144. The screendump must show the caret, the marker, the status bar along the new bottom edge
and terminal where "Close me" was.
Native file saving (desktop-0264, commit 1). New syscalls (nfs.cudi; fs capability) open, create, write, save, rename
and delete files through a /data directory handle. Every change needs the same writable wdir grant the Linux layer
uses, honors grant revocation, and refuses the ESP, /obj, read-only handles, reserved names and paths outside the
directory. fs_save (441) replaces a whole file of up to 64 KiB in one commit; fs_info (442) describes a handle and
rewinds a directory. ulib.cudi wraps them. examples/user/fstest.cud checks these calls in its sandbox during the
existing os/lxwrite boot, which also verifies that bytes outside the Incudela partition are unchanged.

Native text editor (desktop-0264, commit 2). examples/user/editor.cud (caps gfx, fs) edits up to 8192 bytes of
multiline text with cursor movement, New, Open, Ctrl+S Save and Save as, and warns before discarding unsaved changes;
read-only documents stay read-only. The desktop launcher starts files and editor in a sandbox (desklaunch.cudi) with
only their manifest grants and no root capability. Program windows grow from 4 to 8 so the file manager and editor fit
beside the other apps.

Native file manager (desktop-0264, commit 3). examples/user/files.cud (caps gfx, fs) browses only its granted
directories: writable /data and read-only /efi/incudela/docs. It enters subdirectories, goes back up no further than
the granted directory, and creates, renames and deletes files (with confirmation) in a writable directory. Opening a
file uses sys 443 doc_open, which starts the text editor with no more rights than the file manager held; a read-only
ESP document gives the editor only that file.

Desktop at full GOP resolution (desktop-0265, commit 1). examples/kernel/gfx.cudi raises the back buffer from 1024x768
to 4,194,304 pixels (16 MiB, up to 2560x1600, covering 1280x800, 1920x1080 and 2560x1440) and raises TERM_MAX to 32768
cells so the desktop terminal fills the screen. examples/efi/loader.cud keeps the firmware's native GOP mode whenever
it is RGBX/BGRX and at least 1024x768, switching to 1024x768 only from smaller firmware modes such as 800x600.
The current OVMF default is 1280x800, taken from the VGA EDID.

Large 16x32 desktop and console font (desktop-0265, commit 2). incudela.font=large (or incudela.font=2x) scales the
8x16 bitmap font 2x to 16x32 across the framebuffer console (console.cudi), desktop terminal and header (gfx.cudi),
window title bars, close/maximize boxes, About/Help text (wm.cudi), and taskbar/launcher menu (panel.cudi), while
leaving the default 8x16 layout pixel-identical.

USB HID keyboard and mouse/tablet input for the desktop (desktop-0265, commit 3). xhci.cudi now scans all connected
root ports to configure up to one HID boot keyboard (ring 2) and one HID boot mouse or absolute HID tablet (ring 3,
supporting QEMU qemu-xhci with usb-kbd, usb-mouse, and usb-tablet), skips the blocking 8s shell keyboard poll in
desktop boots, translates full USB HID keyboard reports (modifiers, arrows/Home/End/Delete, and key releases) to PS/2
set-1 scan codes when ev_on is set, and feeds relative/absolute pointer reports to input.cudi (EV_MOVE, EV_ABS,
EV_BUTTON) over MSI-X vector 0x52 with a polled fallback (xh_poll_desktop) when MSI-X is unavailable.

Driver-test log retention and freeze accounting (desktop-0265, commit 8): tests/os/drivers.sh writes serial, keyboard, UDP, QEMU, and timestamped diagnostic output directly to build/os from startup. tests/os/drivers_support.py flushes diagnostics continuously and keeps a unique failure directory on failed checks, early exits, and HUP, INT, or TERM; a second copy is kept in TREE-notes/drivers-failures/. Every wait rechecks the serial log before declaring a marker absent. Keyboard, UDP, main-loop, and QEMU waits exclude only host-freeze gaps of at least 5 seconds, leaving 1 second of each such gap counted, as in tests/os/frozen.sh. The existing limits remain 110 seconds per helper wait, 120 and 90 seconds for the main waits, and 240 seconds for QEMU. All checks remain, markers that never appear still fail, and the test does not restart automatically.

D5 fallback GOP test PCI fix (desktop-0265, commit 7): the 800x600 VGA device in os/bootpol-config-strict now uses an automatically assigned PCI address. With -vga none, virtio-blk-pci takes PCI slot 1, so pinning VGA to addr=0x1 made QEMU exit before booting. All checks remain unchanged.

Strict UEFI GOP native-mode and mode-switching checks (desktop-0265, commit 6). os/efi-loader-gpt now requires OVMF's
default native 1280x800 mode to be kept. The existing short os/bootpol-config-strict boot starts OVMF at 800x600 (-vga
none -device VGA,xres=800,yres=600) and requires the loader to switch to 1024x768, retaining every boot-policy
check. tests/os/gop-check.py checks the loader message, every kernel console generation, the default 8x16 font,
framebuffer text and complete screendump dimensions, and reports a mismatch as a failure of the same boot result. No
additional QEMU boot is needed.

D5 1280x800 boot uses the multiboot2 framebuffer request (desktop-0265, commit 5). The fourth boot patches only its ISO kernel copy's multiboot2 framebuffer request from 1024x768 to 1280x800, because GRUB keeps the kernel request and ignores gfxmode/gfxpayload for that payload. It waits for desktop: gfx 1280x800 before mouse input, closes Close me so KERNEL OK is visible, and the boot harness also decodes the 16x32 large font.

High-resolution, large-font and USB HID desktop boot check (desktop-0265, commit 4). tests/os/desktop.sh adds a fourth
live boot at 1280x800 with incudela.font=large and qemu-xhci + usb-kbd + usb-mouse, checking serial markers (1280x800,
16x32 font, xHCI keyboard/mouse MSI-X, non-zero USB HID key/pointer/IRQ counts, launcher open and Shut down) and
1280x800 screendump pixels (colour bars, 48px taskbar, large Start button) while keeping os/desktop as one test
result.

Desktop input/WM ordering, final KERNEL OK present, and boot pacing (desktop-0264, commit 5). `desktop_input()` checks
`app_pend` before `ev_pop()` so queued input never starves `wm_attach()`; `wm_button()` returns after `pn_press()` consumes
a launcher click; `kernel.cud` presents `KERN_OK_MSG` via `gfx_putc` before emitting it on COM1 so the screendump sees the
final console row; `tests/os/boot.cud` adds `waitfor#N:TEXT` and `tests/os/desktop.sh` paces all three boots, sets
`FORGE_BOOT_NO_RETRY=1` on `desktop-files`, and closes `Close me` before shutdown.

File manager and text editor in the desktop launcher (desktop-0264, commit 4). examples/apps/desktop.lst adds Start
files and Start editor to the launcher; existing launcher coordinates in os/desktop move up by 48 pixels. A third live
os/desktop boot with an explicitly created Incudela FS partition creates, renames, opens, edits, saves, reopens and
deletes files, checks the unsaved-changes warning and read-only refusals, and reads the saved files back from the disk
image. The sandboxed launcher now reserves fd 3 while installing manifest grants, so the first grant is placed at fd 4
instead of being discarded with the root capability.

Terminal in the launcher (desktop-0263, commit 3): desktop.lst lists deskpad and term; the live os/desktop boot
drives term end to end (sh output, a capability refusal inside the terminal, scrollback, close and reap).
Native terminal (desktop-0263, commit 2). examples/user/term.cud is an ordinary sealed program (caps gfx, ipc, spawn,
fs). It creates a channel, closes its fds 0 and 1 and dup's the far end into them (dup takes the lowest free fd),
forks, and the child closes the other descriptors and execs /efi/incudela/bin/sh; the parent closes its copies of
the far end, so when sh and its children exit the terminal's polls see EPIPE. fd 2 stays the console and carries
the terminal's log and a copy of every finished line ("term| ..."). The loop polls the channel with 0-byte reads
(no blocking), draws at most 2048 bytes of output per pass into a 256-row ring (rows of up to 120 cells, wrapped at
the current width), takes window events (keys, resize, close) and yields when idle. Exec narrows capabilities to
the intersection, so sh in a terminal holds fs, spawn and ipc only; drv, kexec, probe, ktest and grant builtins
fail with EACCES there. Closing the window closes the channel; sh treats a 0-byte read at the start of a line as end
of input and exits, and the terminal reaps it.
Channel byte streams (desktop-0263, commit 1). A channel end is also a byte stream for read(2) and write(2):
`chan_write` sends the bytes as messages of at most CH_MSG (64) bytes through `sys_chan_send` (so the rights,
blocking and EPIPE rules are the channel's), and `chan_read` takes up to 64 bytes from the oldest message, leaving
the rest of a partly read message at the head of the ring. A 0-byte read is a non-blocking poll: the queued byte
count, or EPIPE when nothing is queued and the peer end is closed; a blocking read returns 0 at end of stream. A
message that carries a handle is refused (EINVAL) and stays queued for `recv`. No capability is involved beyond
holding the endpoint: creating channels still needs `ipc`.
Per-fd SMP close synchronization (desktop-0262, commit 4). Per-fd active I/O tracking in lx_sync_enter/lx_sync_leave (per-procs[]-slot lx_fd_io[] + lx_io_all[] side tables) so close/dup2 in multithreaded Linux processes only returns EBUSY when the target fd (or a multi-fd ppoll) is active, fixing spurious EBUSY starvation in lxpthread under -O0.

Test ordering (desktop-0262, commit 4). tests/lxapps/run.sh is run_tests.sh item 70 (lane S, last), not part of
t_testblocks: its host app runs need the pinned binaries in GLIBC_CACHE, which the lane S builds fill, and with
LXAPPS_SRC set to the pinned tarballs it fails when they are missing (see docs/linux-compat.md).
Maximize and Alt+Tab (desktop-0262, commit 3). A running program's window draws a maximize box (15x14 at
x+w-34, left of the close box). Pressing it raises the window and calls `wm_max_toggle`: not maximized, it saves
the rectangle in `wm_sx..wm_sh` and asks `app_resize` for min(960, width-2) x min(688, taskbar top-17) content,
centred above the taskbar (962x705 at 31,15 on 1024x768); maximized, it restores the saved rectangle. Either way the
old rectangle is repainted and the program gets WEV_RESIZE; a full pool refuses with `wm: maximize refused`. A grip
resize clears the maximized state. The canvas pool (`app_buf`) is 1048576 pixels (4 MiB) so a 660480-pixel
maximized canvas fits beside the others. Alt+Tab (`wm_alt_tab`, before `wm_key` in the desktop loop): Alt press
and release and a Tab while Alt is held are kept by the compositor; the Tab raises and focuses the lowest visible
window other than the terminal and the focused one, so repeated presses cycle.
Launcher programs and taskbar overflow (desktop-0262, commit 2). At desktop start `pn_load_apps` reads
`\EFI\Incudela\apps\desktop.lst` (from examples/apps/desktop.lst): up to 4 program names, each 1-15 bytes of
a-z 0-9 - _, blank lines and # comments skipped. The launcher's entries are the listed windows, one "Start <name>"
per program, then Shut down in a live session. Choosing a Start entry only records it (`pn_want`); the desktop
loop then reads \EFI\Incudela\bin\<name> and spawns it with `app_launch` (sealed, under the capabilities in its
own seal), outside the press handling, and its windows arrive through `wm_attach` like any program's. A missing
or refused program prints `shell: <name> could not start` and the desktop goes on. Taskbar buttons (`pn_bw`) are
200 pixels while every listed window's button fits from x 96, otherwise (width - 96) / n - 8, at least 48.
Live session (desktop-0262, commit 1). The desktop input loop used to be a boot-time window (60 s, or until a left
press, its release and a key the kernel kept). With `incudela.live` next to `incudela.desktop` on the command line
it has no time limit and no ending key: the launcher gets a last entry, Shut down (`pn_live`), and choosing it sets
`pn_quit`, which ends the loop; the session summary, KERNEL OK and the usual exit follow. tests/os/desktop.sh boots
this mode a second time (one result).
Desktop log lines (desktop-0261). dt_log_begin (input.cudi) saves interrupts and takes con_lock, and dt_log_end
releases it and restores interrupts; only console printing happens in between. input.cudi, wm.cudi, panel.cudi and
appwin.cudi write every desktop line this way. con_write_user takes the same lock for a whole program write, so
neither can split the other. The lock is released before wm_button handling repaints and before app_push sends an
event. Lock order is unchanged (con_lock -> wm_lock). wm_name only prints and is called inside these regions.
In desktop mode the same lock covers the transition: kernel.cud takes con_lock before fb_consistent() and releases it
after the framebuffer report; desktop_show takes it from its start until gfx_on is set and its line is written, then
releases it before desktop_input. KERNEL OK and debug-exit are written under it in desktop mode. Other boot modes are
unchanged.
Desktop interrupts and compositor lock (desktop-0257, reported by REA from its Kiln work). `cli()` before the
`fb_consistent()` check at the end of boot stayed in effect through `desktop_show()` and `desktop_input()`, so CPU 0
ran the whole desktop session with IF=0. NVMe MSI-X (`VEC_NVME`) is routed to CPU 0, so a disk read on another CPU
that did not find its completion on `nv_reap()`'s first phase check slept on `nv_wq` and was never woken. The console check now uses `irq_save()` to disable interrupts, and `irq_restore()` restores the previous state after the console check and before `desktop_show()`; the IDT, LAPIC and handlers have been running since
`after_overflow`. `desktop_input()` reads RFLAGS and panics unless IF is set, printing
`desktop: interrupts enabled on the desktop cpu`, which tests/os/desktop.sh requires. The compositor's shared
drawing state (clip rectangle, damage box, back buffer) is guarded by the leaf lock `wm_lock`, taken with
`irq_save`/`irq_restore` by `wm_paint()` and `gfx_present()`: console output from another CPU repaints the terminal
through `wm_paint()`. `app_blit()` reads only from `wm_paint()`, so the lock covers it and `gfx_clip()`; it also
snapshots the clip once, because each bound read its clip global twice and a clip reset between the two reads
could make `yy - y` underflow. Lock order is con_lock -> wm_lock; nothing under wm_lock takes another lock or
blocks. `panic()` and `forge_bounds_fail()` clear `gfx_on` so a failure inside a wm_lock section reports on serial
and the framebuffer console instead of waiting for its own lock. The `desktop: input ready` line is printed under
con_lock. `tests/desktop-irq/run.sh` checks these in the sources on the host and runs deterministic paint, blit and present interleavings with the extracted kernel functions. Kernel unsafe report: 169 functions,
659 ops (one fewer than before: the console check reuses `irq_save()` and `irq_restore()`), 7 top-level asm blocks. Not yet booted in QEMU.

## Graphics modes (planned, docs only)
Plan only, approved by Kyle on 2026-12-30; nothing here is implemented. The Desktop and apps track in
[BUILD_PLAN.md](BUILD_PLAN.md#graphics-modes-planned-docs-only) records system-wide Performance, Balanced and
Quality modes with an optional per-game override. Performance lowers resolution and effects and favors the game
for CPU time; Balanced aims for steady frame rates with good visuals; Quality raises resolution, anti-aliasing
and effects. Separately, a user can choose a per-game graphics API where the game supports it: Vulkan (primary),
OpenGL, or DirectX 11/12 through translation (DXVK, VKD3D-Proton). For third-party games the OS mostly controls
resolution, upscaling, frame limits and resource priority; shadows and textures usually stay in-game. This builds
on the desktop graphics above and needs a Wayland/X11 graphics layer and GPU drivers first; Windows games also
need a Windows compatibility layer. The current execution order is unchanged.

## Linux evdev input (L1)
examples/kernel/lxevdev.cudi turns desktop input events into Linux `struct input_event` records on
`/dev/input/event0` (keyboard), `event1` (mouse) and `event2` (tablet). desktop_input feeds each popped event
through `lxev_feed` before the compositor consumes it. Delivery in a desktop session requires the reader to own
the focused `/dev/fb0` window (`lxfb_pid`). Each open description has its own 64-event queue. Blocking reads and
poll/select/epoll wait on `sock_poll_wq`, woken when a queue gains an event. Grants are manifest `dev` lines.
No `@unsafe` code is added. See [linux-compat.md](linux-compat.md#linux-evdev-input-l1).

## Linux /dev/fb0 window (graphics-0258)
The first step of the Wayland/X11 graphics layer: examples/kernel/lxfb.cudi gives Linux programs in the
compatibility sandbox a `/dev/fb0` device. Its pixels are one 320x240 XRGB8888 surface in kernel memory
(`lxfb_buf`), never the real framebuffer; once a program has opened the device, the compositor shows the surface as
one more window (wm.cudi `WM_LXFB`, "Linux /dev/fb0 (glibc)", at 690,140), drawn by `lxfb_blit` from inside
`wm_paint` like `app_blit` (clip read once, under `wm_lock`). Every store into the surface (write, pwrite64, a
present) takes `wm_lock` with interrupts saved, in chunks of at most 512 bytes copied from user memory first, so
no user copy happens under the lock; the shadow table has its own leaf lock `lxfb_lock`, never held across a
copy. Access is a capability (manifest `dev /dev/fb0`, an `F_FB` handle); a shared writable mapping is
ordinary anonymous memory presented into the surface on pan, vsync wait, munmap, exec and exit, so no kernel page
is mapped to user space and nothing on the device is executable. No unsafe code: the kernel unsafe report stays
169 functions, 659 ops, 7 top-level asm blocks. See [linux-compat.md](linux-compat.md#linux-devfb0-graphics-0258).
In desktop mode the kernel runs the sealed launcher `lxfbrun` (caps fs, spawn) before the desktop starts; it grants
/efi/incudela/lib and /dev/fb0 and execs the glibc program `lxfb` in the compatibility sandbox, which draws its test
pattern, so the desktop starts with five windows (tests/os/desktop.sh checks the window pixel by pixel).

## Linux shared memory (linux-shm-0259)
The second step of the Wayland/X11 graphics layer: examples/kernel/lxshm.cudi gives Linux programs in the
compatibility sandbox `memfd_create` objects whose pages are really shared. An object is a table slot (16 slots)
with up to 1024 frames (4 MiB; 16 MiB in all), its seals, size and four counters: open file descriptions
(`nfile`), mapping PTEs (`nmap`), writable-allowed mapping PTEs (`nwmap`, for the F_SEAL_WRITE EBUSY rule) and
copies in progress (`io`). A MAP_SHARED map installs the object's own frames with PTE software bits 52-56 set to
the slot index + 1 (bit 57 marks a map that F_SEAL_WRITE forced read-only). The existing page-table walkers
consult those bits instead of freeing or copying: `clone_tbl` (fork) copies the PTE and increments `nmap`
(`lxshm_pte_dup`), `as_free_level` (exec, exit) and `user_unmap` (munmap, MAP_FIXED replacement) decrement it
(`lxshm_frame_release` / `lxshm_unmap_pte`, with the usual shootdown), and `file_put` decrements `nfile`. The
slot and its frames are freed when `nfile` and `nmap` are both zero. One leaf lock (`lxshm_lk`) guards the
table; it is never held across a user copy or a frame allocation, and a resize that would drop mapped or busy pages
is EBUSY rather than waiting. Access is a capability (manifest `dev /dev/shm`, an `F_SHMG` handle, gr_use);
PROT_EXEC and MFD_EXEC are refused and pages are always NX, so the strict W^X rules hold. No unsafe code: the kernel
unsafe report stays 169 functions, 659 ops, 7 top-level asm blocks. See
[linux-compat.md](linux-compat.md#linux-shared-memory-memfd_create-linux-shm-0259).
The boot test runs the glibc client `lxshm` under its manifest (77 checks, including a 64 KiB buffer passed between
two processes over SCM_RIGHTS) and `lxshmdeny` without the grant; tests/os/run.sh checks the kernel's free lines.

## Security fix: user-copy validation (after 8.8)

`copy_user` / `copy_str_user` (cpux.cudi) now enforce the user range themselves: every operand below
USER_TOP must lie wholly below it (overflow-safe `va + n`), at least one operand must be a user
address (a kernel/HHDM pointer passed as the user side returns -14), and `copy_str_user` re-checks
each byte address so a string cannot run past USER_TOP. Call sites in sys_wait, sys_getargs,
sys_stat and drv recv/reply also check `user_ptr_ok` explicitly. sys_mmap maps before consuming VA
and rolls back partial maps on ENOMEM; sys_chan_create drops both fds and the channel when the fd
copy faults; sys_chan_recv touches the user buffer and handle slot (with zeros) before dequeuing.
Boot self-test `uaccess_test` probes the helpers, sys_open and sys_stat with kernel pointers and
expects EFAULT ("uaccess: 9 kernel-pointer probes -> EFAULT").

## Security fix 2: ELF bounds, wait/recv/munmap error paths

elf_load checks `off > len or fsz > len - off` and `va >= USER_TOP or msz > USER_TOP - va` (no
wrapping sums), caps PT_LOAD memory at 64 MiB per image (ELF_MAX_MAP) and allocates with
frame_try_alloc so exhaustion fails the load instead of panicking. sys_wait copies the status before
proc_destroy and puts the zombie back on EFAULT. drv recv (405) returns a TAKEN request to POSTED when
the copy faults. munmap refuses (EPERM) ranges overlapping the driver's DMA region, which stays pinned
until the process exits. chan_recv reserves its fd slot before dequeuing. Boot test
`user_elf_bounds_test` feeds 5 malformed headers and checks refusal, the reject counter and no frame leak.
drv 403 returns a non-identity IOVA when VT-d translation is on, so the user-mode virtio driver programs a confined bus address; without a remapping unit it still returns the host physical address.
## Incudela FS (Phase 8)
The only writable filesystem. It exists only on a GPT partition with the Forge type GUID, created explicitly with `tools/incudela-part.cud` (`create ... --yes-add-incudela-partition`; incudela-part.py is the reference). The kernel validates the GPT, claims only that LBA range on NVMe, and every write outside it is refused. Tested by `tests/os/forgefs.sh`: no partition means no writes; with one, files persist across reboots and every byte outside the partition stays identical.

**Syscall pointer validation (9.0):** every syscall taking a user pointer returns EFAULT for pointers outside [0, USER_TOP) or straddling USER_TOP, without consuming state (messages, zombies). `chan_send` returns EINVAL for n==0 or n>CH_MSG and EFAULT for a bad buffer. Covered by `badptr` in tests/os, and by the seeded fuzzer `sysfuzz` (random arguments to the base, fs and ipc syscalls; undeclared capabilities `EACCES`; unknown numbers `ENOSYS`). The item 7 batch 2 soak harness (`syssoak`) runs `sysfuzz` across many seeds and records the results (`tools/syssoak.cud`, `os/syssoak`). Item 7 batch 3 adds ktest-gated `kmalloc` fault injection (syscall 408 `b=2/3/4`, still disabled unless `ktest_hooks` is armed) and `os/sysfault`. Item 7 batch 4 adds an optional tick budget and checkpoint/resume to `syssoak` (`os/syssoak-long`, `incudela.syssoaklong`); a live multi-hour run is started from the shell and is not part of the gate.

## Linux threads and socket descriptors (linux-threads-0253)
lx_accept4 and lx_recvmsg (SCM_RIGHTS) in examples/kernel/sock.cudi take the Linux mutation
lock only while installing a descriptor, so concurrent opens and duplicates cannot choose the same
descriptor slot. Their blocking waits do not hold that lock. See docs/linux-compat.md.

## Linux file offsets and SIGPIPE (next-0253)
Regular-file operations that share an open file description, including positioned reads and writes and
file-backed mmap, use lx_filepos_m before taking the filesystem locks. SIGPIPE pending bits generated by
pipes and sockets are updated under lx_sig_lock together with the other Linux pending signals. SCM_RIGHTS
transfers the descriptor returned by fd_get, so it cannot transfer another thread's temporary descriptor.

## glibc pthread boot test (next-0253)
The reproducible ESP and ISO builds in examples/efi/build.cud and examples/efi/build.sh copy the
sealed lxpthread test into /efi/incudela/bin when it was built. The docs directory is unchanged.

## Kernel CSPRNG (security-0254)
Image KASLR, heap and thread-stack KASLR, the kernel stack canary, and Linux randomness and ASLR
draw from examples/kernel/krng.cudi, a ChaCha20 generator seeded by RDSEED/RDRAND.
See [kernel-core.md](kernel-core.md#cryptographic-kernel-random-number-generator-security-0254).

## Linux PROT_NONE (security-0254)
The Linux personality enforces PROT_NONE for glibc stack guards, allocator reservations and loader
gaps. See [linux-compat.md](linux-compat.md#prot_none-mappings-security-0254) and
[process.md](process.md#prot_none-across-process-lifecycle-security-0254).

Live desktop terminal close wait (desktop-0263, commit 5). Live desktop terminal close wait (desktop-0263, test). gate-0263 o0 on d367a26 failed os/desktop: the live boot sent input every 0.3 s and launched the second terminal before the first had closed. The close box only asks the program; under O0 the first terminal was still drawing the directory listing, so it handled the close later. The four app-window slots were still taken (Linux /dev/fb0, two Deskpad windows, the first terminal), and the second terminal printed term: no window. The slot is released by sys_win_close before the compositor logs wm: closed Terminal, so this was test timing, not a slot left occupied after close. tests/os/boot.cud now accepts waitfor:TEXT in FORGE_BOOT_INPUT and pauses input until TEXT is on serial. tests/os/desktop.sh waits for wm: closed Terminal after the first terminal's close box and before the second launch. Every existing check stays.

Live desktop terminal boot check (desktop-0263, commit 4). The live desktop boot closes Close me (close box at 213,646) after the second terminal is open and before the last launcher, so KERNEL OK on the kernel terminal is uncovered and both terminals still open in slot 3 at 240,180. Closing it earlier lets the first terminal reuse slot 2. The last launcher then has 10 entries. The grants check expects syscall 429 (grant_list).
