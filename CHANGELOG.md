<!-- CHANGELOG.md: release notes for Incudela (the OS) and Cuditor (the language), both named Forge until
     2026-11-16, from 0.17.1 (5b8e7af) on. Each entry names its commit; the
     version-to-commit mapping comes from the project plan. There are no git tags: the versions are
     groupings of commits, not contiguous ranges of history (for example the 0.17.4 fixes 0bbe40c, 4ecde04,
     f5c66be and 2aba6e2 come before the 0.17.2 commits in the log). Newest version first. 0.18.1 is cut as
     a grouping only; 0.19.0, 0.20.0, 0.23.1 and 0.24.0 are open; 0.22.0 (2026-11-19) and 0.23.0
     (2026-11-25) are closed. Entries before 0.21.0 use the names of their time (Forge, forgec,
     c2forge, `\EFI\Forge\`). -->
# Incudela and Cuditor changelog

## Unreleased

- Linux evdev input for the compatibility sandbox (L1): `/dev/input/event0` keyboard, `event1` mouse and `event2` tablet with struct input_event reads, EVIOCGVERSION/ID/NAME/BIT/ABS and EVIOCGRAB, poll/select/epoll readiness and non-blocking EAGAIN. Events come from the desktop PS/2 and xHCI path and, in a desktop session, only while the reader owns the focused `/dev/fb0` window. `run lxevdev` checks the ioctls; the os/desktop L1 boot injects keys and mouse through FORGE_BOOT_INPUT. Linux syscall count is 104.

- Driver-test log retention and freeze accounting (desktop-0265, commit 8): tests/os/drivers.sh writes serial, keyboard, UDP, QEMU, and timestamped diagnostic output directly to build/os from startup. tests/os/drivers_support.py flushes diagnostics continuously and keeps a unique failure directory on failed checks, early exits, and HUP, INT, or TERM; a second copy is kept in TREE-notes/drivers-failures/. Every wait rechecks the serial log before declaring a marker absent. Keyboard, UDP, main-loop, and QEMU waits exclude only host-freeze gaps of at least 5 seconds, leaving 1 second of each such gap counted, as in tests/os/frozen.sh. The existing limits remain 110 seconds per helper wait, 120 and 90 seconds for the main waits, and 240 seconds for QEMU. All checks remain, markers that never appear still fail, and the test does not restart automatically.

- D5 fallback GOP test PCI fix (desktop-0265, commit 7): the 800x600 VGA device in os/bootpol-config-strict now uses an automatically assigned PCI address. With -vga none, virtio-blk-pci takes PCI slot 1, so pinning VGA to addr=0x1 made QEMU exit before booting. All checks remain unchanged.

- Strict UEFI GOP native-mode and mode-switching checks (desktop-0265, commit 6). os/efi-loader-gpt now requires OVMF's default native 1280x800 mode to be kept. The existing short os/bootpol-config-strict boot starts OVMF at 800x600 (-vga none -device VGA,xres=800,yres=600) and requires the loader to switch to 1024x768, retaining every boot-policy check. tests/os/gop-check.py checks the loader message, every kernel console generation, the default 8x16 font, framebuffer text and complete screendump dimensions, and reports a mismatch as a failure of the same boot result. No additional QEMU boot is needed.

- D5 1280x800 boot uses the multiboot2 framebuffer request (desktop-0265, commit 5). The fourth boot patches only its ISO kernel copy's multiboot2 framebuffer request from 1024x768 to 1280x800, because GRUB keeps the kernel request and ignores gfxmode/gfxpayload for that payload. It waits for desktop: gfx 1280x800 before mouse input, closes Close me so KERNEL OK is visible, and the boot harness also decodes the 16x32 large font.

- High-resolution, large-font and USB HID desktop boot check (desktop-0265, commit 4). tests/os/desktop.sh adds a fourth
  live boot at 1280x800 with incudela.font=large and qemu-xhci + usb-kbd + usb-mouse, checking serial markers (1280x800,
  16x32 font, xHCI keyboard/mouse MSI-X, non-zero USB HID key/pointer/IRQ counts, launcher open and Shut down) and
  1280x800 screendump pixels (colour bars, 48px taskbar, large Start button) while keeping os/desktop as one test
  result.

- USB HID keyboard and mouse/tablet input for the desktop (desktop-0265, commit 3). xhci.cudi now scans all connected
  root ports to configure up to one HID boot keyboard (ring 2) and one HID boot mouse or absolute HID tablet (ring 3,
  supporting QEMU qemu-xhci with usb-kbd, usb-mouse, and usb-tablet), skips the blocking 8s shell keyboard poll in
  desktop boots, translates full USB HID keyboard reports (modifiers, arrows/Home/End/Delete, and key releases) to PS/2
  set-1 scan codes when ev_on is set, and feeds relative/absolute pointer reports to input.cudi (EV_MOVE, EV_ABS,
  EV_BUTTON) over MSI-X vector 0x52 with a polled fallback (xh_poll_desktop) when MSI-X is unavailable.

- Large 16x32 desktop and console font (desktop-0265, commit 2). incudela.font=large (or incudela.font=2x) scales the
  8x16 bitmap font 2x to 16x32 across the framebuffer console (console.cudi), desktop terminal and header (gfx.cudi),
  window title bars, close/maximize boxes, About/Help text (wm.cudi), and taskbar/launcher menu (panel.cudi), while
  leaving the default 8x16 layout pixel-identical.

- Desktop at full GOP resolution (desktop-0265, commit 1). examples/kernel/gfx.cudi raises the back buffer from 1024x768
  to 4,194,304 pixels (16 MiB, up to 2560x1600, covering 1280x800, 1920x1080 and 2560x1440) and raises TERM_MAX to 32768
  cells so the desktop terminal fills the screen. examples/efi/loader.cud keeps the firmware's native GOP mode whenever
  it is RGBX/BGRX and at least 1024x768, switching to 1024x768 only from smaller firmware modes such as OVMF's default.

- Desktop input/WM ordering, final KERNEL OK present, and boot pacing (desktop-0264, commit 5). `desktop_input()` drains
  `app_pend` (`wm_attach()` + `gfx_present()`) before `ev_pop()` so queued input cannot starve window opens/closes;
  `wm_button()` returns immediately after `pn_press()` consumes a launcher click; `kernel.cud` draws and presents
  `KERN_OK_MSG` before emitting it on COM1 so the screendump always sees `KERNEL OK`; `tests/os/boot.cud` adds
  `waitfor#N:TEXT` and `tests/os/desktop.sh` adds deterministic pacing across all three boots, disables retry on the
  mutable `desktop-files` disk image, and closes `Close me` before shutdown.

- File manager and text editor in the desktop launcher (desktop-0264, commit 4). examples/apps/desktop.lst adds Start
  files and Start editor to the launcher; existing launcher coordinates in os/desktop move up by 48 pixels. A third live
  os/desktop boot with an explicitly created Incudela FS partition creates, renames, opens, edits, saves, reopens and
  deletes files, checks the unsaved-changes warning and read-only refusals, and reads the saved files back from the disk
  image. The sandboxed launcher now reserves fd 3 while installing manifest grants, so the first grant is placed at fd 4
  instead of being discarded with the root capability.

- Native file manager (desktop-0264, commit 3). examples/user/files.cud (caps gfx, fs) browses only its granted
  directories: writable /data and read-only /efi/incudela/docs. It enters subdirectories, goes back up no further than
  the granted directory, and creates, renames and deletes files (with confirmation) in a writable directory. Opening a
  file uses sys 443 doc_open, which starts the text editor with no more rights than the file manager held; a read-only
  ESP document gives the editor only that file.

- Native text editor (desktop-0264, commit 2). examples/user/editor.cud (caps gfx, fs) edits up to 8192 bytes of
  multiline text with cursor movement, New, Open, Ctrl+S Save and Save as, and warns before discarding unsaved changes;
  read-only documents stay read-only. The desktop launcher starts files and editor in a sandbox (desklaunch.cudi) with
  only their manifest grants and no root capability. Program windows grow from 4 to 8 so the file manager and editor fit
  beside the other apps.

- Native file saving (desktop-0264, commit 1). New syscalls (nfs.cudi; fs capability) open, create, write, save, rename
  and delete files through a /data directory handle. Every change needs the same writable wdir grant the Linux layer
  uses, honors grant revocation, and refuses the ESP, /obj, read-only handles, reserved names and paths outside the
  directory. fs_save (441) replaces a whole file of up to 64 KiB in one commit; fs_info (442) describes a handle and
  rewinds a directory. ulib.cudi wraps them. examples/user/fstest.cud checks these calls in its sandbox during the
  existing os/lxwrite boot, which also verifies that bytes outside the Incudela partition are unchanged.
- Live desktop terminal close wait (desktop-0263, test). gate-0263 o0 on d367a26 failed os/desktop: the live boot sent input every 0.3 s and launched the second terminal before the first had closed. The close box only asks the program; under O0 the first terminal was still drawing the directory listing, so it handled the close later. The four app-window slots were still taken (Linux /dev/fb0, two Deskpad windows, the first terminal), and the second terminal printed term: no window. The slot is released by sys_win_close before the compositor logs wm: closed Terminal, so this was test timing, not a slot left occupied after close. tests/os/boot.cud now accepts waitfor:TEXT in FORGE_BOOT_INPUT and pauses input until TEXT is on serial. tests/os/desktop.sh waits for wm: closed Terminal after the first terminal's close box and before the second launch. Every existing check stays.

- Live desktop terminal boot check (desktop-0263, test). The live desktop boot closes Close me (close box at 213,646) after the second terminal is open and before the last launcher, so KERNEL OK on the kernel terminal is uncovered and both terminals still open in slot 3 at 240,180. Closing it earlier lets the first terminal reuse slot 2. The last launcher then has 10 entries. The grants check expects syscall 429 (grant_list).

- Terminal in the launcher and its boot test (desktop-0263, ESP and test). `examples/apps/desktop.lst` adds term.
  `tests/os/desktop.sh`: the main boot's launcher has 9 and then 8 entries (About at y 552, Start deskpad at 696);
  the live boot starts term from the launcher (10 entries), types `hello`, `grants` (refused, capability 'grant'
  not held), `ls /efi/incudela/bin` and PgUp (23 rows back) and checks each through the `term|` serial copy, closes
  it from its close box (sh exits with status 0), starts a second one that runs hello and stays open, and checks the
  Terminal's status bar, background and close box in desktop-live.ppm.

- Native terminal (desktop-0263, user). New `examples/user/term.cud` (caps(gfx, ipc, spawn, fs)): a 640x400
  window; a channel whose far end is dup'ed to fds 0 and 1 of a forked child that execs `/efi/incudela/bin/sh`;
  output by the console rules into 256 rows of scrollback (wrap at the width, PgUp/PgDn/Up/Down, back to the bottom
  on new output); cooked input (echo, backspace, Enter sends the line); WEV_RESIZE regrids; the close box closes
  the channel and waits for sh. Every finished line is copied to serial as `term| <line>` (fd 2).
  `examples/user/sh.cud`: a 0-byte read at the start of a line (end of input) exits. Build lists (user and ESP)
  add term; user-build counts 151 -> 155; unsafe baseline `examples/user term.cud 10 0 13 0`.

- Channel ends as byte streams (desktop-0263, kernel and test). `chan.cudi`: `chan_write` (write(2) on an
  endpoint: messages of at most 64 bytes, in order; EPIPE only when nothing was written) and `chan_read` (read(2):
  0 bytes polls the queued byte count or EPIPE after the peer closed; otherwise up to 64 bytes of the oldest
  message, the rest kept at the head; EINVAL for a message carrying a handle, left queued; 0 at end of stream).
  `proc.cudi`: `sys_read` and `sys_write` dispatch F_CHAN to them. `examples/user/chantest.cud`: a byte-stream
  check (100 bytes as 64+36, polls, partial reads, handle message, end of stream); new mark in tests/os/run.sh.
- Per-fd SMP close synchronization (desktop-0262, kernel): Per-fd active I/O tracking in lx_sync_enter/lx_sync_leave (per-procs[]-slot lx_fd_io[] + lx_io_all[] side tables) so close/dup2 in multithreaded Linux processes only returns EBUSY when the target fd (or a multi-fd ppoll) is active, fixing spurious EBUSY starvation in lxpthread under -O0.

- Linux app host checks no longer skip in fresh-cache gates (desktop-0262, test). `run_tests.sh` and
  `tools/run_tests.cud`: `tests/lxapps/run.sh` moves out of `t_testblocks` (lane F, parallel to the builds) into
  a new item `70 S t_lxapps`, the last item of lane S, after the builds fill `GLIBC_CACHE`; gate-0260 and gate-0261
  o2 printed `PASS lxapps-host-run (... skipped)`. `tests/lxapps/run.sh`: when `LXAPPS_SRC` holds the four pinned
  tarballs, missing `build/user` images FAIL `lxapps-elf` and missing cached binaries FAIL `lxapps-host-run`.

- Maximize and Alt+Tab (desktop-0262, kernel and test). `wm.cudi`: maximize box (`WM_MAXBG`, at x+w-34) on
  running program windows; `wm_max_toggle` saves the rectangle, resizes the canvas with `app_resize` and sends
  WEV_RESIZE (`wm: <name> maximized to 960x688` / `restored to WxH`); a grip resize ends a maximize; a reused
  entry starts unmaximized. `wm_alt_tab` (Alt held: Tab raises the lowest visible non-terminal window,
  `wm: alt+tab focus <name>`; Alt and that Tab are kept by the compositor). `appwin.cudi`: `APP_POOL` 1048576.
  `tests/os/desktop.sh`: starts a second deskpad from the launcher, maximizes and restores its window, closes it
  and its orphaned Close me, sends Alt+Tab twice; new marks, a maximize-box pixel and two gone-window checks.

- Launcher program starts and taskbar overflow (desktop-0262, kernel, ESP and test). New
  `examples/apps/desktop.lst` (deskpad), copied to `\EFI\Incudela\apps\desktop.lst` by `examples/efi/build.cud`
  and `build.sh`. `panel.cudi`: `pn_load_apps` (at most 4 names, 1-15 bytes of a-z 0-9 - _), Start entries
  between the windows and Shut down, `pn_start` run by the desktop loop after the press (`shell: start <name>`),
  `pn_bw` (buttons narrow to fit, at least 48). `appwin.cudi`: `app_launch` (non-panicking spawn; `app_start`
  uses it). `input.cudi`: the apps line adds `N started from the launcher`. `tests/os/desktop.sh`: cursor path
  and pixel checks for the narrowed buttons, 8 launcher entries (9 in the live boot).

- Live desktop session (desktop-0262, kernel and test). `input.cudi`: with `incudela.live` (read with
  `cmdline_key`) `desktop_input` has no time limit and no ending key and prints
  `desktop: live session (incudela.live): ...`; it ends when Shut down is chosen. `panel.cudi`: `pn_live`,
  `pn_quit`, `pn_entries` (the listed windows, then Shut down in a live session); `shell: shut down`.
  `tests/os/desktop.sh`: a second boot with `incudela.desktop incudela.live` sends a kernel-kept key (the session
  goes on), opens the launcher (8 entries) and chooses Shut down; still one result, os/desktop.
- Desktop log lines no longer interleave with program output (desktop-0261, kernel fix and test). In the O0 gate a
  `mouse: buttons 0 at 430,560` line mixed character by character with deskpad's `deskpad: click at 409,144`, because
  program console writes took `con_lock` and most desktop kernel lines did not. `input.cudi`: `dt_log_begin` /
  `dt_log_end` hold `con_lock` with interrupts saved around one line; `input.cudi`, `wm.cudi`, `panel.cudi` and
  `appwin.cudi` print every desktop line between them, and release it before repainting or sending events to a
  program. `tests/desktop-irq/run.sh`: new check desktop-log-locked requires every print in those four files to be
  inside a locked region. The switch to the desktop is covered too: `kernel.cud` holds `con_lock` across the
  framebuffer consistency check and its report in desktop mode (disabling interrupts on one CPU does not stop a
  program writing from another), `desktop_show` holds it until the desktop owns the screen, and `KERNEL OK` and
  debug-exit are written under it.

- Interactive native app and desktop test (desktop-0261, user program and test). New `examples/user/deskpad.cud`
  (caps(gfx)): two windows, an event loop on `win_event` (text with caret and backspace, click marker, redraw on
  `WEV_RESIZE` with a status bar, `WEV_CLOSE` closes its second window or the main one and exits), each change
  shown with `win_present` and reported on the console. `appwin.cudi`: `app_start` spawns a program without
  waiting; `desktop_app` starts deskpad and waits (at most 10 s) for its two windows. `wm.cudi`: the close-request
  and resize lines are printed before the event is queued. `tests/os/desktop.sh`: 7 windows and launcher entries
  (About entry at y 600), a new input sequence (click, `shift-h i x backspace shift-1`, close box, grip drag,
  click) with 12 new serial marks and 7 new pixel checks (caret, marker, status bar at the new bottom, title, both
  close boxes, Close me gone). Build lists (`examples/{user,efi}/build.{cud,sh}`), `tests/user-build` (151 files)
  and `tests/unsafe/baseline.txt` (deskpad 10 / 13, like gfxapp) add deskpad.

- Close and resize windows (desktop-0261, kernel). `wm.cudi`: a close box on program windows, About and Help
  (`wm_close_press`: `WEV_CLOSE` to a running program; a window whose program exited, About and Help close at
  once, `wm_hid` 2); a resize grip on running programs' windows (`wm_rsz_move` outline through `wm_overlay`,
  `wm_rsz_end` applies it); `wm_attach` also closes windows their programs closed and reuses closed entries;
  `wm_refocus` (shared with `pn_minimize`). `appwin.cudi`: sys 436 `win_close`, `app_free`, `app_resize` (in
  place, grown in place or moved to a free gap; refused when the pool is full) with the in-place-safe
  `app_relayout`; `WEV_RESIZE`, `WEV_CLOSE`. `panel.cudi`: taskbar and launcher number their buttons and entries
  over the listed windows (no closed windows; a closed About or Help stays in the launcher). `seal.cudi`: 436 needs
  `gfx`; `ulib.cudi`: `win_close`; `sysfuzz` gates 32 numbers and `tests/os/run.sh` expects 32/32;
  `tests/desktop-irq/race.cud` stubs `wm_overlay`.

- Keyboard and mouse events for native apps (desktop-0261, kernel). `appwin.cudi`: a 64-event queue per program
  window (`app_push`), sys 434 `win_event` (oldest event as kind, a, x, y; 0 when empty; never blocks), sys 435
  `win_present` (repaint and present the window), `app_key` (scan code set 1 to characters with shift and ctrl,
  `KEY_` codes for the 0xE0 arrows, Home, End, Delete). `wm.cudi`: `wm_key`, `wm_moved` and `wm_button` route
  input over the focused running program's window to it (content pixels; a press it took also gets its release).
  `input.cudi`: the input window is 60 s (was 30 s) and ends on a key the kernel desktop kept; `app_settle` waits
  (at most 5 s) for programs to take their events; a new `apps:` summary line. `seal.cudi`: 434-435 need `gfx`.
  `ulib.cudi`: `win_event`, `win_present`, `WEV_*` and `KEY_*`. `sysfuzz` gates 31 numbers (434 and 435 added;
  its unknown-number probe now starts at 440), and `tests/os/run.sh` expects 31/31.

- Several larger program windows (desktop-0261, kernel). `examples/kernel/appwin.cudi`: up to 4 windows
  system-wide (sys 431), each up to 960x688 pixels (was one 320x160 window for the whole system), backed by one
  480000-pixel canvas pool allocated first-fit (ENOMEM when full, EBUSY with 4 open); handles are slot + 1; canvas
  writes take `wm_lock`; `app_proc_exit` (called from `proc_exit`) clears the owner so the window stays. The
  compositor (`wm.cudi`, `WM_N` 10) opens one window per program window (`wm_add_app`, first places by slot) and
  adds windows opened while the desktop runs from its input loop (`wm_attach`). `tests/desktop-irq/race.cud`
  follows the new `app_blit(slot, x, y)`. docs/BUILD_PLAN.md: new current execution order (Kyle, 2026-12-31:
  desktop, then running Linux, then the rest).

- Updated `lxfs` and `lxsig` guest tests for real Linux apps and `SA_ONSTACK` (linux-apps-0260, tests).
  `examples/user/lxfs.cud` and `tests/os/run.sh` expect the 9-record / 312-byte `/efi/incudela/docs`
  `getdents64` listing; `examples/user/lxsig.cud` verifies `sigaltstack` (131) + `SA_ONSTACK` alternate-stack
  delivery and keeps the `EINVAL` refusal for unsupported `sa_flags`.

- Host and boot tests for real Linux apps: Lua 5.4.7, SQLite 3.47.2, GNU grep 3.11, GNU Bash 5.2.37
  (linux-apps-0260, tests). Added `tests/lxapps/run.sh` (ABI, manifests, ELF invariants, host execution under
  pinned glibc 2.41 `ld.so` with EACCES negatives), wired into `run_tests.sh`; added `user-build/glibc-lxapps`
  in `tests/user-build/run.sh`; and wired deterministic boot runs and negative manifest-denial checks into
  `tests/os/boot.cud` and `tests/os/run.sh` (`kernel-bios` and `kernel-bios-smp1`).

- Real Linux applications built against pinned glibc 2.41 (linux-apps-0260, tools). `tools/glibc/dyn.sh` now
  stages `libm.so.6` alongside `libc.so.6` and calls `tools/glibc/apps.sh` to build Lua 5.4.7, SQLite 3.47.2
  (`sqlite3`), GNU grep 3.11 and GNU Bash 5.2.37 from SHA-256-pinned upstream tarballs as sealed EI_OSABI 3
  PIEs with least-privilege manifests (`examples/apps/{lua,sqlite3,grep,bash}.mf`) and ESP test scripts
  (`examples/efi/scripts/{app_lua.lua,app_sqlite.sql,app_bash.sh}`). `examples/efi/build.{cud,sh}` stage them
  identically (`tests/efi-build/run.sh` passes).

- Linux `sigaltstack` (131), `getrusage` (98), `getgroups` (115), `fadvise64` (221) and `SA_ONSTACK` (linux-apps-0260, kernel).
  Adds four Linux syscalls (96 total) to `examples/kernel/linux.cudi` so real dynamically linked Linux apps
  (GNU grep 3.11, SQLite 3.47.2, GNU Bash 5.2.37, Lua 5.4.7) run without unsupported-syscall gaps. Per-process
  alternate stack state uses side tables (`lx_alt_*`) so `struct Proc` and `@unsafe` counts stay unchanged.
- bounds-bench-overhead times CPU, not the wall clock (linux-shm-0259, test fix). gate-0259 o0 failed it at
  median 1.0687 (pairs 0.8579-1.2473) at load average 7.15 with another project's QEMU and a parallel build on
  the box; wall-clock timing counted the time each run waited for a CPU. tests/bounds/run.sh now times every run
  by its user + system CPU time (`wait4` rusage, microseconds; a failed run fails the test), with the same 21
  interleaved best-of-3 pairs, median and 1.05 limit, builds the unchecked binary with the stage's `CUDC_FLAGS` as
  well, and prints the load average. Measured under load 10: median 0.9952 at O2, 1.0121 at O0.

- tests/user-build checks the glibc shared-memory image (linux-shm-0259, test fix). The gate-0259 o2 run failed
  user-build default, O0, bb-branch and fresh-keys because `build/user/lxshm.elf` (from tools/glibc/dyn.sh) was in
  the shell reference's listing only. A new check, `user-build/glibc-lxshm`, requires the image whenever glibc is
  staged (a sealed OSABI 3 PIE with PT_INTERP `/efi/incudela/lib/ld-linux-x86-64.so.2` whose seal re-sealing
  reproduces byte for byte) and its absence otherwise; only then is it set aside like lxfb.elf. Counts unchanged
  (147).

- glibc shared-memory client in the boot test (linux-shm-0259). `tools/glibc/lxshm.c` is built by tools/glibc/dyn.sh
  as a sealed, dynamically linked glibc 2.41 program (`lxshm`, manifest `examples/apps/lxshm.mf`:
  `dir /efi/incudela/lib`, `dir /efi/incudela/bin`, `dev /dev/shm`; the same image is also on the ESP as
  `lxshmdeny`, whose manifest has only the lib dir). The OS boot script runs `lxshm` (refused outside the
  sandbox), `run lxshm` (77 checks: memfd_create, ftruncate, fstat, read/write/pread, lseek; PROT_EXEC maps,
  mprotect to PROT_EXEC and MFD_EXEC refused; two MAP_SHARED maps coherent and MAP_PRIVATE a copy; fork shares
  shared pages and copies private ones; a child draws a 64 KiB memfd and passes it over SCM_RIGHTS, the parent
  sees the drawing, the child sees the parent's reply, and the buffer outlives the child and the last descriptor;
  a memfd still in flight is dropped with its socket; an exec'd image maps an inherited memfd while an MFD_CLOEXEC
  one is closed; F_SEAL_WRITE (EBUSY while mapped writable), SHRINK, GROW, SEAL; shrink while mapped EBUSY, the
  4 MiB limit, a shared map past the end EINVAL) and `run lxshmdeny` (EACCES and the sandbox denial).
  tests/os/run.sh requires those lines in kernel-bios and kernel-bios-smp1, with the kernel's
  `lxshm: memfd lxshm-client freed (16 pages returned)` and, last,
  `lxshm: memfd lxshm-pool freed (4 pages returned); live memfds 0, pages 0`.

- Linux cross-process shared memory (linux-shm-0259, Phase 11: Wayland/X11 graphics layer step 2). New
  examples/kernel/lxshm.cudi adds memfd_create (319) and ftruncate (77) to the Linux compatibility sandbox (now 92
  syscalls), fcntl F_ADD_SEALS / F_GET_SEALS, and read, write, pread64, pwrite64, lseek, fstat and mmap on a memfd.
  A MAP_SHARED map of a memfd maps the object's own frames, so processes that hold the descriptor (passed over
  AF_UNIX SCM_RIGHTS, inherited by fork or across exec) see each other's stores at once: the buffer mechanism of
  Wayland `wl_shm`. Each object counts its open file descriptions and the page-table entries that map its frames
  (PTE software bits 52-56 hold the object index); fork copies such an entry and takes a reference instead of
  copying the page, and munmap, MAP_FIXED replacement, exec and exit drop one. The frames go back to the allocator
  only when both counts are zero; the kernel logs `lxshm: memfd NAME freed (N pages returned); live memfds X,
  pages Y`. Access is a capability: memfd_create needs a held `/dev/shm` grant (manifest line `dev /dev/shm`,
  file type F_SHMG, READ|WRITE) and passes gr_use, else EACCES and
  `sandbox: pid N (app) denied memfd_create /dev/shm: not in its manifest`. Strict W^X: PROT_EXEC on a memfd is
  EACCES (checked first), MFD_EXEC is EACCES, mprotect(PROT_EXEC) stays refused on these pages, and a map made
  read-only by F_SEAL_WRITE is marked (PTE bit 57) so mprotect(PROT_WRITE) on it is EACCES; F_SEAL_WRITE while a
  writable shared map exists is EBUSY. Limits: 16 objects, 4 MiB each, 16 MiB in all; shrinking pages that are
  mapped or being copied is EBUSY; a shared map past the object's pages is EINVAL; MFD_HUGETLB is EINVAL. New host
  test tests/lxshm/run.sh (ABI numbers against the host headers, the glibc client tools/glibc/lxshm.c in host mode
  with 61 checks, W^X order, the grant check, sh rights, lifetime hooks, PTE bit layout). The boot tests' syscall
  count is 92. Kernel unsafe report unchanged (169 functions, 659 ops, 7 asm blocks).

- Assembler comparisons always include the network peers (fas-peers-0259, test only). tests/fas/run.sh now compiles
  the 11 network peers of tests/os/lxtcp.sh (`tests/os/*peer.cud`) itself, as lxtcp.sh does (`build/cudc`, no
  `CUDC_FLAGS`), and compares fas with GNU as on every one of them in every run. Before, `build/os/*peer.s` were
  compared only when the OS tests had already written them, so the optimized gate runs of gate-0255 and gate-0258
  missed 11 comparisons. A `build/os` copy identical to the fresh file is not compared twice; a differing copy is
  compared too. No comparison was removed.

- glibc /dev/fb0 client in the boot and desktop tests (graphics-0258). `tools/glibc/lxfb.c` is built by
  tools/glibc/dyn.sh as a sealed, dynamically linked glibc 2.41 program (`lxfb`, manifest `dir /efi/incudela/lib`
  plus `dev /dev/fb0`; the same image is also on the ESP as `lxfbdeny`, whose manifest has no display grant).
  The OS boot script runs `lxfb` (refused outside the sandbox), `run lxfb` (26 checks: open, fstat 29,0, both info
  ioctls and the layout, FBIOPUT_VSCREENINFO refusal and acceptance, ENOTTY, PROT_EXEC and read+exec refused,
  out-of-range mmap refused, MAP_SHARED map, drawing 8 colour bars over a gradient, FBIOPAN_DISPLAY, pread
  read-back, pwrite of the bottom row, lseek, read, ENOSPC, a read-only map that sees the written row, munmap
  presents, close) and `run lxfbdeny` (open EACCES, logged as a sandbox denial). In desktop mode, where there is no
  shell, the kernel runs the new sealed user program `lxfbrun` (caps fs and spawn) before the desktop starts; it
  installs the same two grants and execs `lxfb` in the compatibility sandbox, so the desktop opens with five
  windows. tests/os/desktop.sh requires lxfb's PASS line and the kernel's
  `desktop app: Linux lxfb drew its 320x240 /dev/fb0 surface (1280 bytes written, 2 presents)` line, checks the
  window's title, the 8 bars, a gradient pixel and the pwrite row in the screendump, and moves its launcher click
  24 pixels up (the menu now has five entries). tests/user-build counts 147 files (lxfbrun added).

- Linux /dev/fb0 device (graphics-0258, Phase 11: the first step of the Wayland/X11 graphics layer). New
  examples/kernel/lxfb.cudi gives the Linux compatibility sandbox a standard fbdev device: open("/dev/fb0"),
  FBIOGET_VSCREENINFO, FBIOGET_FSCREENINFO, FBIOPUT_VSCREENINFO (the one fixed mode only, else EINVAL),
  FBIOPAN_DISPLAY, FBIO_WAITFORVSYNC, FBIOBLANK, read/write/lseek/pread64/pwrite64 and mmap. The device is a 320x240
  XRGB8888 surface in kernel memory (line length 1280, 307200 bytes, truecolor), never the real framebuffer; the
  compositor shows it as a "Linux /dev/fb0 (glibc)" window. Access is a capability: a launcher grants it with a
  manifest line `dev /dev/fb0` (sh run_app installs a READ|WRITE|DUP handle, new F_FB file type), and the Linux
  open needs a held F_FB handle with every right the access mode asks for and passes the grant ledger (gr_use);
  without it open is EACCES and logged as a sandbox denial. The grant ledger names such a handle `dev /dev/fb0`.
  mmap(MAP_SHARED, PROT_READ|PROT_WRITE) maps fresh
  anonymous pages at the process's randomized mmap base filled with the surface and records them as a shadow;
  FBIOPAN_DISPLAY, FBIO_WAITFORVSYNC, munmap, MAP_FIXED replacement, exec and exit copy the shadow into the surface.
  PROT_EXEC on the device is EACCES (strict W^X); no kernel page is mapped into user space. fstat reports a
  character device (29, 0). New host test tests/lxfb/run.sh: ioctl numbers and struct offsets against the host
  <linux/fb.h>, the glibc client (tools/glibc/lxfb.c) built against pinned glibc 2.41 in host mode, the W^X,
  grant and present-hook rules in the sources. Kernel unsafe report unchanged: 169 functions, 659 ops, 7 top-level
  asm blocks.

- Desktop interrupts and compositor lock (desktop-0257, reported by REA from its Kiln work). `cli()` before the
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

- Checked bulk access for network packet data (perf-0256). `examples/kernel/mmio.cudi` marks `dma_alloc`
  windows as DMA RAM and adds `dma_range_ok`, `dma_rd`, `dma_wr` and `dma_copy`. `net_sum` sums 8 bytes per
  step and `vn_send` copies the transmit frame in 8-byte chunks when the whole range is inside one DMA RAM
  window; other ranges keep the original checked byte loops. All accesses still go through the checked
  `mmio_rd`/`mmio_wr`, and the kernel unsafe report is unchanged (169 functions, 660 ops). Host microbenchmark
  of the same routines (noisy, a gate was running): a 1,500-byte checksum at an odd offset took about 24.6k
  cycles with the byte loop and about 9.7k with the wide path under `--fs-ssa`. Review fixes: `dma_copy` aligns an unaligned destination with a checked byte prefix before its 8-byte
  stores (the virtio-net copy writes at offset 10), and `tests/dmabulk` now fails on writes before or past
  the copied range, checks every byte of overlapping copies (forward, backward and identical ranges),
  covers 65,535-byte ranges, DMA slots reused for device windows and unchanged destinations after refused
  copies, runs the promised window-check panic cases as subprocesses, and implements the documented
  `bench` argument. Adds `tests/dmabulk/run.sh`
  (20 checks, run from `t_testblocks` in `run_tests.sh` and `tools/run_tests.cud`). See `docs/SYSTEMS.md`.
  Not yet booted in QEMU.


- Benchmark driver fix (perf-0256). `tools/bench.cud` (`./cuditor bench run`) compiled the hosted
  benchmarks with `./forge`, which was removed in 0.22.0, so every hosted benchmark failed to compile
  and no record was written. It now calls `./cuditor`. Each freestanding benchmark is also built with
  `--fs-ssa` and recorded as `fsloopssa` / `fsfibssa`, the default backend of the kernel and user
  programs; the existing `--fs-opt` (`fsloop`, `fsfib`) and plain (`fsloop0`, `fsfib0`) records keep
  their meaning. Adds `tests/bench/driver.sh` (15 checks, run from `t_bench` in `run_tests.sh` and
  `tools/run_tests.cud`). Review fix: the test suite runs the new cheap `bench run --smoke`, which compiles,
  runs and compares every bench and variant with its Rust reference but times nothing and records nothing;
  `BENCH_FULL=1 tests/bench/driver.sh build/bench` runs the full timed driver check on request. See `docs/tools-bench.md` and `docs/BUILD_PLAN.md`. No compiler, kernel or
  runtime change.


- Docs-only: planned user-selectable graphics modes in `docs/BUILD_PLAN.md`
  (Desktop and apps track, "Graphics modes"): system-wide Performance, Balanced
  and Quality modes with an optional per-game override, and a separate per-game
  graphics API choice where the game supports it (Vulkan primary, OpenGL, or
  DirectX 11/12 through DXVK and VKD3D-Proton). Records that for third-party
  games the OS mostly controls resolution, upscaling, frame limits and resource
  priority, while shadows and textures usually stay in-game. Depends on a
  Wayland/X11 graphics layer and GPU drivers first; Windows games also need a
  Windows compatibility layer. Approved by Kyle on 2026-12-30 as a plan only.
  The current execution order is unchanged. README.md and
  `docs/SYSTEMS.md` list the plan. No compiler, kernel or runtime change.


- Optional CPU-level target flag and AVX2 VEX support (blood-0255, Phase 12 item 2). Adds `--cpu-level=x86-64` (default, portable, byte-identical to omitting the flag, zero AVX2) and `--cpu-level=x86-64-v3` to `cudc` and `cuditor`, recording `# cpu-level: x86-64-v3` in assembly and `cuditor-cpu-level=x86-64-v3` in `.rodata` as a reproducibility build input. Adds `%ymm0..%ymm15`, `vzeroupper`, and 3-byte VEX (`0xC4`) AVX2 encoding (`vmovdqu`, `vmovdqa`, `vmovupd`, `vmovapd`, `vpxor`, `vpand`, `vpor`, `vpaddq`, `vpaddd`, `vpsubq`, `vpsubd`, `vaddpd`, `vsubpd`, `vmulpd`, `vdivpd`) to `tools/fas.cud`. Under `--cpu-level=x86-64-v3`, `selfhost/compiler.cud` emits 256-bit AVX2 sequences for `>= 32`-byte aggregate zero-initialization, struct/array-parameter copies, and runtime `memcpy`. Under `--cpu-level=x86-64-v3`, AVX2 stays off for a whole image that contains an `@interrupt`, `@interrupt_err`, or `@efiapi` function, or that is a kernel module (`mod_abi` and `mod_init`), so kernel, EFI loader, and module builds are baseline by default, including callees and `memcpy`. Adds `tests/cpulevel/run.sh` (21 checks, run from `t_fas` in `run_tests.sh` and `tools/run_tests.cud`). See `docs/BUILD_PLAN.md` and `docs/SYSTEMS.md`. Reseeded.

- Built-in model checking in `cuditor verify` (blood-0255, Phase 3 item 5). Adds `tools/modelcheck.cud` and `cuditor verify --model-check [spec.mc...]` (wired in `cuditor`, `tools/cud_verify.cud`, and `tools/cud_verify.sh`) with BFS state-space exploration for kernel locking models (deadlock, self-deadlock, mutual exclusion, unlock-of-unheld, and lock leaks across all interleavings) and the Incudela TCP state machine (handshake/transition legality, payload-only-in-`TS_EST`, and TCB-leak reachability back to `CLOSED`), reporting shortest counterexample traces in JSON. With no spec arguments it verifies built-in corrected `builtin:kernel-locks` and `builtin:tcp-state` models. Adds `tests/modelcheck/run.sh` (11 checks, run from `t_testblocks` in `run_tests.sh` and in `tools/run_tests.cud`). See `docs/BUILD_PLAN.md` and `docs/SYSTEMS.md`.


- Loop-proven bounds-check elision with range analysis (blood-0255, Phase 4 item 1). Extends freestanding loop-fact elision in `selfhost/compiler.cud` (`fs_brng_minlen`, `fs_brng_guard`, `fs_bsafe`, `fs_rngfact`, `fs_whilefact`) with scoped length guards (`if len(s) >= M:` / `>` and early-exit `if len(s) < M: return` / `<=`) for non-underflowing `len(s) - M` headroom (`s[i + K]`, `s[K + i]` for `K <= M`), strided wide-lane `len(s) // S` bounds (`s[i * S + K]` for `0 <= K < S`, safe for empty/short slices, with checked scalar tails), and fixed-array affine indices. Unguarded subtraction, insufficient guards, negative/overflow indices, and mutated indices or slice lengths keep their checks; `-O0` keeps all checks. A `for` loop fact is recorded only when the function never takes `addr()` of the loop variable or the slice, the step is at most 1000000, a constant bound is at most 9*10^18, and a pre-declared loop variable is 8 bytes wide; an early-exit guard treats `panic(...)`/`qemu_exit(...)` as an exit only when the program does not define that function. Adds `tests/bounds/elide_range.cud` and OOB trap tests including `tests/bounds/oob_user_panic.cud` (32 checks in `tests/bounds/run.sh`), adds `fs_brng_` to `tools/optcov.cud`, removes 2 newly covered/obsolete entries from `tools/optcov-allow.txt`, and passes `optcov --check` (88/95 bounds-elision blocks, 0 uncovered) and `fsfuzz --combos`. See `docs/BUILD_PLAN.md` and `docs/SYSTEMS.md`. Reseeded.

- Combined stream-netdev lxtcp boots (speed-0255, test harness only). `tests/os/lxtcp.sh` merges the 7 stream-netdev boots per NIC (`tcpin6` + `synflood`, `udpbc`, `udpmc`, `udpfr`, `udpicmp`, `udpur`, `reuse` + `tcpab`) into one stream-netdev boot per NIC (`lxtcp-stream-virtio-net`, `lxtcp-stream-e1000`), reducing `os/lxtcp` from 16 boots to 4 (2 slirp + 2 stream). New `tests/os/streammux.py` relays length-prefixed Ethernet frames between QEMU's single `-netdev stream` socket and each existing peer binary in order, writing `ready (NAME)` to `FORGE_BOOT_PEER_READY`; `tests/os/boot.cud` and `tests/os/boot.py` `hold_seen` support `file:PATH:TOKEN` so each scenario waits for its peer. Every marker (with the summed session-end `udp: 28 datagrams sent, 49 received, 35 for no socket, 0 unresolved, 0 dropped`), per-peer assertion, fresh-peer HANG retry, and full shell session + shutdown tty hot-swap + kexec check is kept. Self-tests: `boot-harness hold-seen-file` and `streammux.py --self-test`.

- Faster boot-harness waits (speed-0255, test harness only). `monitor()` in `tests/os/boot.cud` and `tests/os/boot.py` returns when the readline monitor has printed `(qemu) ` again after each command of the call. The previous wait remains the bound if no prompt arrives. The self-test `boot-harness monitor-reply-complete` covers a complete reply, a reply still arriving, and a two-command call answered only in part. The slirp `os/lxtcp` boots forward one host UDP port to guest port 7; the harness sends one datagram per `UDP echo: listening` line, so the guest echo ends on the datagram rather than after 20 s. One datagram only, so the required `0 for no socket` count is unchanged. Timeouts and pass criteria are unchanged. Stream `no ARP reply` and lxipc `EHOSTUNREACH` waits stay, because the timeout is the expected failure. The `FORGE_BOOT_INPUT` injection (os/desktop) keeps one HMP command per 0.3 s (`INPUT_STEP`, `input_pace`): the old monitor wait had paced it, and without that pace all 36 mouse and key commands went in 0 s, QEMU's PS/2 queue folded motion into the button packets, and os/desktop saw the drag release at 484,273 instead of 500,178 (gate-0254). Self-test `boot-harness input-paced` checks the pace.

- Linux PROT_NONE (security-0254). mmap and mprotect store PROT_NONE pages as non-present software entries that retain their frames. User reads, writes and execution fault, and system calls return -EFAULT. mprotect restores access under strict W^X and existing SMP TLB invalidation. Fork and kexec preserve these pages; unmapping and process exit free them. lxpthread adds five checks (23 total). See docs/linux-compat.md.

- Deterministic lxthreads contention (security-0254). The main thread of lxthreads now holds the futex mutex before creating its four workers. It keeps the mutex held until FUTEX_WAKE confirms that all four workers slept and were woken, then releases them. This replaces reliance on occasional scheduling. All 11 previous checks and 8,000 counter increments remain, with one new check, so the boot tests require lxthreads: PASS (12 checks).

- Cryptographic kernel random-number generator (security-0254). examples/kernel/krng.cudi seeds ChaCha20 from CPU RDSEED and RDRAND before KASLR, uses fast key erasure, and reseeds after 1 MiB or 60 seconds under an interrupt-safe SMP lock. Linux getrandom, AT_RANDOM, PIE and interpreter ASLR, kernel KASLR and the kernel stack canary use it. If secure entropy is unavailable the boot stops or getrandom returns -EAGAIN; there is no weak fallback. Only the explicit incudela.rng=test-deterministic command line of the test/debug kernel enables deterministic output. Kernel unsafe count remains 169 functions, 660 ops. See docs/kernel-core.md.

- Docs-only: planned future Cuditor work in `docs/BUILD_PLAN.md`: loop-proven
  bounds-check elision enabling safe wide/SIMD loads without `@unsafe`
  (Phase 4 item 1), built-in model checking starting with kernel locking and
  the TCP state machine (Phase 3 item 5), and an optional CPU-level target
  flag for release builds, such as `x86-64-v3` for AVX2, with baseline x86-64
  remaining the default (Phase 12 item 2). Inspired by the
  [Blood language](https://blood-lang.org/); Cuditor keeps its own backend
  with no LLVM dependency, preserving self-hosting. README.md lists the plan.
  No compiler, kernel or runtime change.

- Docs-only: planned a security hardening track against malware, ransomware,
  and spyware in `docs/BUILD_PLAN.md`, for defense in depth. Suggested first
  steps are UEFI Secure Boot, automatic versioned snapshots of user data, and
  deny-by-default per-app network grants. The current execution order is
  unchanged. README.md lists the plan. No compiler, kernel or runtime change.

- Linux threads across CPU cores (linux-threads-0253). Phase 11 SMP threads: Linux clone threads are unpinned and share the process address space and capabilities across CPUs. Adds clone3 (435, threads only) and getcpu (309), bringing the Linux personality to 90 syscalls, plus timed and bitset futexes for glibc pthreads. Unmapping and permission changes shoot down remote TLBs before frames are reused; kernel changes to shared process state, regular-file offsets, and signal actions/pending sets are serialised; temporary metadata descriptors are hidden from other threads; read-only file mappings stay non-present while loading (strict W^X); execve waits for exited workers to leave their CPUs; and detached Linux zombies keep their process slot until wait completes. Strict W^X and ASLR are unchanged; kernel unsafe count remains 169 functions, 660 ops (see docs/linux-compat.md, docs/process.md). Verified in QEMU on four CPUs and one CPU.

- glibc pthread boot test (next-0253). Adds lxpthread, a sealed dynamically linked glibc 2.41 test with 18 checks for pthread creation and join, default stack, clone3, TLS, mutexes, condition variables, timed and bitset futexes, concurrent mappings and descriptors, sandbox and W^X refusals, thread limits, fork and exit_group. The four-CPU boot tests require workers to run on multiple CPUs (verified worker CPU mask 0xf); kernel-bios-smp1 requires every worker on CPU 0 (verified worker CPU mask 0x1). Both QEMU boots and the host reference test tests/lxpthread/run.sh passed 18 of 18 checks with pinned glibc 2.41.

## 0.24.0 (open): Linux pipe, fork/wait4, and file-backed mmap (no git tag)

- `0862dc4` Linux personality grows from 39 to 43 syscalls. `pipe`/`pipe2` (22/293) is a
  4096-byte ring (`F_PIPE`); close of the write end is EOF and close of the read end is
  EPIPE; pipe2 accepts only `O_CLOEXEC`. `fork` (57) is the existing eager-copy process
  fork. musl's `fork()` is `clone(SIGCHLD)`, so a clone whose flags are only the CSIGNAL
  byte is now a process fork (`lxthreads` reaps that child instead of expecting ENOSYS).
  `wait4` (61) honours `WNOHANG` and writes a 4-byte Linux status. File-backed `mmap` of
  a granted regular file is a `MAP_PRIVATE` copy into anonymous pages; `MAP_SHARED` with
  `PROT_WRITE` is EACCES (ESP files are read-only). `examples/user/lxipc.cud` (sealed
  like lxtest, launched with `run lxipc`) covers those calls. The application pass/fail
  list is in `docs/linux-compat.md`. Ash pipelines are not yet in the boot script.
  Syscalls 408/409 stay `ktest_hooks` gated. The kernel unsafe cap stays 709.
- `sys_wait` / `lx_wait4`: a bad status pointer returns EFAULT and the zombie
  stays waitable (the previous `sys_wait` behavior). `0862dc4`'s `sys_wait_ex`
  had destroyed the child before the copy, so `badptr` saw ECHILD on the later
  wait probes. `badptr` is unchanged. `lxipc` also checks Linux `wait4`. The
  `lxthreads` boot pattern is `PASS (11 checks)` after fork-style clone grew
  by a wait4 check. The kernel unsafe cap stays 709.
- `tests/user-build/run.sh`: the expected artifact count is 134, not 130.
  `0862dc4` added `lxipc` (`.s` `.o` `.elf` `.raw`). Shell and Forge builds
  already matched (exit codes agreed; `fresh-keys` passed); only the expected
  count was stale. Default and O0 still skip BusyBox (`BB_SRC=/nonexist`).
- `70ae881` docs-only speculative-execution policy (`docs/spec-exec.md`).
  IBPB, VERW (MD_CLEAR) and retpoline are not implemented: the kernel does
  not program `IA32_PRED_CMD` or `IA32_SPEC_CTRL`, does not flush buffers
  with `verw`, and the compiler does not emit retpoline thunks. Process
  page tables keep the kernel half mapped. SMEP/SMAP, W^X, canaries, guard
  pages and KASLR are listed there and are not substitutes. README,
  `docs/BUILD_PLAN.md`, `docs/SYSTEMS.md` and `docs/kernel-core.md`
  Appendix A.2 point at the note. No compiler, kernel or runtime change.
  The kernel unsafe cap stays 709.
- `ceac345` Linux `vfork` (58) is the same eager-copy process fork as
  `fork` (57): address spaces are not shared and the parent is not
  suspended. Ash uses vfork to run a simple external command. A first
  sandbox run of a BusyBox pipeline got ENOSYS on syscall 58 after the
  builtin pipeline and a pipeline to an external image had both worked.
  The personality is 44 syscalls. `lxipc` reaps a vfork child. Syscalls
  408/409 stay `ktest_hooks` gated. The kernel unsafe cap stays 709.
- `20cdd09` `run busybox sh /efi/incudela/docs/pipeline.sh` is in the
  OS boot script: a builtin `echo | while read` pipeline, a pipeline to
  `/efi/incudela/docs/busybox wc -c`, and a simple
  `/efi/incudela/docs/busybox echo`. The busybox manifest still grants
  only `dir /efi/incudela/docs`, so a sealed copy of busybox is installed
  under docs; `/efi/incudela/bin` stays denied. `lxfs` expects five docs
  dirents. The application pass/fail list in `docs/linux-compat.md` is
  updated. The kernel unsafe cap stays 709.
- `42b81e2` `hw_quiesce` and `nvme_init` disable NVMe MSI-X after the
  controller is stopped, so a leftover vector 0x53 cannot #GP a kexec
  successor before its IDT gate is installed. `hw_quiesce` already
  cleared CC.EN, but PCI MSI-X Enable survives the jump; the successor
  then re-enabled the controller while IDT[0x53] was still a null
  descriptor (#GP err=0x29a). Needed so a boot with the Incudela NVMe
  disk attached can finish the existing kexec self-test. The kernel
  unsafe cap stays 709.
- `11d0930` Writable files on `/data` for the Linux personality: an
  explicitly created Incudela FS partition, never the ESP. `wdir /data`
  in a sandbox manifest grants WRITE (the kernel still refuses WRITE on
  a FAT or /obj handle). User-visible files can be created, written,
  read, appended, listed and unlinked; kernel and object-store names
  (`persist.dat`, `hello.txt`, `objects.*`) stay EACCES and are hidden
  from getdents. Write opens of the ESP stay EROFS; MAP_SHARED+PROT_WRITE
  of an ESP file stays EACCES. The personality is 45 syscalls, including
  unlink 87. `examples/user/lxwrite.cud` (sealed like lxtest) is launched
  with `run lxwrite` from `tests/os/lxwrite.sh`: ESP write EROFS, reserved
  names EACCES, create/write/read/append/unlink/O_EXCL (27 checks). After
  the boot, every byte outside the Incudela partition is unchanged.
  `tests/os/expected-results.txt` grows from 68 to 69 entries. The
  busybox manifest does not grant `/data` (main boots have no Incudela
  partition). Ash `>` onto `/data` is not in the gate. Syscalls 408/409
  stay `ktest_hooks` gated. The kernel unsafe cap stays 709.

- `ac41531` Linux `newfstatat` (262), `readlink` (89) and `readlinkat`
  (267), plus a read-only `/proc` (`self` and `self/exe` only; a
  `dir /proc` manifest grant is required). `lstat` and
  `newfstatat(..., AT_SYMLINK_NOFOLLOW)` do not follow those
  symlinks; `stat("/proc/self")` is a directory; write opens of
  `/proc` stay EROFS. The personality is 48 syscalls.
  `examples/user/lxproc.cud` (sealed like lxtest) is launched with
  `run lxproc` in the main OS boot (34 checks). Syscall 409 stays
  ENOSYS and `ktest_hooks` gated. The kernel unsafe cap stays 709.

- `f764d19` A still-open `/data` fd after unlink and re-create of the same
  name no longer touches the new file. Each Incudela FS inode slot has a
  generation in superblock words 7..70, snapshotted in `File.ccl` at open
  and checked on read, write, fstat and lseek. Unlink bumps the generation;
  those calls then return ESTALE (Linux 116). close and fcntl still work.
  The table lives in the superblock, and the handle's snapshot is packed
  into the kexec file record cluster word (slot in the low 8 bits,
  generation above that). `run lxwrite` covers the unlink/recreate case
  (39 checks in this commit). A kexec variant is not practical: kexec
  refuses while a sandboxed process is alive. Syscalls 408/409 stay
  `ktest_hooks` gated. The kernel unsafe cap stays 709.

- `7585432` Shrinking an Incudela FS file (Linux O_TRUNC is
  `ffs_grow(slot, 0)`) zeros the stale tail and releases unused blocks;
  an extend zeros the gap, so a sparse write after truncation never
  exposes leftover bytes. `run lxwrite` writes a 64-byte pattern, reopens
  with O_TRUNC, writes past the old start, and requires zeros in the hole
  (51 checks total). Syscalls 408/409 stay `ktest_hooks` gated. The
  kernel unsafe cap stays 709.

- `b534840` `t_errors` in `run_tests.sh` and `tools/run_tests.cud` reports
  a timeout or exit status on failure, never a bare FAIL, and the per-compile
  cap is 60s (was 20). inv259's O2 run killed the first compile
  (`tests/errors/arity.cud`) under parallel-start load and recorded a bare
  FAIL; the same binary and the O0 half both printed the expected diagnostic
  immediately. A timeout now reports `timeout 60s, exit 124`. The test is
  never skipped. No compiler change.

- `567ee01` `snap()` in `tests/os/lxwrite.sh` still hashes the GPT image with
  the Incudela partition range masked out (type GUID
  D0C2E3A1-6B7F-4F0A-9E11-466F72676546), so a write outside that range fails
  the test. The helper is now plain shell (`od`, `dd`, `sha256sum`) and
  matches the former python3 helper. No check is dropped.

- `0ddecd7` `nvme_init` prints the MSI-X Enable bit it finds on a kexec
  successor (`bi.kx_gen != 0`) before it calls `nv_msix_off`.
  `tests/os/lxwrite.sh`, which already kexecs with an Incudela NVMe disk
  attached, now requires `NVMe: I/O completions on MSI-X vector 0x53`,
  `kexec handoff OK`, and `NVMe: MSI-X Enable on handoff: off`. `hw_quiesce`
  must have left Enable off. Syscalls 408/409 stay `ktest_hooks` gated.
  The kernel unsafe cap stays 709.

- `7a5ad02` `hw_quiesce` now resets virtio-blk and drops MSI-X Enable so a
  leftover vector 0x50 cannot #GP a kexec successor. `vb_init` prints the
  Enable bit it finds on a successor (`bi.kx_gen != 0`) before it calls
  `vb_msix_off`. `tests/os/lxwrite.sh`, which already kexecs with the ESP
  virtio-blk attached, requires `virtio-blk: MSI-X Enable on handoff: off`.
  Legacy device-specific config is read at 0x14 when MSI-X is off and at
  0x18 while Enable is on. Syscalls 408/409 stay `ktest_hooks` gated.
  The kernel unsafe cap stays 709.

- `2ccea78` `ffs_user_ok` refuses a `/data` name that is `.` or `..`, or
  that contains a slash, a NUL, or a control byte (0x00..0x1F or 0x7F),
  in addition to the reserved kernel and object-store names. `run lxwrite`
  requires EACCES for `.`, `..` (open and unlink), and a name with a
  control byte (55 checks total). Those names were accepted as ordinary
  files without the check. Syscalls 408/409 stay `ktest_hooks` gated.
  The kernel unsafe cap stays 709.

- `2ccfb94` `cudseal --foreign` (and the Python reference) accepts a Linux
  ABI image with EI_OSABI = 0 when it has a PT_GNU_RELRO program header,
  as well as EI_OSABI = 3. Most static musl builds are OSABI 0; Incudela
  `fld` images are also OSABI 0 but do not emit GNU_RELRO, so `hello.raw`
  is still refused. `tests/cudseal/run.sh` requires a byte-identical
  Forge/Python result on a minimal OSABI 0 + GNU_RELRO ELF, and still
  refuses `hello.raw`.

- `556f3d6` The kernel's `elf_is_linux` matches the same shape: OSABI 3,
  or OSABI 0 with PT_GNU_RELRO. `image_verify`, exec, and Linux execve
  use it, so a sealed static musl binary is confined to the compat
  sandbox (reason 6) and a sandboxed `run` is allowed. user-build writes
  a tiny sealed-foreign OSABI 0 program (`osabi0`): a plain exec is
  refused with reason 6; `run osabi0` exits 0 in the sandbox; `seal_test`
  requires reason 6 and seven refusals when the file is on the ESP. The
  expected user-build artifact count is 143. The helper calls existing
  `le16`/`le32`, so the kernel unsafe report stays 168 / 0 / 659 / 7.
  Syscalls 408/409 stay `ktest_hooks` gated. The kernel unsafe cap
  stays 709.

- `dbd1c74` `seal_test` skips the osabi0 `seal_check` when
  `EFI/Incudela/bin/osabi0` is absent (the 61b3e85 kexec-old-to-new ESP,
  still the pre-migration `\EFI\Forge\` layout). When the image is
  present, it still requires reason 6 and seven refusals.
  `os/kexec-old-to-new` is unchanged. The kernel unsafe report stays
  168 / 0 / 659 / 7. Syscalls 408/409 stay `ktest_hooks` gated. The
  kernel unsafe cap stays 709.

- `4b59189` Coherent `MAP_SHARED` of Incudela FS files on `/data`.
  `MAP_SHARED+PROT_WRITE` requires `CAP_WRITE`: stores are visible to
  `read()` and `write()` is visible in the mapping in the same process;
  `munmap` and exit write the file back. `MAP_PRIVATE` is still a copy.
  `MAP_SHARED+PROT_WRITE` of an ESP / FAT file stays EACCES, as does a
  read-only `/data` fd. `run lxwrite` covers those cases (76 checks, up
  from 55). Stores into the mapping reuse lxwrite's unused `@unsafe`
  peek slot as `poke8`, so the audited unsafe report stays 4 0 4 0 and
  `tests/unsafe/baseline.txt` is unchanged. No new ESP file, so
  `os/kexec-old-to-new` and `seal_test` are unchanged. The personality
  stays 48 syscalls. The kernel unsafe report stays 168 / 0 / 659 / 7.
  Syscalls 408/409 stay `ktest_hooks` gated. The kernel unsafe cap
  stays 709.

- `8d6c5c2` AF_UNIX SOCK_STREAM `socketpair` (53) for the Linux
  personality: two connected bidirectional ends (`F_SOCK`). Close of
  one end is EOF on read and EPIPE on write for the other. SOCK_CLOEXEC
  is accepted on the type; SOCK_NONBLOCK is EINVAL; AF_INET is
  EAFNOSUPPORT; SOCK_DGRAM is ESOCKTNOSUPPORT; a nonzero protocol is
  EPROTONOSUPPORT. fstat is S_IFSOCK 0600; lseek is ESPIPE. `run lxipc`
  covers those cases (53 checks, up from 33). The earlier "54 checks,
  up from 34" count included the `def check(` helper and is corrected
  here and in `docs/BUILD_PLAN.md`. No new ESP file, so
  `os/kexec-old-to-new` and `seal_test` are unchanged. The personality
  is 49 syscalls. The kernel unsafe report stays 168 / 0 / 659 / 7.
  Syscalls 408/409 stay `ktest_hooks` gated. The kernel unsafe cap
  stays 709.

- `3dd9e34` A write to a pipe or an AF_UNIX SOCK_STREAM socket with no
  reader now raises SIGPIPE after returning EPIPE. The default action
  ends the writer (wait word `(128+13)<<8`, as for `run lxsig term`).
  `SIG_IGN` or a blocked SIGPIPE leaves the writer running and the
  write returns EPIPE. `run lxipc` covers both (62 checks, up from 53).
  No new ESP file, so `os/kexec-old-to-new` and `seal_test` are
  unchanged. The personality stays 49 syscalls. The kernel unsafe
  report stays 168 / 0 / 659 / 7. Syscalls 408/409 stay `ktest_hooks`
  gated. The kernel unsafe cap stays 709.

- `c50e631` AF_UNIX SOCK_STREAM `socketpair` accepts `SOCK_NONBLOCK`
  (alone or with `SOCK_CLOEXEC`). A non-blocking read or write that
  would wait returns EAGAIN. `fcntl` `F_SETFL` can set or clear
  `O_NONBLOCK` on an `F_SOCK` (`F_GETFL` reports it; other file types
  still reject a changing `F_SETFL`). `ppoll` reports real `POLLIN` /
  `POLLOUT` for sockets and waits when only sockets are in the set and
  none are ready; files, directories and the console stay always-ready,
  so ash read is unchanged. `pipe2` `O_NONBLOCK` stays EINVAL. At most
  8 socketpairs exist system-wide (documented as a known issue).
  `docs/linux-compat.md`'s stale "45 syscalls" sentence is now 49.
  `run lxipc` covers these cases (77 checks, up from 62). No new ESP
  file, so `os/kexec-old-to-new` and `seal_test` are unchanged. The
  personality stays 49 syscalls. The kernel unsafe report stays
  168 / 0 / 659 / 7. Syscalls 408/409 stay `ktest_hooks` gated. The
  kernel unsafe cap stays 709.

- `ba4dee4` `hw_quiesce` now drops xHCI MSI-X Enable and AHCI MSI
  Enable so leftover vectors 0x52 and 0x54 cannot #GP a kexec
  successor. `xhci_init` and `ahci_init` print the Enable bit they
  find on a successor (`bi.kx_gen != 0`) before they clear it.
  `os/drivers` already types through a USB keyboard and, after
  `hello usb`, types `kexec next` the same way; the log must contain
  `xHCI: MSI-X Enable on handoff: off`. `os/lxwrite` keeps its PS/2
  path and `kbd_irqs != 0` check. `os/efi-loader-gpt` requires
  `AHCI: MSI Enable on handoff: off`. No new ESP file, so
  `os/kexec-old-to-new` is unchanged. `os/result-count` stays 69.
  The kernel unsafe report stays 168 / 0 / 659 / 7. Syscalls
  408/409 stay `ktest_hooks` gated. The kernel unsafe cap stays 709.

- `e0245fc` AF_UNIX abstract `bind` (49), `listen` (50), `connect` (42),
  `accept` (43) and `accept4` (288) for the Linux personality, plus
  `socket` (41). Abstract names (`sun_path[0] == 0`) take a same-process
  SOCK_STREAM client/server through bind, listen, accept and connect.
  Pathname bind is EOPNOTSUPP until `/data` can hold the inode (the
  main `lxipc` boot has no Incudela partition). `connect` to a
  listening name completes immediately and queues the server end for
  `accept`. A write or read on an unbound socket is ENOTCONN. A
  missing name or a closed listener is ECONNREFUSED. A name already
  bound is EADDRINUSE. `accept4` accepts `SOCK_CLOEXEC` and
  `SOCK_NONBLOCK`. `F_SETFL` `O_NONBLOCK` on a listener makes an empty
  `accept` return EAGAIN. `SOCK_N` stays 8 (listeners and pairs share
  the table). `bind` and `connect` copy the `sockaddr_un` into locals;
  Cuditor array parameters are by-value and cannot be used as
  out-parameters. `run lxipc` covers these cases (109 checks, up from
  77). No new ESP file, so `os/kexec-old-to-new` and `seal_test` are
  unchanged. The personality is 55 syscalls. The kernel unsafe report
  stays 168 / 0 / 659 / 7. Syscalls 408/409 stay `ktest_hooks` gated.
  The kernel unsafe cap stays 709.

- `c115524` AF_UNIX `SOCK_DGRAM` for the Linux personality: `socketpair`
  and `socket` accept datagram sockets, and `bind` takes an abstract
  name (the abstract namespace is per type, so a stream and a datagram
  socket may share a name). `sendto` (44) and `recvfrom` (45) are the
  first six-argument calls after `mmap`: `syscall_do` reads r8 and r9
  from the frame. Messages keep their boundaries: the 4096-byte ring
  holds frames of a 3-byte header, the sender's abstract name and up
  to 512 data bytes. A longer message is EMSGSIZE and a short receive
  buffer drops the rest of the message; an empty datagram is a
  message. `recvfrom` reports the sender's name, or addrlen 0 if it
  has none; a bad addrlen pointer is EFAULT before the message is
  taken. `read` and `write` on a datagram socket are recv and send. A
  closed peer or a missing name is ECONNREFUSED; an unconnected
  socket with no destination is EDESTADDRREQ. `connect`, `listen` and
  `accept` on a datagram socket are EOPNOTSUPP (a default destination
  is not in this slice). On a stream socket `sendto` and `recvfrom`
  are send and recv. `ppoll` reports POLLIN for a queued message and
  POLLOUT when the destination ring has room. `SOCK_N` stays 8.
  `run lxipc` covers these cases (187 checks, up from 109), including
  a full ring (7 maximal frames, then EAGAIN) filled twice so frames
  wrap around the ring. The two earlier SOCK_DGRAM -> ESOCKTNOSUPPORT
  checks now use SOCK_RAW and expect the same errno. No new ESP file,
  so `os/kexec-old-to-new` and `seal_test` are unchanged. The
  personality is 57 syscalls. The kernel unsafe report stays
  168 / 0 / 659 / 7. Syscalls 408/409 stay `ktest_hooks` gated. The
  kernel unsafe cap stays 709.

- `cfa94b0` AF_UNIX `SOCK_DGRAM` default destination: `connect` (42)
  on a datagram socket sets a default destination (the abstract name
  of a bound datagram socket). `write` and `sendto` with no address
  use it; `sendto` with an address after connect is EISCONN.
  `recvfrom` drops messages whose sender is not that name. A missing
  name at connect or send is ECONNREFUSED. A pathname bind or connect
  stays EOPNOTSUPP (the main lxipc boot has no `/data` inode, so
  pathname sockets are deferred). `listen` and `accept` on a datagram
  socket stay EOPNOTSUPP. The destination is a name, not a table
  slot: if the bound socket is closed and another binds the same
  name, a later write goes there. `SOCK_CONN` still means a
  socketpair end. `run lxipc` covers these cases (209 checks, up from
  187). No new ESP file, so `os/kexec-old-to-new` and `seal_test` are
  unchanged. The personality stays 57 syscalls. The kernel unsafe
  report stays 168 / 0 / 659 / 7. Syscalls 408/409 stay
  `ktest_hooks` gated. The kernel unsafe cap stays 709.

- `0994d0a` `fld` implements GNU ld's `DATA_SEGMENT_ALIGN` form 2 when
  it saves a common page. Form 1 is `ALIGN(maxpage)+(.&(maxpage-1))`;
  form 2 is `ALIGN(maxpage)+((.+commonpage-1)&(maxpage-commonpage))`
  (page-aligned when the two page sizes are equal, as on this
  toolchain). ld switches when the form-1 `[base, DATA_SEGMENT_END)`
  span has `first && last &&` crosses a common page `&& first+last <=
  commonpage`. An AF_UNIX `lxipc` whose `.rodata` ended at offset
  `0xe26` with `.bss` `0x6e0` had placed the RW PT_LOAD at `0x40ae28`
  while GNU ld used `0x40a000` (`inv276`: `FAIL fld user/lxipc`). The
  hosted `--base` path uses the same `layout_exec` rule. The kernel
  layout still follows `examples/kernel/linker.ld` `ALIGN(4K)` between
  segments. A BSS-only PT_LOAD has `p_offset = vaddr & (align-1)`,
  matching GNU ld. `tests/fld/run.sh` adds `dsa-cross` and `dsa-fit`.
  `seed/fld-seed` is refreshed so `build.sh` still prints SEED TOOLS
  OK.

- `b36c285` AF_UNIX `getsockname` (51) and `getpeername` (52) report
  the local and peer address of a socket (an abstract name, or
  addrlen 2 if unnamed). A short buffer copies what fits and still
  reports the full length. On a connected stream, the accept end's
  local name is the listener's and the connect end's is the client's
  bind name; `getpeername` is the other end. A stream client may be
  bound or unbound before connect. A datagram socket after connect
  reports the default destination as the peer. Unconnected or
  listening sockets return ENOTCONN from `getpeername`. Pathname bind
  and connect stay EOPNOTSUPP (Incudela FS inodes are regular files,
  and the main lxipc boot has no `/data`). `SOCK_N` stays 8. `run
  lxipc` covers these cases (248 checks, up from 209). No new ESP
  file, so `os/kexec-old-to-new` and `seal_test` are unchanged. The
  personality is 59 syscalls. The kernel unsafe report stays
  168 / 0 / 659 / 7. Syscalls 408/409 stay `ktest_hooks` gated. The
  kernel unsafe cap stays 709.

- `f07da90` AF_INET `SOCK_DGRAM` loopback: `socket` (41) accepts
  AF_INET SOCK_DGRAM with protocol 0 or 17 (IPPROTO_UDP). AF_INET
  SOCK_STREAM is ESOCKTNOSUPPORT. `socketpair(AF_INET, ...)` stays
  EAFNOSUPPORT. bind accepts INADDR_ANY or INADDR_LOOPBACK; a
  non-loopback address is EADDRNOTAVAIL. Port 0 assigns an unused
  ephemeral port in 0xC000..0xEFFF. An overlapping bind (the same
  port, and INADDR_ANY overlaps every address) is EADDRINUSE. sendto
  and recvfrom deliver a datagram on loopback; a missing receiver
  drops the datagram and still returns n. connect sets a default
  destination and auto-binds an unbound socket; sendto with an
  address after connect is EISCONN; write with no destination is
  EDESTADDRREQ. getsockname and getpeername report a 16-byte
  sockaddr_in (unbound local is port 0 addr 0; unconnected
  getpeername is ENOTCONN). listen and accept stay EOPNOTSUPP. No
  NIC, no TCP, no IPv6. `SOCK_N` stays 8. `run lxipc` covers these
  cases (284 checks, up from 248). No new ESP file, so
  `os/kexec-old-to-new` and `seal_test` are unchanged. The
  personality stays 59 syscalls. The kernel unsafe report stays
  168 / 0 / 659 / 7. Syscalls 408/409 stay `ktest_hooks` gated. The
  kernel unsafe cap stays 709. AF_UNIX pathname bind remains
  deferred.

- `2c0f40d` `shutdown` (48) takes SHUT_RD, SHUT_WR or SHUT_RDWR on a
  connected stream or a datagram with a default destination (AF_UNIX
  socketpair or connect, or AF_INET SOCK_DGRAM after connect). An
  unconnected or listening socket is ENOTCONN; how greater than 2 is
  EINVAL; a non-socket is ENOTSOCK. SHUT_RD discards the receive
  buffer and later reads return 0; SHUT_WR makes later writes return
  EPIPE plus SIGPIPE and the peer's reads return 0 after draining.
  The fd stays open (`getsockname` still works). A second shutdown of
  the same how is idempotent. `SOCK_N` stays 8. `run lxipc` covers
  these cases (316 checks, up from 284). No new ESP file, so
  `os/kexec-old-to-new` and `seal_test` are unchanged. The
  personality is 60 syscalls. The kernel unsafe report stays
  168 / 0 / 659 / 7. Syscalls 408/409 stay `ktest_hooks` gated. The
  kernel unsafe cap stays 709. AF_UNIX pathname bind remains
  deferred.

- `6f26457` `setsockopt` (54) and `getsockopt` (55) take SOL_SOCKET
  options. `getsockopt` reports SO_TYPE, SO_ACCEPTCONN, SO_ERROR (0
  in this slice), SO_DOMAIN, SO_PROTOCOL (0 on AF_UNIX, 17 on
  AF_INET SOCK_DGRAM), SO_SNDBUF and SO_RCVBUF (the 4096-byte ring),
  and SO_REUSEADDR. `setsockopt` accepts SO_REUSEADDR (a nonzero int
  stores 1); other options and a level other than SOL_SOCKET are
  ENOPROTOOPT. SO_REUSEADDR lets two AF_INET SOCK_DGRAM sockets bind
  the same loopback port when both have the flag; it does not
  override EADDRINUSE on an AF_UNIX abstract name. A short
  `getsockopt` buffer copies what fits. `SOCK_N` stays 8. `run
  lxipc` covers these cases (375 checks, up from 316). No new ESP
  file, so `os/kexec-old-to-new` and `seal_test` are unchanged. The
  personality is 62 syscalls. The kernel unsafe report stays
  168 / 0 / 659 / 7. Syscalls 408/409 stay `ktest_hooks` gated. The
  kernel unsafe cap stays 709. AF_UNIX pathname bind remains
  deferred.

- `851a8d8` `sendto` (44) and `send` on a stream socket accept
  `MSG_DONTWAIT` and `MSG_NOSIGNAL` (other flags stay EOPNOTSUPP).
  `MSG_NOSIGNAL` returns EPIPE without raising SIGPIPE when the
  socket is shut or the peer is gone; a send without the flag still
  raises SIGPIPE. `MSG_DONTWAIT` makes a send that would wait
  return EAGAIN, including on a blocking stream fd. Datagram
  `dg_send` already accepted the flags but still called `lx_epipe()`;
  the shutdown path now honours `MSG_NOSIGNAL` too (AF_UNIX and
  AF_INET). `write` is unchanged (no flags, still SIGPIPE). `SOCK_N`
  stays 8. `run lxipc` covers these cases (410 checks, up from 375).
  No new ESP file, so `os/kexec-old-to-new` and `seal_test` are
  unchanged. The personality stays 62 syscalls. The kernel unsafe
  report stays 168 / 0 / 659 / 7. Syscalls 408/409 stay
  `ktest_hooks` gated. The kernel unsafe cap stays 709. AF_UNIX
  pathname bind remains deferred.

- `f664347` each Sock records `sid` (the sandbox instance id) and
  `owner` (the creating pid). `sid` is assigned at `run app`,
  inherited on fork (and so on socketpair ends and accept
  connections created in that instance), and kept across exec.
  Abstract-name and UDP loopback port lookup and in-use checks
  only see sockets with the same `sid` (default deny across
  sandboxes). A cross-sandbox manifest grant is not in this
  slice. A process may own at most `SOCK_PROC_MAX` (6) Sock
  objects; a further `socket`, `socketpair` or connecting
  allocation is EMFILE. `SOCK_N` stays 8 and is not raised.
  `run lxipc` covers the same-sandbox fork and the per-process
  cap; `run lxipc iso-srv` / `run lxipc iso-cli` (two sandboxes,
  no new ESP file) covers isolation (420 checks, up from 410).
  No new ESP file, so `os/kexec-old-to-new` and `seal_test` are
  unchanged. The personality stays 62 syscalls. The kernel
  unsafe report stays 168 / 0 / 659 / 7. Syscalls 408/409 stay
  `ktest_hooks` gated. The kernel unsafe cap stays 709. AF_UNIX
  pathname bind remains deferred.

- `956f057` the boot harness releases a third-element hold when
  any `|`-separated alternative appears in the serial log.
  `run lxipc iso-cli` now waits for `lxipc: iso-srv ready` or
  `no manifest /efi/forge/apps/lxipc.mf`, so `os/kexec-old-to-new`
  can finish the old 61b3e85 ISO session and type `kexec next`
  (that ESP has no lxipc manifest, so the ready line never
  appears). Current-kernel boots still wait for the ready line
  and still require `lxipc: sandbox isolation PASS`. `boot.py`
  is kept in sync. The kernel is unchanged.




- `321a745` `sendmsg` (46) and `recvmsg` (47) gather or scatter a
  `msghdr` iovec (`IOV_MAX` 1024). A datagram is one message
  (EMSGSIZE over 512 bytes). Ancillary data is deferred:
  `sendmsg` with a non-zero `msg_controllen` is EOPNOTSUPP;
  `recvmsg` accepts a control buffer and writes `msg_controllen`
  0. `sendmsg` flags are `MSG_DONTWAIT` and `MSG_NOSIGNAL`, as
  for `sendto`; `recvmsg` accepts `MSG_DONTWAIT` on stream and
  datagram sockets. A truncated datagram sets `MSG_TRUNC` in
  `msg_flags`. `SOCK_SEQPACKET` stays ESOCKTNOSUPPORT. `run
  lxipc` covers stream and datagram gather/scatter, named and
  inet sendmsg, and the error paths (453 checks, up from 420).
  No new ESP file, so `os/kexec-old-to-new` and `seal_test` are
  unchanged. The personality is 64 syscalls. The kernel unsafe
  report stays 168 / 0 / 659 / 7. Syscalls 408/409 stay
  `ktest_hooks` gated. The kernel unsafe cap stays 709. AF_UNIX
  pathname bind remains deferred.
- `42aacef` pathname AF_UNIX `bind` and `connect` (and datagram `sendto`) treat a
  pathname `sockaddr_un` as an in-sandbox namespace key: no host or
  Incudela FS inode is created or opened, and the main lxipc boot still
  has no `/data`. Pathname and abstract names stay distinct. Lookup is
  scoped to the sandbox instance (default deny across sandboxes).
  `SO_REUSEADDR` does not override EADDRINUSE on a name. `getsockname`,
  `getpeername` and `recvfrom` report a pathname with a trailing NUL in
  `addrlen` when it fits. `run lxipc` covers stream and datagram
  pathname bind, connect, sendto, getsockname, EADDRINUSE, distinct
  namespaces, and isolation (482 checks, up from 453). No new ESP file.
  The personality stays 64 syscalls. Syscalls 408/409 stay `ktest_hooks`
  gated. The kernel unsafe cap stays 709. The kernel unsafe report stays
  168 / 0 / 659 / 7. `SOCK_SEQPACKET`, AF_INET `SOCK_STREAM`, a real
  NIC / TCP stack, and IPv6 remain.
- `c66adca` AF_UNIX `SOCK_SEQPACKET` (type 5): `socket` and `socketpair`
  on AF_UNIX only (AF_INET stays ESOCKTNOSUPPORT). Bind, listen, accept
  and connect work like a stream (a new connected pair; a second
  connect is EISCONN; listen lookup matches the socket kind, so stream
  and sequenced-packet names stay in separate namespaces). Send and
  receive keep message boundaries with the same 3-byte frame format
  and `DG_MAX` (512) as `SOCK_DGRAM`. An unconnected send or recv is
  ENOTCONN. A closed peer is EOF on read and EPIPE plus SIGPIPE on
  write (or EPIPE without SIGPIPE if the send used `MSG_NOSIGNAL`).
  `sendmsg`/`recvmsg` gather or scatter one message (`MSG_TRUNC` on a
  short recv). `SO_TYPE` reports 5. `run lxipc` covers boundaries,
  truncation, EOF/EPIPE, abstract and pathname bind/listen/accept/
  connect, per-type names, and isolation (554 checks, up from 481).
  No new ESP file. The personality stays 64 syscalls. Syscalls
  408/409 stay `ktest_hooks` gated. The kernel unsafe cap stays 709.
  The kernel unsafe report stays 168 / 0 / 659 / 7. AF_INET
  `SOCK_STREAM`, a real NIC / TCP stack, and IPv6 remain. This batch
  also lists Kyle's end-of-plan features in `docs/BUILD_PLAN.md`
  (task manager, optional one-click add-on apps, and the hardware
  manager), scheduled only after all other work, all in Cuditor;
  they are listed only and not implemented.
- `dabcefc` AF_UNIX `SCM_RIGHTS` on `sendmsg`/`recvmsg` for `SOCK_STREAM`,
  `SOCK_DGRAM` and `SOCK_SEQPACKET`. Received fds are dups into the
  receiver's table with the same rights. Passing stays in the same
  sandbox sid (default deny). A short control buffer or a plain
  read/recvfrom sets `MSG_CTRUNC` and closes leftover fds; unread
  rights are closed when the message is dropped or the socket is
  closed or shut down for read. `SOCK_N` stays 8; a received socket
  fd that would put the process over `SOCK_PROC_MAX` (6) is not
  installed (`MSG_CTRUNC`). AF_INET `SCM_RIGHTS` is EOPNOTSUPP; a
  control buffer shorter than a cmsghdr is ignored; a null control
  with a non-zero controllen is EFAULT; a malformed cmsghdr is EINVAL;
  an unknown cmsg is EOPNOTSUPP.
  `run lxipc` covers stream, dgram and seqpacket passing, truncation,
  unread close, two fds, error paths, and the per-process budget
  (606 checks, up from 557). No new ESP file. The personality stays
  64 syscalls. Syscalls 408/409 stay `ktest_hooks` gated. The kernel
  unsafe cap stays 709. The kernel unsafe report stays 168 / 0 / 659
  / 7. AF_INET `SOCK_STREAM`, a real NIC / TCP stack, and IPv6 remain.
- `bbe39e4` AF_INET `SOCK_STREAM` loopback. `socket(AF_INET, SOCK_STREAM, 0
  or IPPROTO_TCP)` succeeds. bind, listen, accept and connect work on
  INADDR_ANY and INADDR_LOOPBACK. connect completes in-kernel (a connected
  pair is queued for accept). No NIC, no wire handshake, and no IPv6.
  Ports use the same ephemeral range and sandbox scoping as UDP (default
  deny across sandboxes). TCP and UDP have separate port spaces.
  SCM_RIGHTS on AF_INET stays EOPNOTSUPP. `socketpair(AF_INET, …)` stays
  EAFNOSUPPORT. AF_INET SOCK_SEQPACKET stays ESOCKTNOSUPPORT. `run lxipc`
  covers loopback connect, accept, bidirectional I/O, getsockname/getpeername,
  shutdown, protocol numbers, shared UDP/TCP ports, and isolation (654
  checks, up from 608). No new ESP file. The personality stays 64
  syscalls. Syscalls 408/409 stay `ktest_hooks` gated. The kernel unsafe
  cap stays 709. The kernel unsafe report stays 168 / 0 / 659 / 7. A real
  NIC / TCP stack, and IPv6 remain.
- `fe1e61c` fix: IRQ1 is edge-triggered and only `on_kbd` drained the
  8042, so a missed edge (or a short interrupts-off / vCPU-steal window)
  could leave scancodes in QEMU's 16-byte queue with no further IRQ.
  Cooked tty wakes only on newline and echoes at read time, so a typed
  line that never got Enter is silent until the 60 s stall. inv289c O2
  `os/bootpol-iommu-kexec` hung at `sh$ ` after `nosuch`; the missed
  command was PS/2 `ls /EFI/Incudela`, not `kexec next`. 14 unread tty
  chars, no newline wake, `kb_dropped=0`. `ps2_drain` now also runs from
  CPU 0's LAPIC timer; the hang probe adds `ps2_timer_rd`. IRQ1 targets
  the CPU that ran `input_init`, so every 8042 reader holds `ps2_lock`
  across status read, data read and dispatch (unserialized, two CPUs both
  read port 0x60 and the second got the stale byte: inv289d O0
  `os/kernel-uefi` typed `noosuch`). `type_keys` waits 0.1 s between
  sendkeys and counts a harness freeze during injection the same way the
  desktop path does. The kernel unsafe report is unchanged (168 / 0 /
  659 / 7). The cap stays 709.
- `fed21a9` fix: `sendmsg`/`recvmsg`/`sendto`/`recvfrom` kept their working
  state (bounce buffer, iovec and control pointers, parsed `SCM_RIGHTS`, the
  drop list, the parsed AF_UNIX name) in file-scope globals, but block in
  `wq_block_l` with `rq_lock` released, so another call (on the same CPU
  after a sleep, or on another CPU) overwrote them: scatter or cmsg writes to
  the wrong user addresses, lost or leaked passed fds, and fds parsed by one
  sandbox installed by another. The state is now a per-call `MsgCtx` on the
  kernel stack; dropped Files are put per call. The now-covered `fs_ssa_ppg`
  pop block leaves the optcov allow-list. `run lxipc` blocks a stream
  and a sequenced-packet receiver and a sender while the parent makes its own
  calls (684 checks, up from 656).
- `bcc18f2` fix: an AF_UNIX socket passed into its own queue (or a ring of
  them) and then closed kept its slot forever, counted against the owner's
  `SOCK_PROC_MAX` and, since `SOCK_N` (8) is global, eventually denied
  sockets to every sandbox. `sock_gc` (as Linux `unix_gc`) marks sockets
  reachable from an open fd and drops in-flight rights held only by
  unreachable sockets; it runs on socket close, process exit, `sendmsg` of a
  socket fd, and when allocation would fail. `run lxipc` covers self-pass,
  open-peer and two-pair rings and a reachable in-flight socket (714 checks).
  The kernel unsafe report is 169 / 0 / 660 / 7 (`file_sock_peek`); the cap
  stays 709. `tests/unsafe/baseline.txt` is 169 0 660 7.
- `e300ebf` fix: a listener that closed after its pending connection's
  client had closed freed that slot without draining it, so rights queued
  before accept leaked, and the next Sock in that slot (any sandbox) could
  `recvmsg` them. A closing listener now drains such connections first.
  `run lxipc` checks stream and sequenced-packet listeners and 4 new
  socketpairs (732 checks). No new ESP file. The personality stays 64
  syscalls. Syscalls 408/409 stay `ktest_hooks` gated.
- `1e80d8c` AF_INET SOCK_STREAM `connect` to any IPv4 address other than
  INADDR_ANY or INADDR_LOOPBACK is a real TCP active open over virtio-net or
  e1000 (new `examples/kernel/tcp.cudi`, QEMU user networking, 10.0.2.15).
  It needs a `/net` handle (new F_NET capability, opened by sh from a
  manifest `read /net` line): without one it is EACCES and the kernel logs the
  sandbox denial. No NIC is ENETUNREACH, no ARP reply EHOSTUNREACH, a RST
  ECONNREFUSED, no SYN-ACK ETIMEDOUT. The Sock pair's end 0 is the wire
  (buf10 is the retransmit queue, go-back-N with a 500 ms doubling RTO);
  FIN, EOF, shutdown and close work; one on-demand worker owns the NIC, is
  reaped at the end of the shell session and stopped by `hw_quiesce` before
  kexec. `run lxipc` 735 checks (up from 732); `run lxipc tcp` (21 checks)
  and the new `os/lxtcp` (70 expected results, up from 69) on a virtio-net
  boot and an e1000 boot with a guestfwd `tee` host peer that must receive
  exactly the 12030 bytes sent. No listen on the wire, UDP over the NIC or
  IPv6 yet. The personality stays 64 syscalls. Syscalls 408/409 stay
  `ktest_hooks` gated. The kernel unsafe report stays 169 / 0 / 660 / 7; the
  cap stays 709.
- `cd1ea33` AF_INET6 SOCK_STREAM: `socket` succeeds and `connect` is a real
  TCP active open over IPv6 on the same NICs and worker (`tcp6_connect` in
  `tcp.cudi`; guest fec0::15 on QEMU slirp's fec0::/64, NDP Neighbor
  Solicitation and Advertisement in place of ARP, router fec0::2, MSS 1440).
  The `/net` grant applies (EACCES without it). :: and ::1 are ECONNREFUSED,
  IPv4-mapped, link-local, multicast or no NIC ENETUNREACH, no Neighbor
  Advertisement EHOSTUNREACH, a RST ECONNREFUSED. getsockname and getpeername
  write a 28-byte sockaddr_in6. AF_INET6 bind and listen are EOPNOTSUPP and
  AF_INET6 SOCK_DGRAM ESOCKTNOSUPPORT in this slice. `run lxipc` 754 checks
  (up from 735); `os/lxtcp` (still 70 expected results) also runs
  `run lxipc tcp6 PORT` (21 checks) on both boots against the new Cuditor
  host peer `tests/os/tcp6peer.cud` on the host's [::1], which must receive
  exactly the 12030 bytes sent. The personality stays 64 syscalls. Syscalls
  408/409 stay `ktest_hooks` gated. No new `@unsafe`; the cap stays 709.
- `0aa4599` fix: NIC-side TCP ephemeral ports are allocated globally across
  sandboxes and picked at random in 49152..61439 (RFC 6056). `tcp_find` /
  `tcp6_find` match only the 4-tuple, and every sandbox shares the guest's
  one IPv4 and one IPv6 address, so a per-sandbox first-free port from 49152
  could give two sandboxes the same 4-tuple. Loopback names stay per sandbox.
  `os/lxtcp` (still 70 expected results) starts two sandboxes that connect to
  10.0.2.100:7777 at once; the host copy must contain both unique payloads
  and the local ports must differ. The personality stays 64 syscalls.
  Syscalls 408/409 stay `ktest_hooks` gated. No new `@unsafe`; the cap stays
  709.
- `c4d07d5` fix: `os/lxtcp` types `run lxipc tcp2 b` only after a's
  `established local port` line is already on the console, and a holds the
  connection for 8 s after that line so it is still up when b connects
  (inv294 O2 failed on e1000 when the two serial lines interleaved; both
  connections had distinct ports and both processes passed). The markers and
  greps for that string are unchanged. The personality stays 64 syscalls.
  Syscalls 408/409 stay `ktest_hooks` gated. No new `@unsafe`; the cap stays
  709.

- `d2f52cb` inbound AF_INET TCP over virtio-net and e1000 (passive open): a
  SOCK_STREAM socket bound to 10.0.2.15 with the `/net` grant (EACCES
  without it; the port global across sandboxes, else EADDRINUSE) and put in
  listen takes SYNs from the wire. `tcp.cudi` answers with a SYN-ACK (new
  Tcb state TS_SYNR), the peer's ACK queues an ESTABLISHED connection, and
  accept returns a new fd with the peer's sockaddr_in. No listener, a full
  backlog (queued plus handshakes in progress) or no free Tcb/Sock gets a
  RST. An INADDR_ANY listener stays loopback only; AF_INET6 bind and listen
  stay EOPNOTSUPP in this slice. `os/lxtcp` adds `run lxipc tcpin` (33
  checks on each NIC) with the new Cuditor host peer
  `tests/os/tcpinpeer.cud` connecting in through a QEMU hostfwd: EACCES,
  RST with no listener, 12000 bytes in and echoed (host-side cmp),
  EADDRINUSE, and backlog 1 full -> RST with the queued connection still
  accepted. os/lxtcp stays one result (70). The personality stays 64
  syscalls. Syscalls 408/409 stay `ktest_hooks` gated. No new `@unsafe`; the
  cap stays 709.

- `81aee87` e1000 receive filter: `net.cudi` zeroed the whole multicast
  table and RCTL has no MPE, so the 82540EM dropped every multicast frame,
  including a Neighbor Solicitation for fec0::15 to its solicited-node
  group. QEMU user networking never multicasts at the guest, so outbound
  IPv6 never showed it. The two groups the stack needs are now set in the
  MTA: all-nodes ff02::1 (hash 0x010) and ff02::1:ff00:15 (hash 0x150).
  Legacy virtio-net has no filter.

- `10f2952` inbound AF_INET6 TCP over virtio-net and e1000 (passive open):
  an AF_INET6 SOCK_STREAM socket bound to [fec0::15] with the `/net` grant
  (EACCES without it) and put in listen takes SYNs from the wire through
  the passive open now shared with IPv4 (`tcp_syn_open`): SYN-ACK, backlog,
  accept returning a new fd and a 28-byte sockaddr_in6, and a RST for no
  listener, a full backlog or no free Tcb/Sock. 10.0.2.15 and fec0::15
  share one NIC port space, global across sandboxes (EADDRINUSE). A bind to
  :: or ::1 stays EOPNOTSUPP because there is no AF_INET6 loopback; this
  limit is documented. `os/lxtcp` adds one boot per NIC (`run lxipc
  tcpin6`, 37 checks) on a QEMU stream netdev to the new Cuditor host peer
  `tests/os/tcpin6peer.cud` (fec0::98), since QEMU 10's hostfwd is IPv4
  only. The peer waits for the guest's ready signal (a refused connect to
  [fec0::98]:7000), then checks NDP, 12000 bytes in and echoed (host-side
  cmp), RST with no listener, and backlog 1 full -> RST with the queued
  connection still accepted. `run lxipc` is 756 checks. os/lxtcp stays one
  result (70). The personality stays 64 syscalls. No new `@unsafe`; the cap
  stays 709.

- `40cdfcc` nonblocking AF_INET and AF_INET6 SOCK_STREAM connect over virtio-net
  and e1000: a connect on an O_NONBLOCK socket (SOCK_NONBLOCK or F_SETFL) to a
  remote address returns EINPROGRESS once the Tcb is claimed. The TCP worker
  finishes the handshake: ppoll reports POLLOUT and SO_ERROR is 0 on success, or
  POLLERR and SO_ERROR holds the errno (EHOSTUNREACH, ECONNREFUSED, ETIMEDOUT;
  cleared when read) on failure. A second connect while the handshake is in
  progress is EALREADY; after success, EISCONN. Immediate failures (EACCES
  without `/net`, ENETUNREACH, and so on) are still returned from connect. A
  close during EINPROGRESS drops the Tcb (RST if a SYN was sent). `os/lxtcp`
  (still one result, 70) extends `run lxipc tcp` and `run lxipc tcp6` to 33
  checks each (up from 21), including a third handshake-only IPv6 connection the
  host peer now serves (N=3; the host copy stays 12030 bytes). The personality
  stays 64 syscalls. No new `@unsafe`; the report stays 169 / 0 / 660 / 7, the
  cap 709.

- `3539875` TCP TIME_WAIT over virtio-net and e1000, IPv4 and IPv6: when we
  close first (our FIN before the peer's, or both cross) and both FINs are
  ACKed, the Tcb enters TIME_WAIT instead of being freed at once; the Sock is
  released as before. The 4-tuple is held for 2 MSL: 60 s by default (MSL
  30 s, as Linux); the boot token `incudela.tcp_tw_ms=N` (1000..60000) sets
  it, and `tests/os/lxtcp.sh` boots its slirp runs with 3000. A retransmitted
  peer FIN is ACKed again and restarts 2 MSL; a SYN or RST for the 4-tuple is
  ignored (RFC 1337). Its local port stays in use: bind is EADDRINUSE unless
  SO_REUSEADDR is set, and a connect on the same 4-tuple is EADDRNOTAVAIL. A
  passive close still frees at once; the 2 s abort when the peer never sends
  its FIN is unchanged. TCP_N grows from 4 to 8, and with every Tcb busy the
  TIME_WAIT Tcb closest to expiry is recycled. The end of the shell session
  prints one `tcp: TIME_WAIT` summary line. `os/lxtcp` (still one result, 70)
  extends `run lxipc tcp` and `run lxipc tcp6` to 39 checks each (up from 33);
  the host copy stays 12030 bytes. The personality stays 64 syscalls. No new
  `@unsafe`; the report stays 169 / 0 / 660 / 7, the cap 709.

- `0b57b94` kernel TCP log lines (established, accepted, connect failed, SYN
  refused, the TIME_WAIT summary) are printed under the same console lock user
  `write()` takes, so each stays one contiguous line. inv299 O0 failed
  `os/lxtcp` on the virtio-net boot only because the worker's established line
  for the handshake-only non-blocking connect interleaved character-by-character
  with lxipc's `tcp PASS` mark (qemu rc=33, 155 s; the guest itself finished
  cleanly, 39 checks, exit 0). e1000 in that run, and O2 and os-alone, passed.
  The lxtcp.sh markers are not loosened. No new `@unsafe`; the report stays
  169 / 0 / 660 / 7, the cap 709.

- `a8fbdab` UDP over virtio-net and e1000, IPv4 and IPv6 (new
  `examples/kernel/udp.cudi`): an AF_INET or AF_INET6 SOCK_DGRAM socket
  bound to 10.0.2.15 or [fec0::15] (the `/net` grant, else EACCES; one UDP
  port space for both families, global across sandboxes, separate from
  TCP), or sending / connecting off the machine (auto-bound to the NIC
  address; the routing rules of a TCP connect, ENETUNREACH; port 0 EINVAL),
  exchanges datagrams over the NIC. `socket(AF_INET6, SOCK_DGRAM)` now
  succeeds. A send queues the datagram (at most 512 bytes, 4 in flight, else
  ENOBUFS) for the TCP worker, which resolves the next hop by ARP or NDP and
  sends it; received datagrams for our address are checksum-verified and
  queued with the sender as a sockaddr_in or sockaddr_in6. No ICMP port
  unreachable; INADDR_ANY stays loopback only and :: / ::1 stay EOPNOTSUPP.
  The end of the shell session prints one `udp:` counter line under the
  console lock. `os/lxtcp` (still one result, 70) adds `run lxipc udp PORT`
  (45 checks) on both slirp boots against the new freestanding Cuditor host
  peer `tests/os/udppeer.cud`: per family 24 datagrams of 500 bytes and a
  connected 30-byte one echoed (each host copy must be the same 12030 bytes
  as TCP's), the errors, and on IPv4 500 bytes in through a QEMU
  `hostfwd=udp` to 10.0.2.15:7001 and back; the summary must read 52 sent,
  52 received, 0, 0, 0. `run lxipc` is 761 checks (up from 756). The
  personality stays 64 syscalls. No new `@unsafe`; the report stays
  169 / 0 / 660 / 7, the cap 709.

- `3736f31` ICMP port unreachable gives a connected UDP socket ECONNREFUSED,
  over virtio-net and e1000, IPv4 and IPv6 (`examples/kernel/udp.cudi`
  `udp_icmp` / `udp6_icmp`, reached from `tcp_in` and `tcp6_icmp`). A
  destination unreachable (IPv4 type 3 code 3, ICMPv6 type 1 code 4) whose
  quoted header is one of our UDP datagrams sets ECONNREFUSED on the NIC UDP
  socket on the quoted source port if that socket is connected to exactly the
  quoted destination (POLLERR; the next recv, send or SO_ERROR returns it once
  and clears it, ahead of queued data); an unconnected socket ignores it, as
  Linux without IP_RECVERR. QEMU's libslirp 4.8 forwards the host's port
  unreachable (it sets IP_RECVERR on its host UDP socket), which a pcap showed
  on both families. We send no ICMP. The end of the shell session prints one
  more `udp:` line under the console lock. `os/lxtcp` (still one result, 70)
  runs `run lxipc udp PORT CPORT` (78 checks, up from 45); `tests/os/udppeer.cud`
  also binds and releases a closed port, per family one unconnected and three
  connected datagrams go to it, and the connected socket must show POLLERR,
  then ECONNREFUSED from read, write and SO_ERROR once each. The kernel's ppoll
  ignores its timeout, so the test waits on POLLIN where an error is due and
  on POLLIN|POLLOUT to prove there is none (a first draft with a 1 s POLLIN
  timeout hung on that, not on the ICMP path). The first summary line now reads
  60 sent (the 8 probes), 52 received, 0, 0, 0, and `udp: 8 port unreachable:
  6 to a connected socket (ECONNREFUSED), 2 ignored ..., 0 for no socket` is
  required; no earlier mark, host-copy size or timeout changed. The personality
  stays 64 syscalls; no new `@unsafe` (169 / 0 / 660 / 7), the cap 709;
  INADDR_ANY and :: stay not NIC-wide.

- `820a3c9` SO_REUSEADDR shares NIC UDP ports, over virtio-net and e1000,
  IPv4 and IPv6 (`examples/kernel/udp.cudi` `udp_port_conflict_l`,
  `udp_lookup_l`). A NIC UDP port (one space for both families) may be bound
  again when the new socket and every socket on it set SO_REUSEADDR before
  their bind and all are in one sandbox; one side without it, or another
  sandbox (the NIC port space is global), stays EADDRINUSE. Port 0 still picks
  an unused port. Received datagrams and ICMP port unreachables go to the
  socket connected to exactly the remote, else the most recently bound
  unconnected one, never one connected elsewhere (Linux compute_score order);
  before, the first socket in slot order took everything. `run lxipc udp PORT
  CPORT` is 113 checks (up from 78) and sends no extra datagram: per family the
  sharing and EADDRINUSE rules (also across families), a twin connected to the
  closed port gets none of the 24 echoes, an unconnected twin bound after the
  connected socket misses its echo, and on IPv4 the newer of two sockets on
  7001 gets the inbound 500 bytes. lxtcp.sh requires the seven new lines on
  both NICs; the summaries (60 sent, 52 received; 8 port unreachable 6 / 2 /
  0) and the 12030-byte host copies are unchanged. The personality stays 64
  syscalls; no new `@unsafe` (169 / 0 / 660 / 7), the cap 709; INADDR_ANY and
  :: stay not NIC-wide.

- `d41c62b` IPv4 broadcast on NIC UDP sockets, over virtio-net and e1000
  (`examples/kernel/udp.cudi` `udp_bcast4`, `udp_bdeliver`; `sock.cudi`
  `Sock.bcast`; `tcp.cudi` `tcp_in`). SO_BROADCAST (SOL_SOCKET 6) is get and
  set; a datagram to 255.255.255.255 or 10.0.2.255 without it is EACCES, as
  Linux (before: ENETUNREACH), from a socket bound to 127.0.0.1 or INADDR_ANY
  still ENETUNREACH; with it the datagram goes to ff:ff:ff:ff:ff:ff with no
  ARP. A datagram socket may bind 255.255.255.255 or 10.0.2.255 with /net (one
  NIC port space, the same SO_REUSEADDR rules); a received broadcast is copied
  to every socket bound to exactly that address and port, not to a socket
  bound to 10.0.2.15 and not to INADDR_ANY (loopback only here). Broadcasts get
  their own `udp: IPv4 broadcast:` summary line. `run lxipc udp PORT CPORT` is
  121 checks (up from 113): the old `sendto 10.0.2.255` check now expects
  EACCES, and one limited broadcast reaches udppeer through slirp (logged, not
  echoed); 60 sent / 52 received, 8 port unreachable 6 / 2 / 0 and the
  12030-byte copies are unchanged. Directed broadcast is tested only on a new
  stream-netdev boot per NIC to the raw-Ethernet peer `tests/os/bcastpeer.cud`
  (`run lxipc udpbc`, 23 checks), never through slirp, which would pass
  10.0.2.255 to the host's real network; `os/lxtcp` stays one result
  (expected-results 70). Multicast, IGMP and MLD are not in this slice. The
  personality stays 64 syscalls; no new `@unsafe` (169 / 0 / 660 / 7), the cap
  709; INADDR_ANY and :: stay not NIC-wide.

- `fa4aab5` IPv4 and IPv6 multicast on NIC UDP sockets, over virtio-net and e1000
  (`examples/kernel/udp.cudi` `udp_mc_setsockopt`, `udp_mdeliver`,
  `udp_mc_sync_l`; `net.cudi` `e1000_mta_load`; `sock.cudi`, `tcp.cudi`
  `tcp_in` / `tcp6_in`). IP_ADD_MEMBERSHIP / IP_DROP_MEMBERSHIP (IPPROTO_IP,
  ip_mreq or ip_mreqn) and IPV6_ADD_MEMBERSHIP / IPV6_DROP_MEMBERSHIP
  (IPPROTO_IPV6, ipv6_mreq) join and leave a group per datagram socket with
  Linux's errnos (EPROTO, EINVAL, ENODEV, EADDRINUSE, EADDRNOTAVAIL, ENOBUFS
  past 8 memberships; EACCES without /net); close ends them. The e1000
  multicast table now follows the joined groups (the two NDP groups stay);
  legacy virtio-net is promiscuous. A datagram socket may bind 224.0.0.0/4 or
  an ff00::/8 group of scope 3..e and then gets a copy of every datagram to
  that group and port while any socket has joined it (Linux's default
  IP_MULTICAST_ALL); a datagram for a group nobody joined is dropped
  uncounted. A send to a group goes to its 01:00:5e / 33:33 MAC with TTL /
  hop limit 1 and no ARP or NDP. New `udp: multicast:` summary line, apart
  from the unicast counts. Tested only on a new stream-netdev boot per NIC to
  the raw-Ethernet peer `tests/os/mcastpeer.cud` (`run lxipc udpmc`, 52
  checks), never through slirp; `os/lxtcp` stays one result (expected-results
  70) and every earlier mark is unchanged (60 / 52, 8 / 6 / 2 / 0, 12030
  bytes, udp 121, udpbc 23). Not in this slice: IGMP and MLD (none are sent;
  nothing on a test link could check a report), IP_MULTICAST_LOOP (no
  loopback of our own group datagrams), IP_MULTICAST_TTL / IF, source filters,
  ff01 / ff02 groups, v4-mapped joins. The personality stays 64 syscalls; no
  new `@unsafe` (169 / 0 / 660 / 7), the cap 709; INADDR_ANY and :: stay not
  NIC-wide.

- `35c6ff3` IPv4 and IPv6 UDP fragment reassembly on NIC UDP sockets, over virtio-net and
  e1000, receive only (`examples/kernel/udp.cudi` `udp_frag`, `udp_frag_done`,
  `udp_frag_expire`; `tcp.cudi` `tcp_in` / `tcp6_in`; `net.cudi` `net_init`). Before,
  `tcp_in` dropped every IPv4 frame with MF or a fragment offset and `tcp6_in` every
  IPv6 frame whose next header was not 58 / 17 / 6, uncounted. Now an IPv4 fragment of
  protocol 17 with a 20-byte header, and an IPv6 frame whose next header is 44
  (Fragment) followed by 17, to 10.0.2.15 / fec0::15 in our unicast MAC goes to a
  4-slot table keyed by family, source, destination and ID, its bytes copied into
  one `dma_alloc` page (UDP header + 512 per slot, an 8-byte-block bitmap). A
  datagram is handed over only when complete, rebuilt as a synthetic Ethernet + IP
  frame (UDP header at offset 0 of the payload, the IPv4 header checksum recomputed)
  through the existing `udp_in` / `udp6_in` with their length and checksum checks.
  A fragment past UDP header + 512 drops the datagram as too big, an overlap drops
  the whole datagram (RFC 5722, the same for IPv4), a new datagram with no free slot
  is dropped as table full, and a slot pending 30 s (IPv4) / 60 s (IPv6) or at the
  end of the session is dropped as incomplete. New `udp: fragments:` summary line;
  reassembled datagrams count in `udp:` as received. Tested only on a new
  stream-netdev boot per NIC to the raw-Ethernet peer `tests/os/fragpeer.cud`
  (answers ARP and NS; `run lxipc udpfr`, 18 checks), never through slirp: per family 400
  bytes in 3 fragments in order and reversed, two interleaved 300-byte datagrams,
  a 600-byte one (too big), an overlapping set and one missing its middle
  fragment, then a sync datagram; `udp: 4 datagrams sent, 10 received, ...` and
  `udp: fragments: 36 received, 8 datagrams reassembled, 2 too big, 2
  overlapping, 0 table full, 2 incomplete`. `os/lxtcp` stays one result
  (expected-results 70) and every earlier mark is unchanged (60 / 52, 8 / 6 / 2 /
  0, 12030 bytes, udpbc, udpmc). Not in this slice: ICMP reassembly time exceeded,
  fragmented TCP and ICMP (still dropped uncounted), broadcast and multicast
  fragments, other IPv6 extension headers, IPv4 options on fragments, sending
  fragments (DG_MAX 512 stays under the MTU; IPv4 goes out with DF). The
  personality stays 64 syscalls; no new `@unsafe` (169 / 0 / 660 / 7), the cap
  709; INADDR_ANY and :: stay not NIC-wide.

- `544900e` TCP ECONNRESET on a peer RST of an established connection, over virtio-net
  and e1000, IPv4 and IPv6 (`examples/kernel/tcp.cudi` `tcp_drop_l`, `tcp_in` /
  `tcp6_in`; `sock.cudi` stream read, write and poll). A window-ok RST stores
  ECONNRESET in `Sock.soerr` (POLLERR|POLLHUP; a following read, write or
  SO_ERROR returns it once, then a further read is 0 and a further write is
  EPIPE, with no SIGPIPE on the first write). A RST to SYN_SENT is still
  ECONNREFUSED; retransmit exhaustion still drops with no soerr. Tested on the
  slirp boots: guestfwd 10.0.2.100:7779 and an IPv6 `tests/os/rstpeer.cud`
  listener abort-close (SO_LINGER 0) after one write; `run lxipc tcp` and
  `tcp6 PORT RSTPORT` each use three connections and require POLLERR, then
  ECONNRESET once each from read, write and SO_ERROR. Those connections are
  not part of the 12030-byte copies and do not enter TIME_WAIT. `os/lxtcp`
  stays one result (expected-results 70) and every earlier mark is unchanged
  (60 / 52, 8 / 6 / 2 / 0, 12030 bytes, inbound ok, limited broadcast seen,
  SO_REUSEADDR, IPv4 broadcast, multicast, fragment marks on fr boots only).
  Not in this slice: ETIMEDOUT on retransmit exhaustion, IPv6 inbound through
  a stream netdev, ICMP errors other than port unreachable, sending ICMP port
  unreachable, a ppoll timeout. The personality stays 64 syscalls; no new
  `@unsafe` (169 / 0 / 660 / 7), the cap 709; INADDR_ANY and :: stay not
  NIC-wide.

- `8625f1f` Inbound UDP over IPv6 through a stream netdev, over virtio-net and
  e1000 (the IPv6 twin of the UDP slice's hostfwd inbound check; QEMU 10's
  hostfwd is IPv4 only). Test only, no kernel change: on the `tcpin6` boots
  `tests/os/tcpin6peer.cud` gains a second address, fec0::97 at
  52:54:00:00:00:97, that the guest has never talked to, and sends 500 bytes
  from [fec0::97]:40010 to [fec0::15]:7001, where `run lxipc tcpin6` bound two
  SO_REUSEADDR datagram sockets before its ready signal. The newer one must get
  every byte from [fec0::97]:40010 (28-byte sockaddr_in6) and echo them; the
  peer requires the kernel's Neighbor Solicitation for fec0::97 first and the
  echo in a frame to that MAC with a good checksum, then sends `IN6 ok`; the
  older socket gets EAGAIN. `tcpin6` is 46 checks (from 37). `os/lxtcp` stays
  one result (expected-results 70); the `lxtcp6in` boots add the two
  `lxipc: tcpin6: udp:` marks and `udp: 1 datagrams sent, 2 received, 0 for no
  socket, 0 unresolved, 0 dropped`, and the peer log must show its step U line.
  Every earlier mark is unchanged. Not in this slice: ETIMEDOUT on retransmit
  exhaustion, ICMP errors other than port unreachable, sending ICMP port
  unreachable, a ppoll timeout. The personality stays 64 syscalls; no new
  `@unsafe` (169 / 0 / 660 / 7), the cap 709; INADDR_ANY and :: stay not
  NIC-wide.

- `afb90f7` ICMP errors other than port unreachable on NIC UDP and TCP sockets,
  IPv4 and IPv6, over virtio-net and e1000 (item 9(b)). `udp.cudi` now handles
  IPv4 destination unreachable (codes 0..15) and time exceeded, and ICMPv6
  destination unreachable, packet too big and time exceeded, with Linux's
  `icmp_err_convert` / `icmpv6_err_convert` errno and fatal flag. A UDP socket
  behaves as Linux without IP_RECVERR: a connected socket keeps only a hard
  error (fragmentation needed / packet too big: EMSGSIZE; administratively
  prohibited: EHOSTUNREACH, IPv6 EACCES; POLLERR, returned once by recv, send
  or SO_ERROR), and sees nothing for net unreachable, host unreachable or time
  exceeded; an unconnected socket ignores all. `tcp.cudi` `tcp_icmp_err`: an
  ICMP error quoting our SYN (sequence number must match) fails a SYN_SENT
  connect with ENETUNREACH, EHOSTUNREACH or ECONNREFUSED (port unreachable for
  a SYN used to be dropped, so the connect ended in ETIMEDOUT); fragmentation
  needed / packet too big, a wrong sequence number and any other state change
  nothing. Two new session-end counter lines, printed only when nonzero. New
  `tests/os/icmppeer.cud` (stream-netdev peer injecting the errors), `run lxipc
  udpicmp` (91 checks), `FORGE_BOOT_LXICMP` in `boot.cud`, `onei` in
  `lxtcp.sh`: additive marks, every earlier mark unchanged, `os/lxtcp` still
  one result (expected-results 70). Not in this slice: IP_RECVERR, path MTU
  discovery, ICMP parameter problem, soft errors on established TCP,
  ETIMEDOUT on retransmit exhaustion, a ppoll timeout. The personality stays
  64 syscalls; no new `@unsafe` (169 / 0 / 660 / 7), the cap 709; INADDR_ANY
  and :: stay not NIC-wide.

- `8d5e8b6` Sending ICMP port unreachable ourselves for unicast NIC UDP, IPv4 and
  IPv6, over virtio-net and e1000 (item 9(c)). A datagram to 10.0.2.15 or
  fec0::15 for a port no NIC socket is bound to was dropped and counted
  (`udp_nosock`) with no reply; Linux would send ICMP destination unreachable /
  port unreachable (IPv4 type 3 code 3, ICMPv6 type 1 code 4). The worker now
  does that (`udp.cudi` `udp_unreach_out`): the message quotes the original IP
  header and the 8-byte UDP header and goes to the sender's address and
  link-layer address. Broadcast and multicast still send none, a full ring and
  a datagram longer than DG_MAX still send none, and a TCP SYN to a closed port
  is still a RST (`tcp_rst_syn`), not ICMP, as Linux. The replies are rate
  limited as Linux does (RFC 4443 2.4(f)): the host-wide bucket (10000 per
  second, 10000 deep) is checked first without being charged, then a
  per-destination bucket (8 entries, least recently used evicted; one reply
  costs one timeout, 1000 ms for IPv4 and 100 ms for IPv6, six are kept and a
  new destination starts full: a burst of 6, then one per timeout), and only a
  reply that passed both takes a host-wide credit, so a probe the
  per-destination limit refuses costs the shared counter nothing (the 2024
  side-channel fix). A session-end line `udp: N port unreachable sent, M
  rate-limited` is printed only when nonzero. A boot self-test with injected
  time (`kdbg_icmp_rl`, not in a release kernel) covers the table, the
  host-wide bucket and the order. New
  `tests/os/unreachpeer.cud`, `run lxipc udpur`, `FORGE_BOOT_LXICMPOUT` in
  `boot.cud`, `oneu` in `lxtcp.sh`: additive marks, every earlier mark
  unchanged, `os/lxtcp` still one result (expected-results 70). The `oneu`
  peer also sends a burst of 8 datagrams from 10.0.2.96 and fec0::96 to the
  closed port and requires exactly 6 replies, none more, and one after the
  timeout. Not in this slice: Linux's random 0..2 host-wide credits per reply
  (ours is exactly one), quoting more than IP+8 bytes, other ICMP types we
  send, ICMP for a too-big datagram that never reaches `udp_nosock`, ETIMEDOUT
  on retransmit exhaustion, a ppoll timeout. The personality stays 64 syscalls;
  no new `@unsafe` (169 / 0 / 660 / 7), the cap 709; INADDR_ANY and :: stay not
  NIC-wide.

- `ffafcf5` `tests/os/lxtcp.sh` stream-netdev peers no longer depend on host timing
  (test harness only, no kernel change). inv313 O0 failed on icmppeer's "SYN to 7062
  twice": the peer required every SYN exactly once, which assumed the guest -> QEMU ->
  peer -> guest round trip stays under the guest's 500 ms SYN RTO; the guest failed the
  connect on the delayed ICMP all the same. icmppeer now answers each connect once (its
  first SYN) and fails a SYN for a step once the guest has sent anything later (its next
  SYN or datagram, which follows its handling of the error), a second connect, more than
  TCP_SYN_TRIES (4) SYNs or a step out of order; a retransmit before that point is logged
  with every SYN's counted time, not answered, so the kernel's ICMP counters stay exact.
  unreachpeer's burst counts end at the guest's reply to an ARP request sent after the
  datagrams instead of a fixed 600 ms. inv312's lxtcp6in / lxtcpfr HANGs were box
  freezes (334 s, 283 s) longer than the peers' fixed 300 s ready windows: every stream
  peer now counts its windows as `boot.cud` does (freezes over 3 s not counted, each
  logged, a FAIL line ending `[host stall: box frozen Ns inside peer window]`), `run lxipc
  tcpin6` / `udpfr` stop with a FAIL after a failed ready signal instead of blocking into a
  HANG, and the one6 / onef boots make their informational retry with a fresh peer. Every
  earlier check and mark is kept or tightened; os/lxtcp is still one result.

- `71d04f0` PS/2 bytes are no longer lost while CPU 0 takes no interrupts (inv313 O2
  `os/lxtcp6in-e1000` HANG: kbdd restarted after `crash k 4`, the line's Enter never
  arrived). IRQ1 goes to CPU 0 and the inv289 timer drain ran on CPU 0 only, so while
  CPU 0 was out QEMU's 16-byte PS/2 queue filled and dropped every later scancode
  (`hw/input/ps2.c` `ps2_queue_noirq`). Every other CPU's LAPIC timer now compares CPU
  0's tick count with the one it saw last tick; after 2 of its own ticks without a CPU 0
  tick it drains the 8042 under the new `spin_trylock` (never waits; lock order
  `ps2_lock` -> `rq_lock` unchanged). The drain is in both kernels. Test/debug only: a
  `ps2 drain:` line after the shell session, hang-probe fields and a 64-entry ring of
  the last bytes read (printed in `LOG.hangN`), and a boot self-test of the 2-tick rule.
  Test hook `crash s MS` (syscall 408 b=5, `ktest_hooks` gated) routes IRQ1 to CPU 0 and
  holds CPU 0 IF=0 for MS ms after its next keyboard byte. New `os/ps2-stall` types
  `hello Stall Line OK 1234567` (64 scancodes, the usual pace) through a 3 s stall and
  `os/ps2-stall-drain` needs bytes drained by other CPUs: os/ goes from 70 to 72
  results. Deterministic, one QEMU at a time: with the drain disabled (control build)
  `os/ps2-stall` HANGs 10/10 (two rounds of 5; QEMU trace 47 of 64 scancodes dropped,
  queue at 16; the ring shows the first byte, then the 16 queued bytes read together 3.0
  s later); with it, 20/20 at O2 and 20/20 at O0 (63-65 bytes drained by other CPUs per
  boot, 0 drops). A first O2 round, before the hook routed IRQ1, had all keys arrive in
  20/20 but `os/ps2-stall-drain` FAIL 1/20: that boot's line was read by IRQ1 on another
  CPU (IRQ1 follows the CPU that ran `input_init`) and the stall came later on a CPU 0
  timer read, so the hook now routes IRQ1 to CPU 0 and the report line counts it. A
  54-boot natural-rate kbdstress A/B (ee62a48 against the pp1 batch, 7 busy loops) hung
  0 times and dropped 0 bytes on either arm. `tests/kernel-release` also checks that the
  report and ring are test/debug only and the drain is kept. Every earlier mark, the
  hang rule and the typing pace are unchanged; no new `@unsafe` (169 / 0 / 660 / 7), the
  cap 709.
- `44ffd36` SYN-RCVD caps against a SYN flood (Strategist item 1 of the Dec 3 review;
  security Medium, remote DoS; no SYN cookies). Each passive open in progress (`tcp.cudi`
  TS_SYNR) holds a Tcb and a Sock for about 7.5 s whether or not the peer exists, so a
  few SYNs that never ACK could hold every Tcb or most of the 8 shared Socks and block all
  TCP, outbound included, for every sandbox. `tcp_syn_open` now asks `tcp_synr_why`
  first: the backlog check stays first (`backlog full` unchanged), then 2 handshakes per
  listener (TCP_SYNR_LMAX), 2 in total across listeners and families (TCP_SYNR_MAX; 2,
  not TCP_N / 2 = 4, because each also holds one of SOCK_N = 8 Socks shared with AF_UNIX
  and UDP), and never the last free Tcb (unused or TIME_WAIT) or Sock, which stay for an
  outbound connect. Over a cap nothing is claimed and the SYN gets the same RST as a full
  backlog. The first 8 such refusals print `SYN refused (RST): 2 handshakes in progress on
  this listener` / `in total` / `last free connection kept for connect`; all are counted
  in a session-end `tcp: SYN-RCVD caps: ...` line. Boot self-test `kdbg_synr_caps`. Test:
  the lxtcp6in boot runs `run lxipc synfl &` (9 checks) and, in a second sandbox, `run
  lxipc syncon` (8 checks) against tcpin6peer step F: of SYNs never ACKed, 2 to 7005 are
  held, the 3rd and one to 7006 are refused, syncon's connect succeeds while one more SYN
  is still refused, nothing reaches an accept queue, and a SYN is taken again after the
  held handshakes time out. Additive marks, except the one6 session UDP summary, which
  now reads `1 datagrams sent, 4 received` (step F's `SYN GO` and `FLOOD done` are the 2
  more); the slirp boots must show no cap refusal;
  os/lxtcp is still one result (expected-results 72). Personality 64; no new `@unsafe`.

- `47e1e1f` ppoll reads TCP socket state under rq_lock (a peer RST race found by the
  official O0 run of the SYN-RCVD caps batch: `lxipc: FAIL tcp: second peer RST ->
  POLLERR|POLLHUP` on os/lxtcp virtio-net; pre-existing). `sock_revents` ran from
  `lx_ppoll` without the lock, reading `soerr` before `n0`, while `tcp_drop_l` on the
  tcp_worker CPU stored ECONNRESET and then lowered `n0`, so a scan could report POLLIN (1)
  instead of POLLERR|POLLHUP (24). It now takes rq_lock around the pure `sock_revents_l`,
  as read and send do. A RST after the peer's FIN still reads 24 on the next poll (soerr is
  checked before the FIN's POLLIN); such RSTs are counted and `tcp_reap` prints `tcp: N
  peer RST after the peer's FIN ...` when any came. Boot self-test `kdbg_sock_poll`, an
  additive mark on the slirp lxtcp boots. Tests unchanged otherwise; os/lxtcp is still one
  result (expected-results 72). Personality 64; no new `@unsafe`.

- `18c36c3` No ICMP errors to bad sources (Strategist item 2 of the Dec 6 review, for
  0.24.0; hardening). `udp_unreach_out` (`8d5e8b6`) answered every unicast UDP datagram to
  a closed port, so a spoofed datagram from 127.0.0.1, a multicast address or a broadcast
  made us send ICMP errors to addresses the sender does not own, each taking a
  per-destination and a host-wide rate-limit credit. Linux never replies to such a source
  (RFC 1122 3.2.2, RFC 1812 4.3.2.7, RFC 4443 2.4(e)). New pure `ur_badsrc` is true for a
  source MAC with the multicast bit set (multicast and broadcast), an IPv4 source in
  0.0.0.0/8, 127.0.0.0/8, 224.0.0.0/4 or 240.0.0.0/4 (255.255.255.255 included) or the
  directed broadcast 10.0.2.255, and an IPv6 source `::`, `::1` or `ff00::/8`. New
  `ur_verdict` asks it before `ur_allow`, so a bad source takes nothing from the
  per-destination table or the host-wide bucket; it is counted (`udp_ur_bad`), nothing is
  sent, the datagram still counts as for no socket and a bound socket still receives it.
  The session line `udp: N port unreachable sent, M rate-limited` is unchanged when none
  were suppressed, else it ends `, K bad source`. Boot self-test `kdbg_icmp_badsrc` (range
  edges, MAC bit, and the order: 40 bad datagrams leave the table and bucket untouched).
  Test: `unreachpeer` step S sends 11 datagrams to the closed ports from bad sources (IPv4
  0.0.0.0, 127.0.0.1, 224.0.0.1, 240.0.0.1, 255.255.255.255, 10.0.2.255, IPv6 `::`, `::1`,
  `ff02::1`, and a broadcast or multicast source MAC) and fails on any ICMP error of any kind
  from the guest, then checks a normal source still gets its reply; the `oneu` marks now read
  33 for no socket and `18 port unreachable sent, 4 rate-limited, 11 bad source`, plus the
  self-test line. os/lxtcp is still one result (expected-results 72, with os/ps2-stall and
  os/ps2-stall-drain from the PS/2 AP watchdog drain). Personality 64; no
  new `@unsafe`. Not compiled or booted when written; the peer was run against a Python
  fake guest.


- `34783bf` IPv4 ICMP errors quote IHL x 4 + 8 bytes, IP options included (0.24.1 follow-up,
  first of three). RFC 792 puts "Internet Header + 64 bits of Original Data Datagram" into an
  ICMP destination unreachable, options included; `udp_unreach_out` (`8d5e8b6`) always quoted a
  fixed 28 bytes (20 + 8), so a datagram with IPv4 options was quoted with the options and only
  part of (or none of) its UDP header. New pure `ur_qlen(v)` is IHL x 4 + 8 (28..68) for the
  first header byte v; new `ur_quote4(c, a)` writes the ICMP message and returns its length; the
  IPv4 branch of `udp_unreach_out` uses both for the quote, the IP total length and the frame
  length. The ICMPv6 error is unchanged (fixed 40-byte IPv6 header + 8). Boot self-test: four
  `ur_qlen` checks (IHL 5, 6, 15, under 5) in `kdbg_icmp_badsrc`, new line `udp: ICMP error quote
  self-test OK: ...`. Test: `unreachpeer` step O (between S and B) sends two datagrams from
  10.0.2.98 to the closed port 7071 with IPv4 options, IHL 6 (Router Alert) and IHL 15 (Router
  Alert + 36 NOPs), and requires each port unreachable to quote exactly 32 and 68 bytes, byte
  for byte; every IPv4 ICMP error in any step must quote its quoted header's IHL x 4 + 8. The
  `oneu` marks now read 35 for no socket and `20 port unreachable sent, 4 rate-limited, 11 bad
  source`, plus the new self-test line. os/lxtcp is still one result (expected-results 72).
  Personality 64; no new `@unsafe`.

- `08be2d4` ppoll honours a finite timeout (0.24.1 follow-up, second of three). ppoll (271) took a
  timeout pointer that was never passed on, so a finite timeout never ended a wait. NULL still waits
  without a limit, `{0, 0}` polls (never waits), a finite timeout ends the wait with 0 when it passes
  with nothing ready (10 ms scheduler ticks, rounded up, as nanosleep); a bad timespec is EINVAL, a bad
  pointer EFAULT. Socket revents are still read under rq_lock (the `47e1e1f` race fix). A timed waiter
  on `sock_poll_wq` is recorded in a side table (`poll_tmo_id` / `poll_tmo_dl`) that the CPU 0 timer
  checks (`poll_tmo_tick_l`), which wakes the ppoll waiters when a deadline passed. No new Thread field,
  no new `@unsafe`. Test: `run lxfs` gets 11 checks (zero timeout polls; 200 ms on an unready socketpair
  end and nfds 0 / 50 ms expire with 0; a child's write wakes a 10 s wait; EINVAL / EFAULT), new line
  `lxfs: ppoll timeout: ...`, `lxfs: PASS (49 checks)` (was 38). No new OS result (expected-results 72).
  Fix in the next commit (1e4cfb6): the test declared the socketpair's two ints as `u64[2]` (the pair's first
  element held both descriptors), so three of the new checks failed in a boot; they now use `u32[2]`.

- `ee1b45a` Per-source cap on UDP fragment-reassembly slots (0.24.1 follow-up, third of three). `udp_frag` kept
  4 slots, and a first fragment that found all 4 busy was dropped as table full, so one sender that opened
  4 datagrams and never finished them (held 30 s IPv4 / 60 s IPv6) starved every other source. A first
  fragment of a new datagram now counts the busy slots of its source (family and address): at `UDP_FRSRC`
  (2) it is dropped and counted in `udp_fr_src` (before the table-full test); continuing fragments, other
  sources and slots freed by completion, drop or expiry are unaffected. The session line ends `, N source
  limit` when nonzero. Test: `tests/os/fragpeer.cud` step L (a second slot for .98, both fragments of a
  further datagram dropped, .98's second datagram delivered, a 2-fragment datagram from .97 delivered);
  `lxipc udpfr` checks both datagrams and their source. Marks `udp: 4 datagrams sent, 14 received` (was 10)
  and `udp: fragments: 48 received, 12 datagrams reassembled, 2 too big, 2 overlapping, 0 table full, 2
  incomplete, 4 source limit`. No new OS result (expected-results 72); no new `@unsafe`; personality 64.
  The limit is per (family, source address): a sender that spoofs many addresses is not covered.

- `4ebbcf6` lxipc synflood waits 20 s for the peer's "FLOOD done"; duplicate docs lines removed (fix after the
  ppoll-timeout change, 0.24.1). The official gate on d403071 failed os/lxtcp on both inbound-IPv6 boots: `udp_from`
  waits with a 5 s ppoll timeout, honoured since `08be2d4`, but tcpin6peer sends "FLOOD done" only after its 9 s wait
  for the held handshakes to time out. New `udp_from_secs`; `synfl_mode` uses 20 s. A lost datagram still fails the
  check; no expected mark changed. The other finite ppoll waits in lxipc and lxfs were audited and none expires before
  its peer. Also removes the duplicate README index line and BUILD_PLAN ppoll bullet left by the rewrite of `1e4cfb6`.

- `3300788` RFC 5961 sequence check on RST segments in SYN-RCVD (0.24.1). A RST for a passive open in progress
  dropped the handshake whatever its sequence number (blind reset). Now only a RST whose sequence is exactly
  RCV.NXT drops it; one inside the receive window draws a challenge ACK and the handshake stays; one outside the
  window is ignored (`tcp_synr_rst`). Boot self-test `tcp: SYN-RCVD RST self-test OK`. Test: tcpin6peer step G on the
  inbound-IPv6 boots. The one6 cap summary becomes `2 SYNs refused on a listener ...` (was 1) and the refusal line
  count 4 (was 3); two `tcpin6peer: G ...` lines are required. No new OS result (expected-results 72).

- `535e894` RFC 5961 sequence check on RST segments in ESTABLISHED and the closing states (0.24.1). A RST reset an
  established connection whenever its sequence was within 64 KiB of RCV.NXT. Now `tcp_rst_check` (was
  `tcp_synr_rst`) applies there too against the window we last advertised: exactly RCV.NXT resets, in the window
  draws a challenge ACK, outside is ignored; TIME_WAIT still ignores RSTs (RFC 1337). Session-end line
  `tcp: RFC 5961 RST check: ...`. Boot self-test `tcp: ESTABLISHED RST self-test OK`. Test: tcpin6peer step E on
  the idle connection D. New one6 marks: the self-test line, `... 2 challenge ACKs ..., 2 RSTs ... ignored`, the
  peer's E line. No new OS result (expected-results 72).
- `b1ad055` RFC 5961 section 4: a SYN in a synchronized state draws a challenge ACK, never a reset (0.24.1).
  `tcp_sync_act` decides for TS_EST (RST first); TIME_WAIT now answers a SYN with the same ACK (it ignored it).
  Session-end line `tcp: RFC 5961 SYN check: ...`. Boot self-test `tcp: ESTABLISHED SYN self-test OK`. Test:
  tcpin6peer step E sends D a SYN in and one before the window. New one6 marks: the self-test line, the summary
  line (at least 2), the peer's E SYN line. No new OS result (expected-results 72).
- `0270184` Keyed ISN, RFC 6528 (0.24.1). ISN = 4 us clock + the first 32 bits of SHA-256 over a 32-byte key and
  the 4-tuple, both families, active and passive opens; the key is set once per boot after `cpu_features_init`
  from TSC jitter and RDSEED / RDRAND words (nondeterminism hook sites 7, 8, 9) and never printed. Before, the ISN
  was an unkeyed hash of the TSC and the ports. Boot self-test `tcp: keyed ISN self-test OK` (SHA-256 known
  answers). Test: tcpin6peer step H, two handshakes for one 4-tuple get ISNs the clock moved on. New one6 marks:
  the two self-test lines and the peer's H line. No new OS result (expected-results 72). SYN cookies are
  deferred: they replace the cap refusal that steps F and G assert, so they need their own test redesign.
- Screendump completeness wait in the OS boot harness (0.24.1, tests/os/boot.cud only). The monitor `screendump`
  returns before QEMU has finished writing the PPM; gate-0242b O2 `os/lxtcpic-virtio-net` read 1433600 of 2359312
  bytes after a host pause and FAILed with `truncated screendump`. `grab_rows` now waits until the dump is complete
  and its size is stable on two polls (up to 10 s of running time) and requests it again if it is still short (3
  requests in all) before the same error and FAIL. Retry rule, text checks, timeouts and marks are unchanged; a
  missing file still FAILs. New harness self-test `screendump-complete`. No kernel change, no new OS result.
- forgefs per-boot logs kept on FAIL or HANG (0.24.1, tests/os/forgefs.sh only). gate-0242c O0 lost the forgefs boot 2
  serial log of `PANIC: scheduler test failed` because the script removes its temp dir at the end. When any of its
  results is FAIL or HANG, the script now copies the per-boot logs (b*.log, s.log, a results.txt of its output, small
  extracted files; not the 128 MiB disk images) to `build/os/forgefs-fail-<timestamp>-<pid>/` and prints one line
  naming it. No pass criterion, threshold or result changed.
- OS boot harness evidence changes after gate-0242d (0.24.1, tests/os/boot.cud only). gate-0242d's `os/lxtcpic-e1000`
  HANG left no usable dump: QEMU's readline monitor held a stale edit buffer (nine `s`), so every dump command was a
  different, invalid command and every probe read `?`, and the redraw echo (`iininfinfo...`) was never collapsed. (a) The
  harness logs one line per typed script line (how, text, prompt count, send result, time) to `LOG.typed` and into the
  hang dump, with the next untyped line at a hang; never into the serial log. (b) `strip_esc` plays the monitor output
  through a one-line terminal model, so a reply shows the final command and its output. (c) Each hang-dump monitor
  command (`dmon`) first sends Ctrl-E Ctrl-U to empty the edit buffer. (d) A reply or probe with no result line carries an
  explicit `[note: ...]` instead of an empty section. New harness self-tests `monitor-redraw`, `monitor-no-result` and
  `monitor-clear`. No pass criterion, timeout, retry, test selection or kernel change.
- Close during EINPROGRESS: the abandon RST seen on the wire (0.24.1 item 9 leftover, test only). Forge Strategist
  item 6 asked that `tcp_abandon_l` send the RST before it frees the Tcb. Reading the code: `sock_end_close` calls
  `tcp_abandon_l` with rq_lock held and interrupts off; it marks the Tcb free (`t.used = 0`) and only then builds
  and sends the RST|ACK from it. Nothing clears the Tcb's fields, and every path that claims a Tcb (`tcp_slot_l`)
  takes rq_lock, so the RST is built from the same fields it would use before the free. The order is a latent
  cleanliness issue, not a bug, so the kernel is unchanged. New wire evidence in `os/lxtcp` (still one result): for
  each NIC a boot on a QEMU stream netdev to the new host peer `tests/os/abandonpeer.cud`, which never answers a
  SYN; `run lxipc tcpab` (`FORGE_BOOT_LXAB`) starts a non-blocking connect, waits for the peer's "SYN seen", closes
  the socket during EINPROGRESS and sends "closed". The peer requires the SYN, then the abandon RST|ACK for the same
  4-tuple with seq = ISN + 1 and ack = 0, then "closed", IPv4 and IPv6.
- Abandon RST: queued for the TCP worker (0.24.1 item 9 leftover, kernel). The close during EINPROGRESS sent its
  RST|ACK itself, from the syscall side under rq_lock, while the TCP worker builds and sends frames without rq_lock in
  the same `net_frame` DMA page (another CPU with `-smp 4`): two frames could be built over each other. Now
  `tcp_abandon_l` only records the family, MAC, 4-tuple, seq (SND.NXT), ack (RCV.NXT, 0) and window in a FIFO
  pending-abandon-RST queue (`tcp_abq`, `TCP_ABQ = 16` = 2 x `TCP_N`) in the same rq_lock hold, then frees the Tcb.
  The worker, the NIC's only user, drains it (`tcp_ab_drain`, each RST built from a copy taken under rq_lock) at
  the top of each pass, before each Tcb's `tcp_out` and before each queued UDP datagram (`udp_out`), so a RST goes
  out before any frame the closing process queued after it; `tcp_any_l` counts the queue, so the worker cannot exit
  with one pending, and a worker stopped by `tcp_quiesce` drains once more. Size: only the worker marks a SYN sent,
  so between two loop-top drains a Tcb slot can yield at most two abandon RSTs (the connection alive at the first
  drain, and one claimed after it whose SYN went out in the same pass); the queue cannot fill. Overflow is still
  defined: the close cannot wait (rq_lock, interrupts off), so it counts the RST as dropped and frees the Tcb, as if
  the RST were lost on the wire. `tcp_reap` prints "tcp: close during a connect: Q abandon RSTs queued, S sent by
  the worker, D dropped (queue full)" when nonzero. New boot self-test `kdbg_tcp_abandon` (release stub): no RST
  before the SYN (TS_ARP, or TS_SYN with nxt = iss), one after it with seq ISN + 1 (wrapping) and ack 0, IPv4 and
  IPv6, FIFO, the Tcb freed at once, a full queue drops and counts. The `os/lxtcp` abandon boots also require the
  self-test line and "tcp: close during a connect: 2 abandon RSTs queued, 2 sent by the worker, 0 dropped (queue
  full)"; the wire checks are unchanged.
- SYN sent recorded under rq_lock before the SYN is built (0.24.1 item 9 leftover, kernel). The worker set
  `t.nxt = ISN + 1` after `tcp_ctl` had sent the SYN and without rq_lock, so a close in between saw nxt = iss, freed
  the Tcb and queued no RST although the SYN was on the wire (the peer's SYN-ACK then met no Tcb). Now
  `tcp_syn_take_l` (rq_lock) re-checks that the Tcb is still used and in TS_SYN, fails it on the last try
  (ETIMEDOUT) or records the SYN as sent (nxt, retransmit timer, try count) and copies the fields the SYN needs;
  `tcp_out` sends the SYN from that copy after the unlock. A close after the take always queues the RST (the
  worker sends it after the SYN), a close before it frees the Tcb and no SYN is sent, and a freed or reclaimed Tcb
  never gets a SYN or a stale nxt. The TS_ARP step likewise moves to TS_SYN and fails with EHOSTUNREACH only under
  rq_lock with the same re-check. Not timing-reproducible on the wire (the window is a few instructions in the
  worker and the close comes from another CPU); `kdbg_tcp_abandon` drives it deterministically instead: take the
  SYN, close (RST queued with seq ISN + 1, ack 0), take again on the freed Tcb (no SYN); close before the take (no
  RST, no SYN); TS_ARP takes nothing; a retransmit keeps nxt = ISN + 1. The `os/lxtcp` abandon boots still check the
  wire order SYN, RST, "closed".
- Tick-vs-TSC diagnostics for TIME_WAIT and the interrupts-off watch (0.24.1, test/debug kernel only, evidence only).
  Gate-0243 (8d49a17) failed one check: O0 `os/lxtcp-e1000` tcp6 `TIME_WAIT: LP still held 1.5 s after close`, the port
  free again after 1400 ms although the kernel kept every TIME_WAIT Tcb for 3000 ms of TSC (10 entered, 10 expired).
  `lxipc tw_check` polls with `nanosleep`, i.e. 100 Hz `lapic_ticks`, while `tcp_tw_out` expires on `rdtsc()`; a host
  stall drops periodic LAPIC ticks but not TSC time (that boot: gaps over 250 ms 5, longest 1045 ms). The batch did not
  touch either clock. Nothing is changed in any check, wait or pass criterion. `kdebug.cudi`: `i0_gap_tick` /
  `i0_gap_tsc`, a ring of the last 16 CPU 0 timer gaps over 250 ms (5 s "guest not running" ones too, marked `*`),
  printed at the end of the session as `irq-off gaps: N over 250 ms, last K as tick:ms (...): T:ms ...` (or `none over
  250 ms`) after the `irq-off watch:` line. `kdbg_tw_enter`, `kdbg_tw_restart` and `kdbg_tw_expire` (called from
  `tcp_tw_enter`, the peer-FIN restart in `tcp_proc` and `tcp_tw_out`, under rq_lock) stamp each TIME_WAIT Tcb slot with
  `lapic_ticks` and `rdtsc` and record how long it lasted by each clock; `tcp_reap` calls `kdbg_tw_report`, which prints
  `tcp: TIME_WAIT clocks: N expiries timed (R from a peer-FIN restart), ticks ms minus TSC ms: min -A, max +B` and one
  `tcp: TIME_WAIT clocks: IPv4|IPv6 port P entered at tick E, X ms by ticks, Y ms by TSC (+-D)` line for each of the
  first 16 entries, so a gap can be placed against a TIME_WAIT window. A negative difference is the failure mode (ticks
  lagged the TSC). `krelease.cudi` has empty stubs, so a release kernel has no stamps and no lines; the existing
  `os/lxtcp` TIME_WAIT summary regex and `os/irq-off-watch` are unchanged.
- Segments for a Tcb a close freed are dropped (0.24.1 item 9 leftover, kernel). `tcp_in` finds the Tcb with no lock
  (`tcp_find`, `tcp6_find`), and `tcp_proc` took rq_lock without checking that it was still live. A close during
  EINPROGRESS (`tcp_abandon_l`, any CPU) sets `used = 0` and leaves `st = TS_SYN`, so a SYN-ACK or RST that crossed it
  ran `tcp_finish_ok_l` or `tcp_fail_l` on the Sock the Tcb once held, which another process may already own (soerr,
  unbind, `tcp_move_user_l` on that Sock index's Files); a peer FIN could also restart `tw_end` of a TIME_WAIT slot the
  worker had just freed. `tcp_proc` now drops the segment when `t.used == 0` under rq_lock; a slot a new connect took
  meanwhile is TS_ARP (only the worker leaves TS_ARP) and is ignored by the later checks. Review result for the rest:
  the TS_SYNR and TS_EST reads outside rq_lock (`tcp_syn_open`, `tcp_proc`, `tcp_out`, `tcp_synr_drop`, `tcp_drop`) are
  the worker's own state, which only the worker creates, advances and frees; no other race found there. Boot self-test
  `kdbg_tcp_stale` (`tcp: stale-segment self-test OK`) runs the real `tcp_proc`; `os/lxtcp` abandon boots require the
  line; `krelease.cudi` has a stub.
- SO_REUSEADDR across sandboxes, test only (0.24.1 item 9 leftover). A second sandbox that binds the same 10.0.2.15 or
  fec0::15 stream port with SO_REUSEADDR still gets EADDRINUSE while the first sandbox holds it (the NIC port space is
  global across sandboxes and one for both families; SO_REUSEADDR only skips a TIME_WAIT Tcb), and the bind succeeds once the
  first has closed. `lxipc reuse a` / `reuse b` (`examples/user/lxipc.cud`) run in the `os/lxtcp` abandon boots via
  `tests/os/boot.cud` (a holds 7301 and 7302, b checks with and without SO_REUSEADDR, from the other family, free ports
  7303 and 7304 as the control, then a flag port 7309 tells a to close and b waits for its own bind to succeed); the
  boot marks require both PASS lines. No kernel change: the test passes on the existing bind code.
- ARP-to-SYN move under rq_lock, per next hop (0.24.1 item 9 leftover, kernel). `tcp_arp_in` and `tcp6_icmp` moved Tcbs
  from TS_ARP to TS_SYN (with the MAC) in a loop with no lock, and `tcp_out` decided on the MAC before it took the lock
  and re-checked only `used` and `st`; a close and a new connect for another hop on another CPU in between gave the new
  connection the old one's MAC for its SYN. New `tcp_arp_move_l` (rq_lock held) moves a Tcb only if it is live, TS_ARP,
  of that family and waiting for that hop, and is used by all three; the two ARP / NA handlers hold rq_lock for their
  walk. The ARP / NS retry is `tcp_arp_take_l` (try counted and timer set under the lock before the request is sent,
  `EHOSTUNREACH` after 3 tries as before), not `arp_tries` / `arp_at` written unlocked after the send. Boot self-test
  `kdbg_tcp_arp` (`tcp: ARP-to-SYN self-test OK`); `os/lxtcp` abandon boots require the line; `krelease.cudi` stub.
- TIME_WAIT clocks time every expiry (0.24.1 item 9 leftover, test/debug kernel only, evidence). `tw_ix` in `kdebug.cudi` (the
  Tcb slot of a pointer, for the tick-vs-TSC stamps added in 0c0afee) divided the byte offset by `addr(tcbs[1]) - addr(tcbs[0])`;
  pointer minus pointer is already a count of elements (1), so it divided by 1 and every slot but 0 gave TCP_N and was not timed:
  "tcp: TIME_WAIT clocks: 5 expiries timed" for "10 entered, 10 expired". Both addresses are now cast to u64 before the
  subtraction. Boot self-test `kdbg_tw_ix_test` (`tcp: TIME_WAIT slot index self-test OK`) checks every slot maps to its own index;
  `os/lxtcp` abandon boots require the line; `krelease.cudi` stub. No pass criterion, test timing or lxipc check changed.
- `lxipc reuse b` summary is two whole lines (0.24.1 item 9 leftover, test output only). The one `put()` of its 240-character
  summary stopped at lxipc's 200-character limit per string, so the serial log lost its tail and newline (the PASS marks were
  intact). It is now two lines, each under 200 characters and flushed on its own; every check and the `lxipc: reuse b PASS (`
  mark are unchanged.
- Fragment reassembly: a full table reclaims its oldest slot (0.24.1 item 9 leftover, kernel). The per-source cap (2 slots per
  family and source address) is keyed by an address the sender chooses, so a sender spoofing two addresses still held all 4
  slots for 30 s (IPv4) or 60 s (IPv6) and every other first fragment was dropped as table full. The slot choice is now
  `udp_frag_slot(...)`: the per-source cap first (unchanged), then a free slot, then, with every slot busy, the slot with the
  oldest first fragment is taken over if it is at least `UDP_FRAGE` (1000 ms) old (counted in `udp_fr_ev`, printed as `, N
  evicted` on the `udp: fragments:` line only when nonzero, so the expected line of `os/lxtcp` is unchanged); if every slot is
  younger the new fragment is dropped as table full as before. Reassembly on a LAN takes milliseconds, so a slot 1 s old is
  almost always dead; to keep the table closed a spoofer now has to start 4 datagrams per second from fresh addresses (before: 4
  per 30 s). Boot self-test `kdbg_udp_frag_table` (`udp: fragment table self-test OK`, spoofed IPv4 and IPv6 sources, an
  explicit clock, no NIC; it fails with eviction off or with the age ignored); `os/lxtcp` abandon boots require the line and the
  fragment boots (`lxtcpfr`) are unchanged; `krelease.cudi` stub. Done afterwards (next entry): the reserve for
  proven sources and the wire steps.
- SYN-RCVD cap reaps expired handshakes first (0.24.1 item 9 leftover, kernel; gate-0244 `os/lxtcp6in-e1000` F6). A SYN that reached a listener at its SYN-RCVD cap (2 handshakes per listener, 2 in total) was refused with a RST even when those handshakes were past their 7.5 s (`TCP_SYN_TRIES` SYN-ACKs, waits of 500, 1000, 2000 and 4000 ms) and only the timer pass had not yet dropped them; the count was taken before the expiry was applied. In gate-0244 a 279 s host suspension and a 3.5 s interrupt-off gap in the O0 boot let the peer's 9 s wait end before the guest's `rdtsc` clock or its worker had dropped the two held handshakes, so the fresh SYN of step F6 was refused. The decision is now `tcp_synr_admit_l(li, now)`, run by `tcp_syn_open` under `rq_lock`: when `tcp_synr_why` answers a cap (4 or 5) or backlog full (2), the expired handshakes are dropped first (`tcp_synr_reap_l`: this listener's; every listener's for the total cap, whose count they are part of) by the timer pass's own rule (`tcp_synr_expired`: `tries >= TCP_SYN_TRIES` and `now >= rto_at` on `rdtsc`), then the decision is made again; a handshake still retransmitting or not yet expired is kept, and the cap values (2 and 2) and the timer pass are unchanged. `tcp_synr_drop` shares `tcp_synr_free_l`. A session-end line `tcp: SYN-RCVD cap: N expired handshakes dropped when a SYN arrived at a cap, before it was applied` is printed only when N is nonzero. Boot self-test `kdbg_tcp_synrcvd_reap` (`tcp: SYN-RCVD reap self-test OK`, explicit clock, no NIC: expired handshakes at the cap, 1 tick short, still retransmitting, one live one kept, the total cap, backlog full; it panics with the reap off); `os/lxtcp` abandon boots require the line; `krelease.cudi` stub. `tw_check`, `inv.sh` and the timer pass are untouched.
- Fragment reserve for proven sources and two more `fragpeer` steps (0.24.1 item 9 leftovers, kernel and test). The oldest-slot reclaim takes only a slot at least `UDP_FRAGE` (1 s) old, so a spoofer starting 4 datagrams a second kept every slot younger than that and a real sender's first fragment was still dropped as table full. A source that has completed a reassembly is now *proven* (`udp_frag_prove`, called by `udp_frag_done`; a cache of `UDP_FRPN` = 4 sources, an entry refreshed on each completion and the least recently completed one replaced first; proven for `UDP_FRPAGE` = 10 min). `udp_frag_slot(..., now, age, page)`: with every slot busy a proven source's new datagram takes the oldest slot held by an unproven source at once, whatever its age (`udp_fr_pre`, `, N reserve` on the `udp: fragments:` line only when nonzero); an unproven source reclaims only a slot held by an unproven source, and only past `age` (`udp_fr_ev`, as before), so a proven source's datagram in progress is not evicted either; when every slot is held by proven sources the age rule applies to a proven newcomer too. The per-source cap (2) still comes first for everyone. It is a priority class, not a guarantee: a spoofer that completes a tiny datagram from addresses it controls becomes proven as well, bounded by the 4-source cache and 2 slots per source. Boot self-test `kdbg_udp_frag_reserve` (`udp: fragment reserve self-test OK`, explicit clock, no NIC; it panics with the reserve off, with proven slots unprotected and with nothing recorded as proven); `kdbg_udp_frag_table` runs unchanged except for the new `page` argument. Wire test: `os/lxtcp`'s fragment boots (virtio-net, e1000) already sent real overlapping, reversed, interleaved, too-big and missing-fragment datagrams (steps S and L), so `tests/os/fragpeer.cud` gets two IPv4 steps: M (against an empty table: `.97` completes a datagram and is proven, then leaves one in progress as the oldest slot; spoofed `.51`..`.53` fill the table; 5 s of counted time later `.55` completes by reclaiming `.51`'s slot, not `.97`'s; four fresh spoofed starts fill it again and `.97` takes one at once; nine datagrams delivered in order, nothing else; `lxipc udpfr` checks them and sends `FRAG mdone`) and T (a first fragment, 35 s of counted time, its second fragment twice: nothing is delivered because the 30 s expiry dropped the slot, the repeat is an overlap, then a plain `FRAG synct`). Expected lines: `udp: 6 datagrams sent, 24 received, ...` and `udp: fragments: 71 received, 21 datagrams reassembled, 2 too big, 3 overlapping, 0 table full, 3 incomplete, 4 source limit, 1 evicted, 1 reserve`. `os/lxtcp` abandon boots require the self-test line and the fragment boots the new `lxipc` lines; `krelease.cudi` stub.

- Broader dynamically linked Linux CLI apps, glibc 2.41 syscalls, and 4 KiB PIE ASLR (next-0251, shared libraries slice 5). Adds dynamically linked BusyBox 1.38.0 (`busybox-dyn`, built from the SHA-256-pinned source tarball against pinned glibc 2.41, sealed `--foreign`) and `lxdynapps` (`tools/glibc/lxdynapps.c`, `lxdynapps: PASS (12 checks)`), with SHA-256 pin invalidation for `tools/glibc/dyn.sh`'s cache. Fixes `clone` (56) for glibc 2.41's fork-style `CLONE_CHILD_SETTID | CLONE_CHILD_CLEARTID | CLONE_PARENT_SETTID` via `lx_fork_setup` / `lx_fork_child_setup` in `fork_child_entry`, adds 11 Linux syscalls (`pwrite64` 18, `readv` 19, `dup` 32, `umask` 95, `gettimeofday` 96, `getpgrp` 111, `getpgid` 121, `time` 201, `clock_gettime` 228, `clock_nanosleep` 230, `dup3` 292; 88 Linux syscalls total), raises Linux PIE ASLR from 2 MiB (18 bits) to 4 KiB (27 bits) in `[0x400000, 0x8000400000)`, and keeps strict W^X and kernel `@unsafe` unchanged (169 functions / 660 ops). `os/kernel-bios` checks `lxdynapps: PASS (12 checks)` plus live `busybox-dyn` commands (`echo`, `sleep 1`, `sh` pipeline `DYN-PIPE`, and unsandboxed/ungranted refusals).
- Docs directory listing includes busybox-dyn (next-0251, shared libraries slice 5, test fix). The docs directory holds six files, including the sealed `docs/busybox-dyn` copy used under the existing docs grant (`/efi/incudela/bin` stays denied). `lxfs` and `tests/os/run.sh` require exactly six aligned getdents64 records (208 bytes): `Long File Name Notes.txt`, `big.bin`, `hello.sh`, `pipeline.sh`, `busybox`, `busybox-dyn`; the BusyBox `ls /efi/incudela/docs` markers require the exact six-entry columns. This fixes the gate-0251 failures on 4e0973d, where the tests still expected the previous five-entry, 176-byte listing.
- DWARF line-table test follows thread_adopt (next-0251, shared libraries slice 5, test fix). Slice 5 added three fields to Thread in examples/kernel/sched.cudi, moving thread_adopt's t.rq_owned = 1 from line 157 to line 160. The DWARF table correctly maps the assignment to line 160, but dwarf/line-table still expected line 157, causing osalone on 2cd45f8 to fail in gate-0251. tests/dwarf/run.sh now finds that exact statement in thread_adopt, as dwarf/gdb-schedule already finds the first statement of schedule, and requires readelf to decode sched.cudi at that line. A missing or ambiguous source statement or a missing DWARF row fails the test.
- Linux PIE and PT_INTERP load-address randomization (ASLR) and multi-library dynamically linked glibc 2.41 application (shared libraries slice 4, kernel, tools and test). `lx_aslr_bias` (`examples/kernel/linux.cudi`, `nd_rand` sites 10 and 11) randomizes per-exec `ET_DYN` PIE load biases across `[0x400000, 0x8000400000)` (2 MiB aligned, 18 bits) and `PT_INTERP` interpreter biases across `[0x7f0000000000, 0x7f8000000000)` (2 MiB aligned, 18 bits), strictly disjoint from `brk`, `mmap`, and stack, with strict W^X and kernel `@unsafe` unchanged (169 functions / 660 ops). `lxinterp`, `lxdyntest`, and `lxglibc` validate the randomized ranges and `os/kaslr` checks non-constant PIE and `AT_BASE` biases across two `lxglibc` runs in the same boot. `tools/glibc/dyn.sh` builds `libfcodec.so` and `lxglibapp` (with `-Wl,--build-id=none` for reproducible ESP builds), linking both `libfcodec.so` and `libc.so.6` through `ld-linux-x86-64.so.2` to run `stdio` file I/O, a 98,304-byte LZSS + CRC-32 round-trip, and `malloc` + `qsort` (`lxglibapp: PASS (8 checks)`).
- Linux MAP_FIXED inside the mmap arena, file-backed PROT_EXEC under strict W^X, glibc 2.41 startup syscalls (77 Linux syscalls), ioctl TCGETS writes the 36-byte kernel termios, 32-bit AT_FDCWD accepted, and the first dynamically linked glibc 2.41 program (lxglibc) run in the compat sandbox (shared libraries slice 3, kernel, tools and test).
- Linux PT_INTERP interpreter loading, AT_BASE, strict W^X / PROT_EXEC + mprotect, and pinned glibc 2.41 source recipe (shared libraries slice 2, kernel, tools and test). `exec_image` loads a sealed Linux ET_DYN interpreter from a held read-only granted directory at `ELF_INTERP_BIAS` (`0x7f8000000000`), sets `AT_BASE` to it while keeping `AT_PHDR`/`AT_PHENT`/`AT_PHNUM`/`AT_ENTRY` on the main executable, and enters the interpreter. `lx_mmap` and new syscall 10 (`mprotect`, 65 Linux syscalls total) enforce strict W^X using software PTE bit `PTE_ROFILE = 0x200`: file-backed `PROT_EXEC` only from read-only granted files, no `W+X`, no anonymous `PROT_EXEC`, and no `mprotect` to `PROT_EXEC` on written anonymous pages or pages ever made writable (kernel unsafe report unchanged at 169 functions / 660 ops). New QEMU tests: `lxinterp` + `lxdyntest` (`PT_INTERP` handoff, 5+5 checks), `lxwx` (strict W^X and `mprotect`, 12 checks), and writable `/data` `PROT_EXEC` refusals in `lxwrite`; `lxdyn` (no lib grant) stays refused. Added `tools/glibc/build.sh` pinning `glibc-2.41.tar.xz` (`a5a26b22f545d6b7d7b3dd828e11e428f24f4fac43c934fb071b6a7d0828e901`). README, docs/BUILD_PLAN and docs/linux-compat.md updated.
- Static-PIE Linux programs and AT_PHDR / AT_PHENT / AT_PHNUM / AT_BASE in the Linux auxv (shared libraries slice 1, kernel and test). `elf_load` accepted only ET_EXEC, so position-independent Linux programs were refused. It now loads an ET_DYN Linux ABI image without a PT_INTERP at the fixed bias 0x400000 (segments and entry biased; W^X, bounds and size checks on the biased addresses). ET_DYN with a PT_INTERP stays refused until the interpreter is loaded; ET_DYN that is not Linux stays refused. The Linux start stack adds AT_PHDR, AT_PHENT, AT_PHNUM and AT_BASE 0 (13 auxv entries instead of 9). `tools/lxpie` (static-PIE musl from the pinned source, sealed --foreign) runs in the BIOS boot session as `run lxpie a b`: `lxpie: PASS (12 checks)`; plain `lxpie` is refused outside the sandbox; `run lxdyn` (dynamically linked musl PIE, PT_INTERP) is refused at exec. README, docs/BUILD_PLAN and docs/linux-compat.md updated. `tests/user-build/run.sh` now also removes the stale `lxpie.elf` and `lxdyn.elf` (built only when the BusyBox tarball is present) from `build/user` before the BB_SRC=/nonexist cases, as it already did for `busybox.elf`; without that a `build/user` left by a full build failed all four `user-build` cases at O2 (be6e9af). The test restores `build/user` afterwards.
- Fragment expiry before the worker receives (0.24.1 item 9 leftover, kernel). The next-0246 staged gate stopped at osalone on ddaa3cc: `os/lxtcp`'s virtio-net fragment boot failed step T, the second fragment sent 35 s of the peer's counted time after its first completed the datagram (counters `udp: fragments: 71 received, 22 datagrams reassembled, 2 too big, 2 overlapping, ..., 3 incomplete` and `udp: 6 datagrams sent, 25 received`; expected 21 reassembled, 3 overlapping, 24 received). The e1000 fragment boot of the same stage passed step T. The guest's irq-off watch showed one 107305 ms "guest not running" gap (TSC length; the harness noted "box frozen 107s"), and the peer logged its stall as "box frozen 80.3s" because it counts a poll as frozen only by how much later than the poll's own timeout it returned (the timeout part stays counted). `tcp_worker` (`tcp.cudi`) received its frames, which go through `udp_frag`, and called `udp_frag_expire` only at the end of the pass, so a second fragment that had waited in the NIC while the guest was not run was reassembled into a slot already past its 30 s. The worker now also calls `udp_frag_expire` at the start of each pass, before receiving. Limits (30 s IPv4, 60 s IPv6), the TSC expiry clock and all checks are unchanged; nothing skipped or loosened.
## 0.23.1 (open): KDF hardening, key-temporary wipes, and sysfuzz gated-list check (no git tag)

- `2146c37` `tests/sysfuzz-gates/run.sh` (wired as item 69, lane X) parses `sys_need` in
  `examples/kernel/seal.cudi` and the `gated` list in `examples/user/sysfuzz.cud` and requires
  they match for every capability the fuzzer does not declare (it holds `fs` and `ipc`; today
  that is 29 numbers). The lists already matched; no kernel change. The test does not start
  QEMU. Syscalls 408/409 stay `ktest_hooks` gated. The kernel unsafe cap stays 709.
- `5dbbda2` After unlock, `od_open` ends with `od_tmp_done`, which wipes passphrases, the KEK, `od_t`,
  the entropy pool, and the SHA-256 / HMAC / PBKDF2 working state, then counts any words still set;
  live store keys stay. `os/objstore-no-kdf-residue` requires the clean boot-log line on the create
  and reopen boots. `tests/os/expected-results.txt` grows from 67 to 68 entries. The kernel unsafe
  cap stays 709.
- `4bd6e3c` `od_kdf` now calls `sh_wipe` (new in `crypt.cudi`: zeroes `sh_h`, `sh_w`, `sh_buf`, `sh_n`
  and `sh_tot`) after copying the HMAC-SHA256 digest into `od_t`, and also clears `hm_k` and `hm_ih`.
- `9575ad6` New v2 key slots pick their PBKDF2 iteration count with `od_kdf_calibrate`: a 1000-iteration
  dummy PBKDF2 times the rate, and the count is scaled to about 500 ms, never below 20000, and at
  least 600000 when 600000 iterations are estimated to finish within 2 s (real hardware). QEMU TCG
  stays near 20000 and ~0.5 s. The chosen count is stored in the slot, so existing slots still unlock
  at their own count. `os/objstore-kdf-salted` and the upgrade/passphrase tests use the stored count
  rather than requiring exactly 20000. On-disk markers unchanged. The `9575ad6` commit subject called
  this a "600k floor", which overstated it: the floor for a new slot is 20000, calibrated to about
  500 ms, and 600000 is used only when that many iterations finish within 2 s. The pushed commit is
  left as it is.

## 0.23.0 (2026-11-25): test/debug and release kernels; parallel run_tests.sh; public CI; per-CPU run-queue locks; USB smoke image; language server; package manager; data-at-rest keys and soak/fault testing; All-Cuditor build and test drivers (no git tag)

- Known issue (0.23.0 public CI, Ubuntu 24.04 runner GNU `as` 2.42 vs box GNU `as` 2.44): four
  byte-for-byte `fas` checks fail in `run_tests.sh O2 (SKIP_OS)` by 8 bytes: `fas tests-corpus`,
  `fas self` (`fas_rc=0 gas_bytes=461624 fas_bytes=461616`), `fas build/os/boot.s` (`fas_rc=0
  gas_bytes=299440 fas_bytes=299432`), and `fas build/kernel-build.s` (`fas_rc=0
  gas_bytes=181928 fas_bytes=181920`). `docs/ci.md` carries the pinned Debian 13 container plan,
  waiting on the `workflow` token scope.
- `a450c9e` Reservation 6 closed: `build/forge-build` (`tools/build.cud`) and `build/forge-run-tests`
  (`tools/run_tests.cud`) are now the documented build and test entry points in `README.md`,
  `docs/BUILD_PLAN.md`, `docs/bootstrap.md`, `docs/ci.md`, `docs/SYSTEMS.md` and `docs/kernel-core.md`,
  with `build.sh`, `run_tests.sh` and the other ported `.sh`/`.py` originals kept as references;
  all six v1 reservations have landed work and the frontier slot stays empty (no tag).
- `3f6ad9f` Item-9 remainder: `tools/repro-mformat.cud` (built to `build/repro-mformat`) is a
  Cuditor port of `tools/repro-mformat`, which stays as the reference and is still
  what `examples/efi/build.sh`, `examples/efi/build.cud` and `tools/repro-mkrescue`
  call. When `SOURCE_DATE_EPOCH` is set and `-N` was not already passed, it adds
  `-N` with the low 32 bits of the epoch as 8 hex digits; with `-C` and `-i FILE`
  it zeroes the new image's last 512-byte sector. `tests/repro-mformat/run.sh`
  requires identical images, stdout, stderr and exit code, plus argv, last-sector
  and missing-mformat checks. Wired as item 68 (lane X). The test does not start
  QEMU. The kernel unsafe cap stays 709.
- `e29018f` Item-9 remainder: `tools/usb-image.cud` (built to `build/usb-image`) is a
  Cuditor port of `tools/usb-image.sh`, which stays as the reference. It writes
  the same USB smoke image (kernel ISO plus `incudela.smoke`, packed by
  `tools/repro-mkrescue` with `SOURCE_DATE_EPOCH` pinned) and refuses any
  `/dev` path or non-regular file. `tests/usb-image/run.sh` requires identical
  stdout, stderr, exit code and image bytes, plus the refusals. Wired as item
  67 (alone lane). The test does not start QEMU. `tests/os/usb.sh` now uses
  `build/usb-image`. The kernel unsafe cap stays 709.
- `cc2a775` Item-9 remainder: `tests/count-store-reload/count_store_reload.cud` (built
  to `build/count_store_reload`) is a Cuditor port of `tests/fs/count_store_reload.py`,
  which stays as the reference. It prints the same count of consecutive
  `mov %rN,D(%rbp)` / `mov D(%rbp),%rN` store-then-reload pairs.
  `run_tests.sh` `fs-ssa-reload-shape` now uses the Cuditor tool.
  `tests/count-store-reload/run.sh` requires identical stdout and exit code
  on synthetic assembly and on `tests/fs/ssa.cud` compiled with `--fs-temps`
  and `--fs-ssa`, plus a missing-input check. Wired as item 66 (lane S).
  The test does not start QEMU. The kernel unsafe cap stays 709.
- `1818c58` Reservation 6 batch 2: `tools/run_tests.cud` (built to `build/forge-run-tests`) is a
  Cuditor port of the repo-root `run_tests.sh`, which stays as the reference. It honours
  `SKIP_OS`, `RUN_TESTS_SERIAL`, `CUDC_FLAGS`, optional `RUN_TESTS_ONLY`, and
  `FORGE_RUN_TESTS_INNER`. `tests/forge-run-tests/run.sh` requires identical stdout, stderr
  and exit code on a short serial `SKIP_OS` subset, and the same failure when
  `tests/ci/run.sh` is replaced by a script that exits 1. Wired as item 65 (alone lane).
  `RUN_TESTS_PAR` gives a nested comparison its own per-item log dir so it cannot
  wipe the outer `build/par` (inv242: 64 false `no exit status` FAILs). The test
  also checks `run-tests/par-isolated`. The test does not start QEMU. The kernel
  unsafe cap stays 709.
- `f73b94e` Reservation 6 batch 1: `tools/build.cud` (built to `build/forge-build`) is a Cuditor port
  of the repo-root `build.sh`, which stays as the reference. `tests/forge-build/run.sh` requires
  identical stdout, stderr, exit code and bootstrap artifacts on a default run, and the same
  failure when `selfhost/runtime.cud` is hidden.
- `af6e510` Item 7 batch 4: multi-hour soak support. `syssoak` takes an optional fourth argument, a
  wall-clock budget in `sys_ticks()` units (the 100 Hz LAPIC tick, 10 ms; 0 means run every
  requested seed; 360000 ticks is one hour). When the budget expires after a completed seed, it
  prints a checkpoint and exits 0 if no seed failed so a later session can resume. `os/syssoak-long`
  boots once with `incudela.syssoaklong` (`syssoak 1 16 100 1`), requires a clean checkpoint after
  the first seed, and fails on the tree before the harness. The existing `os/syssoak` path is
  unchanged. A live multi-hour run is started from the shell and is not part of the gate.
- `f334a8c` Item 7 batch 3: ktest-gated `kmalloc` fault injection in front of sysfuzz. Syscall 408
  (still capability `ktest` and `ktest_hooks` gated; 409 unchanged) grows `b=2/3/4` to arm, query
  and probe forced allocation failures. The fail counter is in the safe `kmalloc` wrapper, so the
  kernel unsafe cap stays 709. New `examples/user/sysfault.cud` probes 1+3 failed allocations then
  a live one, records EMFILE and a denied huge mmap, and runs `sysfuzz 1 50`. `os/sysfault` boots
  once with `incudela.sysfault` and fails on the tree before the harness. The hook is not armed on
  the default boot.
- `81c56d0` Item 7 batch 2: a soak harness that runs `sysfuzz` across many seeds and records the

  results. `examples/user/syssoak.cud` (`syssoak [START [NSEEDS [N]]]`, defaults 1, 16, 100)
  fork+execs the fuzzer per seed and exits 0 only when every seed PASSes. `tools/syssoak.cud`
  writes a `syssoak-results v1` file from a serial log (`--record`, `--check`, `--self-test`).
  New `os/syssoak` boots once with `incudela.syssoak` (16 seeds x 100 calls, results in
  `build/os/syssoak-results.txt`) and fails on the tree before the harness; it skips the long
  shell and kexec sessions. Not a multi-hour soak, and no fault injection (later batches). The
  kernel unsafe cap is unchanged (709).
- `82a6560` Fix: the boot harness lost the framebuffer screendump when the kernel's 5 s wait for `q`

  expired mid-dump (inv236 `os/bootpol-config-strict`: 38 s box suspend, debug-exit 5846 ms, no ppm).
  That wait is `rdtsc` vs `tsc_per_ms * 5000`, so a host suspend can jump guest TSC. After KERNEL OK
  the harness now issues QEMU monitor `stop`, dumps, queues `q`, then `cont`. A failed screendump
  still FAILs. New `os/boot-harness-delay-after-ok` (6 s delay; FAILs on the pre-stop harness).
- `751c90b` cudc: more bounds checks elided by default (bounds-bench-overhead on slow CI runners). A local written
  once as `n = len(x)` at the top of a function, x a slice parameter it never writes, now counts as `len(x)`;
  `while v < n:` / `while v < len(x):` (v unsigned, its `addr()` never taken) drops the check on `x[v]` in that
  loop's own body until v is written; and `x[v - K]` inside `range(C, ...)` is elided for a literal K <= C. The
  bench keeps 9 of 17 checked sites instead of 13 (its sieve has none left, about 6.4M to 1M checks a round); the
  box ratio went from 1.0068 to 0.9998. CI runners near 343 ms per unchecked round gave 1.054-1.056 with the old
  code while the rest gave 1.009-1.041 (docs/ci.md); the 5% limit is unchanged. Kernel and tests/fs output is
  byte-identical. New tests/bounds/elide_alias.cud (5 positive and 12 negative functions), oob_while.cud and
  oob_addr.cud. Reseeded.
- `16f9c5d` Fix: the OS boot harness glued its box-freeze and suspension notes to the next guest serial line
  (inv235 O2 `os/kaslr` counted 4 of 5 kexecs: `[harness: box frozen 3s, not counted]kexec: new kernel
  relocatable, ...`). A note now gets its own line, or waits in the end-of-log notes when a guest line is still
  arriving; the result line still reports the freeze. New self-test check `boot-harness note-own-line`.
- `acf76a3` Fix: the ESP and ISO were not reproducible with mtools before 4.0.48 (Ubuntu 24.04 has 4.0.43; seven
  public-CI failures). `mformat -C` sizes a new image by writing its last sector, and before 4.0.48 that sector
  came from an uninitialized buffer; `tools/repro-mformat` now zeroes it, as 4.0.48 does, so box images are
  unchanged. New `efi-build/mformat-last-sector`. Images from 4.0.43 and 4.0.48 still differ in the OEM name.
- `cadc75a` Fix: `cudc -g` changed `--fs-*` code. The `-g` line markers were in the output while the `--fs-opt`,
  `--fs-live`, `--fs-temps` and `--fs-ssa` passes ran, and the passes end their windows and SSA blocks at labels,
  so the `--fs-ssa` kernel built with `-g` was 0x110 bytes larger than without it. The markers are now taken out
  around the passes and put back after; `-g` output equals non-g output apart from the debug information.
  Reseeded.
- `bb5ad6d` Fix: dwarf/image-unchanged-by-g could not fail (memimg always exits 0 and the test read only its exit
  status). It now requires memimg's `SAME` line and builds its `-g` kernel with build/kernel's flags.
- `0669f6f` docs/SYSTEMS.md "SSA stop rule": `--fs-ssa` repeats its rewrites until a round changes nothing or 12
  rounds (FS_SSRND) have run; the push/pop rewrite runs only in a round where folds and copies settled, so 45
  kernel functions are cut off (87,350 instructions at 12 rounds, 87,240 at 16). The limit is unchanged.
- `fede009` Fix: the O0 kernel kept the SSA backend. The kernel build put `--fs-ssa` before `$CUDC_FLAGS`, so the
  O0 gate (and CI's boot-o0) booted `--fs-ssa -O0` code; with `-O0` in `$CUDC_FLAGS` the kernels are now built by
  the plain freestanding code generator (exactly `cudc -O0`, every bounds check kept: 2275 of 2275). New
  `kernel-build/O0-no-fs-ssa`. User programs, modules and the EFI loader keep `--fs-ssa`.
- `89305ae` `sqrt(x)` intrinsic in freestanding code: one `sqrtsd` / `sqrtss` for an f64 / f32 (correctly rounded,
  NaN for a negative argument; an integer needs `f64(x)`; a program's own `def sqrt` wins). New tests/fs/fsqrt and
  tests/errors/sqrt_int_fs. Reseeded.
- `f6241c4` v1 reservation 5 (abi3): the CPython embed's binding layer uses only the stable ABI. Run and eval go
  through `Py_CompileString` / `PyEval_EvalCode` instead of `PyRun_*`, a one-argument call through `PyObject_Call`
  instead of `PyObject_CallOneArg`; only the PyConfig init of the embedding host (`forge_py_init`) is outside the
  stable ABI (abi3 floor 3.10). New `cpython-embed/stable-abi` check against the pinned `Misc/stable_abi.toml` and
  run/eval error-path checks. An abi3 extension module waits for PIC code and shared-object output.
- Migration (0.23.0): since `2d89c82` a store whose data key was made before `87b91fb` gets a fresh data key at
  its first open, with no request needed: the object log is re-encrypted through the crash-safe rotation of
  `e59be70`. Old disk copies and the second physical slot of each log block stay under the old key until
  overwritten.
- `2d89c82` A data key made by the pre-`87b91fb` derivation is detected at each open (`od_dk_weak`: the old
  salt-to-key relation holds for all four word pairs) and rotated unasked. A detector self-test runs first, and the
  boot log reports it and the verdict. New `os/objstore-dk-prefix-rotate` (a host-written pre-fix slot); tests/os
  expected results 62 to 63.
- `e59be70` Crash-safe data-key rotation: boot with fw_cfg `opt/forge/rotatedk` = `rotate-data-key` to re-encrypt
  every object log block under a fresh independent data key from a new RDSEED/RDRAND+TSC pool (KEK kept, fresh
  wrap salt). The rotating key slot holds both data keys and is written first through the two-copy order, so a
  crash in the middle is resumed at the next boot; `rotate-data-key:stop-after:N` simulates one. New
  `os/objstore-dk-rotate` and `os/objstore-dk-rotate-crash`; expected results 60 to 62.
- xHCI fix: the USB keyboard could go silent after the switch to MSI-X when its last polled report (the Enter
  release) was posted between draining the event ring and enabling the interrupter, which left Event Handler
  Busy set with no interrupt sent. `xh_irq_init` now enables the interrupter first and drains after. Found by the
  inv230 OS precheck (`os/drivers`, reproduced under CPU load).
- Test fix: tests/os/forgefs.sh found the two key-file copies in the disk image with a grep of the slot's first 32
  bytes, which never matches when the random wrap salt holds a newline byte; the passphrase-change crash test then
  failed. It now searches the fixed 16-byte prefix and compares all 32 bytes (`koffs`).
- Migration (0.23.0): since `93f788d` a v1 key slot is upgraded to v2 at its first unlock, and since `7e04ddb` a
  store from before inv229 gets its second key copy `objects.keyb` at its first unlock; both are written through
  the crash-safe two-copy order. Data keys made before `87b91fb` stayed until data-key rotation (`e59be70`, `2d89c82`, above).
- `93f788d` A v1 key slot (unsalted SHA-256 KEK) is upgraded at its first unlock: the same data key under PBKDF2 of
  the same passphrase with fresh salts, as the next key slot generation. `os/objstore-legacy-slot` checks the
  upgraded slot on the host and a second boot.
- `84d094d` Passphrase change: boot with the current passphrase as fw_cfg `opt/forge/userkey` and the new one as
  `opt/forge/newkey`; the data key is rewrapped under the new passphrase (fresh salts, next generation) and the
  object log is not rewritten. Once the first copy is flushed the old passphrase opens nothing. New
  `os/objstore-passphrase-change` and `os/objstore-passphrase-change-crash`; tests/os expected results 58 to 60.
- `7e04ddb` The key file has two copies, `objects.key` and `objects.keyb`, and a slot carries a generation and a
  SHA-256 of its bytes. A rewrite goes to the copy that is not current first and is flushed before the other, the
  intact copy with the higher generation is current, and a missing, damaged or older copy is rewritten from it.
  New `os/objstore-key-two-copies` and `os/objstore-key-copy-repair`; expected results 56 to 58.
- Migration (0.23.0): stores made before `2417854` keep their v1 key slot (unsalted SHA-256 passphrase key) and
  stores made before `87b91fb` keep their weaker data key; both still unlock, and the boot log names a v1 slot.
  Neither is upgraded in place by that batch; the passphrase change and the v1-to-v2 upgrade came in inv229
  (above), and data-key rotation came in inv231 (above). Making a new store gives a v2 slot and an independent data key.
- `2417854` The object store's passphrase key is PBKDF2-HMAC-SHA256 with a 128-bit salt and 20000 iterations (key
  slot v2: version, KDF salt and count in `objects.key` words 16..19; about 0.5 s on QEMU TCG), replacing one
  unsalted SHA-256. `pb_kdf` is in crypt.cudi with known-answer tests in tests/fs/crypt.cud. The raw passphrase is
  wiped after the store is opened. New `os/objstore-kdf-salted` and `os/objstore-legacy-slot`; tests/os expected
  results 54 to 56.
- `e6cbdce` The data key's entropy pool mixes up to 32 RDSEED and 32 RDRAND words (`hw_rand`, cpux.cudi) with the
  512 TSC jitter samples when CPUID reports them; a missing, 0, all-ones or repeated value is refused and counted.
  New `os/objstore-key-entropy`; expected results 53 to 54.
- `87b91fb` The data key and the plaintext wrap salt are independent PRF outputs of the entropy digest (fix: the
  salt was digest words 0..3 and the data key mixed those words with words 4..7, so reading the salt left the data
  key 128 unknown bits). New `os/objstore-data-key-independent`; expected results 52 to 53.
- `63c4d7f` Release kernel hardening (the plan's 0.23.1 items): the release kernel is booted on the BIOS path from
  its own GRUB ISO (`os/kernel-release-bios`, KERNEL OK and one kexec) and its generation prints no test/debug line
  (`os/kernel-release-quiet`); tests/os expected results 50 to 52. `page tables built: pml4 at`, `higher half:
  rip ..., rsp ...` (it gave away the image slide) and the CPU 0 irq-off watch (`i0_watch`, one `rdtsc` per tick,
  moved from apic.cudi to kdebug.cudi) are test/debug only, behind `kdbg_paging`, `kdbg_higher_half`, `kdbg_tick0`,
  `kdbg_watch_reset` and `kdbg_watch_report`. tests/kernel-release checks they are absent from the release kernel.
- `394fa68` `cuditor pkg` `build`, `stage` and `vendor` refuse a cuditor.lock whose `registry_key` differs from
  cuditor.toml's `[registry] key` before reading any index, naming both keys (fix: a mismatch was refused only
  by the final whole-lock comparison, as "edited or is stale"; the c2347c9 note that it was not compared was
  wrong). tests/pkg/run.sh 52 to 57 checks.
- Migration (0.23.0): cuditor.lock is now lock_version 2 (`b4e1b88`); `build`, `stage` and `vendor` refuse a version 1
  lock, so run `cuditor pkg lock` once per project and review the new lock. docs/SYSTEMS.md also describes the trust
  on first use of the `[registry] key` and the manual key-rotation process (`c2347c9`).
- `8a4a093` A second module-level `NAME: T` declaration is `error: line N: redeclared global NAME` in hosted and
  freestanding mode (fix): freestanding builds used to fail later in fas with `symbol redefined`, hosted mode
  accepted it silently. New tests/errors/dup_global.cud and dup_global_fs.cud; seed refreshed.
- `17cd45d` tests/user-build expects 122 build/user artifacts (sysfuzz adds .s .o .elf .raw; fix: 2961a9a left the
  count at 118).
- `2961a9a` `sysfuzz`, a seeded ring-3 syscall and capability fuzzer (the plan's item 7, batch 1): every syscall
  gated by a capability it does not declare must return EACCES, numbers outside the native table ENOSYS, then N calls
  with random arguments (huge lengths, kernel and non-canonical pointers, random path bytes) must leave its canary,
  pid and console intact. The OS suite runs `sysfuzz 7 3000` on every boot path (`sysfuzz: PASS`).
- `0d6ef27` Boot harness: box freezes inside the `FORGE_BOOT_INPUT` injection are counted and reported (fix). The
  injection loop never ran the freeze check, so inv224's os/desktop failed with no freeze noted: a box stall let the
  guest's 30 s input window run out with the last 6 of 36 commands unsent. Each command is now checked, the log says
  `[harness: box frozen Ns during input injection, not counted]` and how long the injection took, and any freeze
  shows on the result line. The result still fails. New self-test line `boot-harness input-freeze`.
- `0e763a8` `cuditor pkg vendor [DIR]` (the plan's item 6, batch 4; item 6 is done): after the same lock check as
  `build`, copies only the locked versions and their signed indexes into a new directory and checks the lock
  against the copy, so `--registry vendor` builds offline with the same binary hash. tests/pkg/run.sh 46 to 52
  checks.
- `b4e1b88` Rolled-back registry indexes are refused (the plan's item 6, batch 3): cuditor.lock (now lock_version 2)
  records per package the newest publish time and yanked count of the index it was made from; `build` and a relock
  refuse an older, still validly signed index (a stale mirror, a rolled-back yank). Version 1 locks must be
  relocked. tests/pkg/run.sh 39 to 46 checks.
- `f6b38a7` Dependency cooldowns (the plan's item 6, batch 2; no index format change): with `[registry]`
  `cooldown_days = "N"` in cuditor.toml, `cuditor pkg lock [--now UNIX]` does not newly select a version whose
  signed publish time is less than N days old; `cooldown_exempt = ["name", ...]` exempts packages. Existing locks
  keep building and the lock does not record the time. tests/pkg/run.sh 29 to 39 checks.
- `14a931a` Signed package index (the plan's item 6, batch 1): each registry package has `<name>/index` (v1: version,
  publish time, yank flag and package hash per line) and `<name>/index.sig`, an Ed25519 signature over
  `cuditor-index-v1 ` + sha256(name, newline, index); it replaces `<name>/versions`. cuditor.toml pins the registry
  key (`[registry] key`, also recorded in cuditor.lock); `lock` and `build` refuse an unsigned, edited, wrongly
  keyed or renamed index and package files that differ from the index hash. New `cuditor pkg publish` (versions
  are immutable, publish times never go back, only the current key holder appends) and `cuditor pkg yank`: a
  yanked version is never newly selected but still builds, with a warning, from a lock that has it. Fixture
  packages moved to tests/pkg/packages and are published with the test-only key tests/pkg/test-key.seed;
  tests/pkg/run.sh 12 to 29 checks.
- `25d0ecc` tools/ed25519.cud: `hexpublic`, `hexsign` and `verify PUBHEX SIGHEX MSGFILE` (the kernel's
  `ed25519_verify`, messages up to 96 bytes; exit 0 valid, 1 invalid, 2 bad input). The usage line lists the new
  verbs. tests/ed25519-tool 10 to 22 checks.
- `479ee13` Language server, last slice of the plan's item 5: references and rename take in the `.cudi` files next to a
  document, completion offers the names the includes define (functions, `extern def`s, structs, globals), and `p.f`
  resolves to a struct field when `p` is annotated with a struct or a pointer to one (definition, hover, references,
  completion after `p.`). On the kernel the first references request takes about 5 s, later ones about 0.5 s.
  tests/lsp/run.sh 78 to 88 checks.
- `4c7daf9` Fix: a struct's field names no longer count as top-level names of its file; through the include lookup
  of `ccda869`, a bare `a` resolved to a field `a`.
- `ca69031` Incremental language-server checks: an edit that changes only blank or comment lines is parsed again but
  not compiled again, and the last compile's diagnostics move to the new line numbers; any code line, or any change to
  a file the compile reaches through include or import (open buffer or disk), compiles again. On the kernel about
  90 ms per comment-only edit instead of about 290 ms. `forge/stats` reports `reused`; tests/lsp/run.sh 70 to 77 checks.
- `ccda869` Language server through include files: `cuditor lsp` resolves definitions and hover in freestanding
  sources (kernel, EFI loader, modules) through `include`, including structs, `extern def`s and globals, and a
  `.cudi` sees the names of the `.cud` that includes it. A `.cudi` is checked through that root, with the unsaved
  buffer compiled in place via hidden siblings that are removed afterwards; errors cudc reports inside an include
  appear in that file, with one diagnostic on the `include` line of the files above it, and a missing include is
  shown on the line that names it. tests/lsp/run.sh 45 to 70 checks (tests/lsp/fsproj).
- `594dfd7` USB smoke image: `tools/usb-image.sh` writes build/usb/incudela-usb.img, a reproducible BIOS+UEFI hybrid
  raw image (the kernel ISO tree with `incudela.smoke`, packed by tools/repro-mkrescue from distro GRUB, xorriso and
  mtools). Its EFI system partition holds only the removable-media `\EFI\BOOT\BOOTX64.EFI`, as forge.iso does. The
  tool only writes a regular file and refuses /dev paths; docs/usb.md covers writing it to a stick (pick the right
  device) and the first real-hardware boot. `incudela.smoke` runs only the self-tests that need no QEMU device (no
  virtio disk, drivers, modules, shell or kexec) and prints a `smoke (incudela.smoke):` line before KERNEL OK.
  tests/os/usb.sh boots the image as qemu-xhci + usb-storage under OVMF and SeaBIOS; os/result-count 45 to 50.
- `57de60c` Per-CPU run-queue locks: each run queue has its own spinlock (`rql[q]`); `rq_lock` keeps blocking,
  waking, wait queues, mutexes, condvars, channels and the process tables. No lock is held across `ctx_switch`
  any more: `Thread.on_cpu` stays set until the CPU that switched away from a thread has saved it, and a CPU
  waits for it before switching to that thread (and `thread_free` before freeing it). A running thread's timer
  or yield switch takes no `rq_lock`. Kernel unsafe report unchanged (168 functions, 659 ops). Benchmark
  (`tests/os/schedbench.sh`, TCG on the box), yields/s on 1/2/4 CPUs: about 280k/140k/53k before, 270k/395k/205k
  after; mutex/condvar ping-pongs/s about 141k/70k/24k before, 134k/155k/78k after.
- `a5dcf60` Scheduler benchmark: `incudela.schedbench` on the boot command line runs 2 yielding threads and one
  mutex/condvar ping-pong pair per CPU for 2 s and prints a `schedbench:` line; tests/os/schedbench.sh boots it
  with -smp 1, 2 and 4. A measurement only; it never gates.
- `669946e`, `3c4c48e` public CI (gated as 6020666; pushed in two commits because a git push of a workflow file
  needs the token's workflow scope, so `.github/workflows/ci.yml` came through the GitHub API in 3c4c48e, with
  the same tree as the gated one): .github/workflows/ci.yml builds from the committed seed (FIXPOINT/SEED/TOOLS OK), runs
  `SKIP_OS=1 ./run_tests.sh` at O2 and boots the -O0 kernel in QEMU to KERNEL OK (tests/os/ci-boot.sh, no retry).
  QEMU, GRUB, xorriso, mtools and OVMF come from the runner's apt packages only; no secrets, `contents: read`,
  actions pinned to full commit SHAs, a timeout on every job. tests/ci checks these rules and refuses a copy
  breaking each one. README CI badge; docs/ci.md. The full OS suite stays the dev-box gate.
- `c96256e` run_tests.sh runs its non-QEMU blocks as 62 items in lanes: lane S (the OS artifacts in build/kernel,
  build/user, build/efi, ... and their tools) in order in the foreground, the other lanes as background jobs,
  tests/bounds alone after them, and tests/os (QEMU) alone after everything. Output is printed in item order and
  is the serial output; a failed item's log is printed in place with a pointer to build/par/NN.log.
  `RUN_TESTS_SERIAL=1` keeps the serial run. Non-QEMU wall time on the box (O2): 1173 s to 589 s, same 1106
  results.
- `83256b0` The hang probe and the KASLR test/debug hooks (the `KASLR: kernel image at`/`KASLR: big heap at` lines
  and the unslid `.text` check) are test/debug only: they live in examples/kernel/kdebug.cudi, and
  `build/kernel-build --release` builds build/kernel-release/kernel.elf with the empty hooks of krelease.cudi.
  The OS tests still boot the test/debug kernel; KASLR itself and the `ktest_hooks` gate on syscalls 408/409
  are in both. Kernel instructions: test/debug 83,085 to 83,106, release 82,971. Check: tests/kernel-release.

## 0.22.0 (2026-11-19): SSA backend, Phase 12.1 steps 4d to 4ak; the pre-rename names removed

- `9d48a9d` seed: cudc, fas and fld reseeded from this tree (last reseed 51f53b3); `./build.sh` prints SEED OK and
  SEED TOOLS OK again. seed.sha256: cudc-seed `7928d08a`, fas-seed `caec69e9`, fld-seed `76b48299`.
- `bc1a85f` the old spellings kept for 0.21.x are removed, as README "Renamed from Forge" promised: `./forge`,
  `# forge:` pragmas and cudseal's `# forge: caps(...)` lines, `.forge` modules, `forge.toml`/`forge.lock`,
  `FORGEC_FLAGS`, `FORGE_GUID_SEED` and the `forge.iommu=`/`forge.desktop` boot keys now have no effect
  (tests/oldnames). The one-time `\EFI\Forge\` migration, the on-disk magics and the FS partition type GUID
  stay. Kernel instructions 83,106 to 83,085.
- `ddcedab` tests/os/forgefs.sh no longer counts box freezes against a boot's 180 s: a wall gap of 5 s or more
  between two 1 s polls is a freeze, not counted and logged as `box frozen Ns, not counted`
  (tests/os/frozen.sh); guest running time stays capped at 180 s. Check: `os/forgefs-freeze-accounting`
  (os211b: boot 0 killed by `timeout 180` after a 12-minute freeze).
- `5b81e0a` The OS boot harness (tests/os/boot.cud) keeps a read end of QEMU's stdin pipe and monitor FIFO,
  so writing `q` to a QEMU that already exited no longer kills it by SIGPIPE (exit 141, no result line, no
  log: `os/kernel-iommu` lost in os211b); writes are checked. Check: `os/boot-harness-early-exit` (a stub
  QEMU that exits before `q`; missing markers, a wrong exit code and a failed screendump still FAIL).
- `571967d` The OS boot harness reports a missing or truncated screendump as `screendump failed` (a
  framebuffer FAIL with its result line and log) instead of crashing on None.
- `f6890f1` `--fs-ssa` moves a constant index read once by a scaled address into its displacement (step 4ak,
  `mov %rdi,24(%rax)`): kernel instructions 83,521 to 83,106.
- `b449cc3` `--fs-ssa` lets `ud2` end a path, so a bounds check's pass label keeps the index register and the
  `%rcx` copy goes (step 4aj): kernel instructions 84,336 to 83,521.
- `174afe2` `--fs-ssa` folds a `lea ADDR,%rT` read only by the next mov, through `(%rT)`, into that mov
  (step 4ai, `mov (%rax,%rcx,8),%rax`, `mov %rsi,8(%rax)`): kernel instructions 86,168 to 84,336.
- `dc50329` `--fs-ssa` puts a checked index's `imul $8` scale into the address it forms (step 4ah, `lea
  (%rD,%rR,8),%rD`): kernel instructions 87,642 to 86,168.
- `1aabd27` `--fs-ssa` deletes a `jmp .LFk` whose target is among the labels straight after it (step 4ag):
  kernel instructions 89,193 to 87,642.
- `4ccc1aa` `--fs-ssa` deletes the never-run lines straight after an unconditional `jmp` with no label between
  (step 4af, `jmp; jmp` after `break` and `jmp; xor` after a loop exit): kernel instructions 90,924 to 89,193.
- `f2ffc23` Kernel irq-off watch counts CPU 0 timer gaps of 5 s or more apart as "guest not running" (a box
  freeze: the guest TSC follows host time), keeping them out of the longest gap and the over-250-ms count;
  diagnostic only (kbs-s1 stress: 126 s, 304 s and 140 s gaps were box freezes).
- `9a49dc7` Kernel stop-machine fix: a CPU parked for one round that answers the next round from its park
  loop stays parked for it instead of running again (kbs-s1 boot 30: `#UD` in `sys_getppid` while livepatch
  rewrote it). `stop_machine stress` now checks that no other CPU runs inside each of its 3000 rounds
  (without the fix 40 of 40 loaded boots failed, with it 40 of 40 passed).
- `097fd12` Kernel CPU 0 interrupts-off watch (diagnostic only): one `rdtsc` per CPU 0 timer tick keeps the
  longest gap between timer interrupts in the shell session, reported as `irq-off watch: ...` and in the hang
  probe; `os/irq-off-watch` logs it and never judges it (inv203 hypothesis H1).
- `f442570` OS hang dumps record the guest's input counters: each kernel prints a `hang probe:` line with the
  slid addresses of `kbd_irqs`, the new `ps2_rd`, the input journal and tick counters, and tests/os/boot.cud
  reads them on cpu 0 into `LOG.hangN`; `os/hang-probe-live` runs the reads at KERNEL OK (inv203: 99 IRQ1
  against 115, the tail of a typed line lost).
- `ad017f8` `--fs-ssa` folds `setCC; movzbl; test; je|jne L` through a same-sense `je|jne F` at L
  straight to F (step 4ae through-merge stop): kernel instructions 91,805 to 90,623; short-circuit
  merges that keep `setne` at L stay refused.
- `cc90ae0` `--fs-ssa` retargets `imul $N,…,%rax` and stores `%rS` straight to MEM (step 4ac) and turns
  unread-flag `add`/`sub` through `%rax` into `lea` into `%rD` (step 4ad): kernel instructions 92,421 to
  91,805.
- `e2e00c6` `--fs-ssa` folds a one-use `xor`/`mov $N,%rax` into `movq $N,MEM` or `mov $N,%rD` (step 4aa)
  and retargets a one-use `lea`/`mov MEM,%rax` copy into `%rD` (step 4ab): kernel instructions 93,068 to
  92,421; setCC chains left for a later flag-safe stop rule.
- `025419d` `--fs-ssa` drops `mov %rS,D(%rbp); mov D(%rbp),%rS` reloads (step 4y) and `add $0,%rsp`
  after calls (step 4z): kernel instructions 93,932 to 93,068.
- `f949df7` `--fs-ssa` rewrites `setCC %al; movzbl; test; je|jne L` as one `jCC` when L does not
  consume flags and neither edge reads the 0/1 (step 4x); duplicate tests are dropped even when the fold
  is refused: kernel instructions 94,731 to 93,932; short-circuit and/or merges that keep `setne` at L
  are left alone.
- `b338b9b` fas/fld write `path.tmp` then `rename(2)` onto `path`; cuditor `-o` links to `out.new` then
  `mv -f`; tests/fas snapshots each `.s` before as vs fas (inv192 O2 one-off `fas build/user/bg.s` FAIL).
- `2fb9a99` tests: `fs-ssa-mul-shape` accepts two-op or three-op `imul $N` (no `mul %rcx`) after step 4v.
- `84f8499` `--fs-ssa` rewrites `and $N,%rax` whose value only feeds setcc as `test $N,%rax` (step 4w):
  kernel instructions 94,742 to 94,731, copies into %rax 979 to 958.
- `53b86ed` `--fs-ssa` folds `mov $N,%rcx; mul %rcx` / `imul %rcx,%rax` with the multiplicand already in
  %rax into `imul $N,%rax` when the high half is unread (step 4v): kernel instructions 95,191 to 94,742,
  copies into %rax 1,035 to 979.
- `f061ac1` `--fs-ssa` folds `mov $N,%rcx; alu/cmp %rcx,%rax` when a later call only falsely counts as
  reading %rcx (step 4u, same `fs_ssa_rcx_lo` as 4t): kernel instructions 95,918 to 95,191, copies into
  %rax 1,056 to 1,035.
- `1d473c1` `--fs-ssa` folds remaining `mov $N,%rcx; shr|shl|sar %cl,%rax` via `fs_ssa_rcx_lo` and
  rewrites unread-flag `sub $N,%rax` after a copy into %rax as `lea -N(%rS),%rax` (step 4t): kernel
  instructions 96,055 to 95,918, copies into %rax 1,074 to 1,056.
- `93a1258` `--fs-ssa` drops a redundant `test %rax,%rax` after `and`/`or`/`xor` into %rax when those
  flags were unread (step 4s): kernel instructions 96,232 to 96,055.
- `4c0b68b` `--fs-ssa` folds `mov $N,%rcx; shr|shl|sar %cl,%rax` into `shr|shl|sar $N,%rax` when that
  %rcx is read once and N is in 0..63 (step 4r): kernel instructions 96,843 to 96,232, copies into %rax
  1,185 to 1,072.
- `f944491` tests: tools/fsfuzz.cud negates one generated condition in eight (`not (...)`) and joins two
  compares with `and`/`or` in another one in eight.
- `9764d45` `cudc --fs-ssa` (opt-in, implies `--fs-temps`): SSA values for the scratch and argument
  registers and the flags over each function's control-flow graph, checked by a verifier, and three
  use-count folds (a constant in %rcx into its ALU op or compare, `xor`+`cmp` into `test`, `setCC`/`movzbl`/
  `test`/`je` into one `jCC`). The first pass landed under the optimizer landing rule (optcov group, fsfuzz
  ten builds and 72 combination flag sets). Code built without the flag is byte-identical.
- `55790c5` the kernel and kernel-next are built with `--fs-ssa`: .text 508,896 to 457,536 bytes (-10.1%),
  instructions 134,600 to 120,544; `--unsafe-report` unchanged (168 functions, 659 ops).
- `70e9cf8` `--fs-ssa` also deletes register writes nothing reads (step 4e): kernel instructions 120,544 to
  119,967.
- `68836cb` `--fs-ssa` propagates register copies (step 4f): a read of %rB that holds a `mov %rA,%rB` copy
  reads %rA while %rA still has the same value; the unread copy then dies. Kernel instructions 119,967 to
  118,980.
- `f69eff8` the UEFI loader, the kernel modules and the user programs are built with `--fs-ssa` (step 4g):
  instructions -25.9%, -21.0% and -24.6%; incudelax64.efi 13,312 to 10,752 bytes.
- `ec90a5a` `--fs-ssa` tracks the callee-saved registers %rbx and %r12-%r15 (step 4h): a call preserves
  them and `ret` reads them, so copies out of them propagate too. Kernel instructions 117,427 (from 118,980),
  `mov %rbx,%rax` 2,415 to 1,957.
- `f589a68` `--fs-ssa` lets a move whose only reader is the next line's `mov %rA,%rB` write %rB itself (step
  4i, the start of SSA-based allocation of the temporaries). Kernel instructions 115,086, `mov %rax,%rdi`
  4,474 to 3,535, .text of kernel.cud 453,291 (before step 4h) to 441,355 bytes.
- `ee71af6` `--fs-ssa` finds the live phis on a worklist instead of sweeping until stable: the kernel compiles
  in 2.2 s instead of 5.5 s, with byte-identical output.
- `cb3cba0` `--fs-ssa` computes a value in its copy's register over the whole straight-line range before the
  copy (step 4j): kernel instructions 115,086 to 112,737, `mov %rax,%rbx` 805 to 394, .text of kernel.cud
  434,491 bytes.
- `8b021f5` `--fs-ssa` lets such a range start with `xor %eA,%eA`, zeroing the copy's register instead (step
  4k): kernel instructions 112,737 to 112,268, .text of kernel.cud 433,131 bytes. Temporaries whose range
  crosses a label, the planned step 4k, were measured not to occur in this code generator and are not handled.
- `9f35795` `--fs-ssa` keeps a straight-line `push`/`pop` round-trip of a nested operand in a free register
  (step 4l): kernel instructions 112,268 to 109,854, pops 3,365 to 1,349; .text of kernel.cud 433,951 bytes
  (+0.2%, a register move is longer than `push`/`pop`).
- `aa27d7b` `--fs-ssa` rounds are cheaper (scratch tables kept between rounds, a per-line cache of what each
  line reads and writes, merge sweeps that skip unchanged positions): the kernel compiles in 1.74 s instead of
  2.31 s, with byte-identical output.
- `2388c61` `--fs-ssa` gives a function eight rounds instead of four: kernel instructions 109,854 to 108,520,
  pops 1,349 to 1,049, .text of kernel.cud 431,167 bytes; compile 2.36 s.
- `684e865` `--fs-ssa` computes call arguments straight in their registers (step 4m): a call reads %rax only
  as the vector count of a variadic callee (an argument in %xmm), so `lea s(%rip),%rax; mov %rax,%rdi` becomes
  `lea s(%rip),%rdi`. The measurement before it: 5,138 of the kernel's 17,583 register moves set up a call
  argument through %rax. Kernel instructions 108,520 to 103,596, moves to 12,656, .text 416,495 bytes.
- `a8c4c9f` `--fs-ssa` propagates copies into memory operands (step 4n): the base and index registers and the
  stored register read the copy's source, so an array store `mov %rax,%rcx; mov %rdx,%rax; mov %rax,(%rcx)`
  becomes `mov %rdx,(%rax)`. Kernel instructions 103,596 to 102,244, moves to 11,296, .text 412,527 bytes.
- `51b964b` fix: the `--fs-ssa` SSA form gave every position after a loop header a phi of its own, so
  copies inside loops were never propagated (`mov %r8,%rax; cmp %rdi,%rax` stayed). A position with one
  predecessor now takes that predecessor's values. Kernel instructions 102,244 to 101,399, register moves
  11,296 to 10,447.
- `f0df4f8` `--fs-ssa` keeps step 4l's push/pop round-trips in a register across a bounds check's failure
  path, which never comes back (step 4o); the failure call's alignment pad goes with the push. Kernel
  instructions 101,399 to 99,001, pops 1,058 to 459, .text 410,143 to 404,031 bytes.
- `79944e3` `--fs-ssa` rounds cheaper again, with byte-identical output: a row cache per line so an unchanged
  line is not parsed again in the next round, a one-predecessor shortcut in the merge sweeps, and cheaper line
  checks in fs_regalloc. The kernel's `--fs-ssa` compile 3.14 to 2.30 s.
- `359c52d` `--fs-ssa` drops copies into %rax that feed an `add`, an `imul` by a constant or a `push` (step
  4p): `lea N(%rS)`, `lea (%rS,%rT)`, `imul $N,%rS,%rax`, `push %rS`; twelve rounds per function instead of
  eight. Kernel instructions 99,001 to 97,286, copies into %rax 2,276 to 1,360, .text 404,031 to 399,599
  bytes; compile 2.46 s.
- `8d9befc` fix: `--fs-ssa` no longer treats `mul` as reading %rdx (only `div`/`idiv` read the rdx:rax
  dividend). Kernel instructions 97,286 to 97,267, pops 437 to 426.
- `51f53b3` `--fs-ssa` keeps push/pop round-trips that cross a call in a callee-saved register when the call
  needs only an alignment pad, and folds unread-high-half `mul` by a constant into three-operand `imul`
  (step 4q). Kernel instructions 97,267 to 96,843, pops 426 to 410, copies into %rax 1,185, .text 397,855 bytes.

## 0.21.1 (unreleased): rename cleanup

- `e67d124` fix: tools/fsfuzz.cud generated its programs with `# forge: no-runtime` and
  `# forge: stack-protector`, which 0.22.0 would stop reading (the fuzzers would then test the hosted
  path); they write `# cuditor:`. `cuditor pkg` now really reads a project's old `forge.lock` (it checked
  and compared only `cuditor.lock`). Two compiler comments name the real old spellings again.
- `e0f1573` every old spelling kept until 0.22.0 (`# forge:` pragmas and caps lines, `.forge` modules,
  `forge.toml`/`forge.lock`, `FORGEC_FLAGS`, `FORGE_GUID_SEED`, `./forge`) prints one
  `warning: OLD is deprecated, use NEW` line on stderr; the output stays byte-identical (tests/oldnames, which clears the old names it does not test, since the O0 gate
  exports `FORGEC_FLAGS`).
- `2c242f9` tests: OS hang dumps also record interrupt delivery (`info pic`, `info irq`, `info lapic N`
  for every vCPU).
- `5e2c56d` fix(tests): the OS boot harness times guest silence on CLOCK_MONOTONIC. The box VM is
  suspended now and then and the wall clock jumps; the harness counted the jump as guest silence, which
  gave the inv167 kexec-old-to-new and inv171 bootpol2 false HANGs (each claimed more silence than the
  QEMU process had lived). Suspensions are logged and not counted; the stall limit and timeouts are
  unchanged.

## 0.21.0 (unreleased): Forge becomes Incudela (the OS) and Cuditor (the language)

The old names keep working for this release (README, "Renamed from Forge"); on-disk magics, the FS
partition type GUID and the Linux personality's `uname` strings are kept for good.
- `da81abc` the language is Cuditor: `.cud`/`.cudi` sources, the compiler `cudc` (`seed/cudc-seed`), the
  driver `./cuditor`, `# cuditor:` pragmas, `cuditor.toml`/`cuditor.lock`, `CUDC_FLAGS`,
  `INCUDELA_GUID_SEED`, and the tools cudseal, incudela-part, cud_test, cud_verify and c2cud.
- `1aec031` fix: cudseal (and cudseal.py) read `# cuditor: caps(...)` and still the old `# forge:`.
  After the rename both matched only `forge:`, so every program was sealed with caps 0 and every boot
  panicked at the `bin/cat` seal check (gate inv165).
- `81c05dd` licences: Incudela under Apache-2.0, Cuditor under MIT (LICENSE says which applies where;
  LICENSE-APACHE, LICENSE-MIT, REUSE.toml).
- `c01b041` the OS is Incudela: `incudela-kernel 0.2.6`, the Incudela UEFI loader, Incudela FS, the
  `incudela.iommu=`/`incudela.desktop` boot keys (the `forge.` keys still read).
- `36252c3` fix: tests/t3.expected and tools/incudela-part.cud follow the new name (inv165).
- `f429c5a` the ESP folder moves from `\EFI\Forge\` to `\EFI\Incudela\` with a one-time migration
  (tools/espmigrate.cud) that keeps the old folder until the new one boots.
- `0b6ceeb` fix: a disk not migrated yet may carry an older build's init.elf; the kernel accepts it only
  from `\EFI\Forge\` (kexec-old-to-new requires the alias line), and migrated disks keep the strict check.

## 0.20.1 (unreleased): self-test race fix

- `411b601` fix: the boot-time tlb_test freed its worker threads after they reported done but possibly
  before they exited; under host load the kernel panicked "thread_free: thread still alive". It reaps
  them (waits for T_DEAD), and a new boot self-test (`thread reap: 4 workers ...`) reproduces the race
  without load.
- `f334521` tests: kexec-compat builds the old 61b3e85 kernel with that one-line teardown fix ("old build
  plus the 411b601 self-test teardown fix; the handoff format is untouched").

## 0.20.0 (unreleased)

### Ownership-typed struct fields (build-plan item 2)
- `c081619` Stage 1 (designed with ChatGPT): `own[T]` fields are laid out (8 bytes, 8-aligned) but every
  access is refused until Stage 2.
- `4f9aec0` Stage 2 (designed by ChatGPT, reviewed here): direct `own[T]` fields of local structs get
  per-field move, initialisation and borrow state, joined across branches and loops.
- `05df144` fix: only the outermost assignment target takes the field-store path (double move and a write
  under a shared borrow inside targets).
- `9d057e6` Stage 3a (designed by ChatGPT, reviewed here): an `own[T]` field behind a local
  `own`/`mut`/`ref` pointer is usable as a place (`p.head.id`); moving it out waits for `take`/`replace`.
- `c2d57f3` fix: Stage 3a review fixes (named-base guard, a real runtime test, the raw-pointer message,
  seven regression tests).
- `6e19afc` fix: the Stage 3a comment block in `fs_postfix` reformatted with `build/fmt` (gate inv152
  failed fmt-repo-clean on it).
- `f0cd802` fix: pointer arithmetic on `own`/`ref`/`mut` (`q + 8`) is an unsafe operation; in safe code it
  made a second owner (or borrow) of the neighbouring memory.
- `dc44810` fix: a whole-element `p[i]` of a pointer to owners (`ptr[own[T]]`, `own[own[T]]`) is an unsafe
  operation; `a = q[0]; b = q[0]` copied one owner into two.
- `77f5e7c` Stage 3b-min (designed by ChatGPT, implemented here): `nown[T]`, an affine owner that may be
  none, for locals, parameters/returns and struct fields; use as `own[T]` needs an `if o != 0:` proof. No
  globals, arrays or `take`/`replace`/`swap` yet.
- `101c34c` tests: ChatGPT's 3b-min review probes (44 run, none wrongly accepted) pinned as 15 refusals and
  a runtime test; the loop false rejection is documented in SYSTEMS.md.
- `4fb4c9b` Stage 3c (designed with ChatGPT, implemented here): `take(place)`, `replace(place, v)` and
  `swap(a, b)` on named places (own/nown locals, Stage 2 fields, fields behind a local own/mut pointer);
  the only way an owner moves into or out of a field behind a pointer. A condition calling one of them
  proves nothing (found by the 78-program adversarial set).
- `6caae93` fix: passing a `mut[T]` as a call argument while a shared borrow of it is live
  (`r = borrow(m); bump(m)`) is refused; the callee could write what the `ref` still reads.
- `b7f75eb` fix (to 3c): `swap(a, b)` refuses two places where one is reached through the other
  (`swap(x, x.next)`), which stored an owner into its own child (a cycle, two owners).
- `1a51b4b` Stage 3d (designed with ChatGPT, implemented here): `borrow(p.head)` / `borrow_mut(p.head.next)`
  through a local own/mut/ref pointer record the borrow on the root; nested own-field paths for reads,
  writes and `take`/`replace`/`swap`; `nown` steps need a check, `ref` roots stay read-only.
- `7632ffe` `nown[T]` globals and global `nown[T][N]` arrays (designed with ChatGPT, implemented here):
  they start none; a global and each element `a[i]` are places for `take`/`replace`/`swap` (index
  evaluated once) or a test for none, nothing else.
- `5d743d2` Stage 3e, kernel run queue (designed with ChatGPT, implemented here): `rq_head`, `current`
  and `idle_thr` are `nown[Thread][8]`, linked through `Thread.rq_next: nown[Thread]`; `rq_pop` is safe
  code, `schedule_l` has one transfer point, `thread_adopt` panics on a second owner. Kernel unsafe
  report 170 / 708 -> 168 / 701.
- `0bf232a` Stage 3f, kexec handoff records (designed with ChatGPT, implemented here): `struct PsRecord`
  and `struct KxdRecord` at the documented offsets (checked at boot); each record is written through one
  `own` that `ps_seal`/`kxd_seal` consume and adopted as one owner given back before the region is
  released. Kernel unsafe report 168 / 701 -> 168 / 659.

### Optimizer: Phase 12.1 steps 4a-4c
- `be09366` step 4a, `--fs-opt` promotes scalar locals in safe functions that also take frame addresses;
  kernel frame accesses -4.0%.
- `604811f` step 4b, liveness-based register sharing under `--fs-live` (byte-identical without the flag).
- `447067b` the kernel is built with `--fs-live` (frame accesses 11,975 to 11,125).
- `3b69d8a` step 4c, stack temporaries into registers (`--fs-temps`).
- `6b43bdd` the kernel is built with `--fs-temps`.
- `e72e5d3` tools/fsfuzz, a differential fuzzer for `--fs-opt`.
- `6dd80b0` docs: the `--fs-opt` asm audit as a checked list, kept complete by tests/asm-audit.
- `6091098` bench record integrity (`bench run` records the full HEAD sha and refuses a dirty tree).

### Optimizer correctness gate (build-plan item 3)
- `f5a044b` part a, tools/optcov: block coverage of the freestanding optimizer passes (252/284).
- `d2cc610` part b, `fsfuzz --combos`: every optimizer flag combination must give the same output.
- `2324477` part c, `optcov --check`: the 2 reachable never-hit blocks get tests, the other 30 are an
  allow-list with reasons.
- `1d4e26e` part d, `optcov --registry` and the landing rule: a new pass lands only with `optcov --check`
  and `fs-opt-combos` green.
- `4985232` fix: `-O0` turns off bounds-check elision in freestanding code (the O0 pass now runs a
  different code path for kernel and user code).
- `221b90f` fix(tests): efi-build/esp-reproducible builds both ESPs with the same FORGEC_FLAGS.

### v1 reservations 1-4
- `48ec0a6` 1: AI-provenance commit trailers, checked by `forge provenance`.
- `36786ed` 2: `noalloc`/`noio`/`noreclaim` effect names reserved (grammar v1.3).
- `b56affe` 3: an address-space ID in the device-grant ABI (drv 402); only 0 exists.
- `43b38fa` 4: process-state v2 records carry a checksum next to their version.

### Test infrastructure
- `7e4cf93` fix(tests): bounds-bench-overhead takes the median of 21 pair ratios, each pair the best of 3
  interleaved rounds per variant; the 5% limit is unchanged (inv156 failed at 6.95% with identical code).
- `bd07324` fix(tests): the unsafe baseline and provenance result names carry the directory, so two results
  no longer share a name (2026-11-15 assessment).
- `94824c4` fix(tests): run_tests.sh fails closed when the OS-test toolchain (QEMU, GRUB, xorriso, mtools,
  OVMF) is missing instead of silently skipping tests/os; `SKIP_OS` is the only opt-out and is never a gate pass.

### Plan and docs
- `ce37b64` CHANGELOG.md for 0.17.2 through 0.18.0 and the start of 0.18.1.
- `e21ccf8` current execution order, the six v1 reservations and a Version 2 section.
- `e287417` working screen first, then the reviewed core order and three never-reboot tiers.
- docs for the gate's whole-repo `build/fmt --check` preflight (the commit after 9c31307; the harness lives
  outside the repo).
- `630410a` fix(docs): README states the kernel unsafe ceiling as 168 / 659 (it said 170 / 709).
- `0cd8e2c` docs(kernel-core): Appendix A names all 39 OS results (it said 35).

## 0.19.0 (unreleased)

### Working screen (build-plan item 1)
- `caf405d` step 1, framebuffer graphics and a desktop boot (gfx.fsi, `forge.desktop`).
- `cfaa6b6` step 2, a terminal window that receives console text.
- `f2c39a8` step 3, PS/2 mouse and keyboard events with an on-screen cursor.
- `e0e40cd` step 4, a windowed compositor (z-order, damage repaint, click focus, drag).
- `be48d2a` step 5, a sandboxed program gets a window through the gfx capability.
- `6f29153` step 6, a desktop shell (taskbar, launcher, minimize); the working screen is complete.

### Interrupt-driven drivers (Phase 8)
- `7a6d513` USB HID step 1: the HID boot keyboard interface and its interrupt IN endpoint are configured.
- `d6abc5d` USB HID step 2: boot reports read and decoded from an interrupt IN ring.
- `2309455` USB HID step 3: the keyboard moves to MSI-X vector 0x52 and feeds the tty.
- `4358997` NVMe I/O completions on MSI-X vector 0x53 wake sleeping readers.
- `822db56` AHCI command completions on PCI MSI vector 0x54; `hw_quiesce` clears interrupt enables
  before kexec.

### DMA policy
- `ce02f98` boot-time DMA policy switch: a sealed `\EFI\Forge\boot.cfg` sets `iommu=strict|permissive`;
  `forge.iommu=strict` on the command line can only tighten; the default is unchanged.

## 0.18.1 (cut; no tag)

### Fixes
- `01beb01` the boot harness checks the framebuffer only after two consecutive identical screendumps.
- `2829140` kbd hot-swap waits until the running input driver has entered `recv` once (inv134 hang).
- `1a04c95` the boot harness does not count time the box itself was frozen as guest silence.
- `80641f6` the fail-fast stall checks skip a clock jump over 1 s (box suspended whole).
- `3b13416` bounds-bench-overhead takes the best of 21 interleaved runs.
- `a7f2084` AP start-up waits 1 s and parks an AP that misses it before the trampoline is unmapped.
- `27aed3d` multiboot2 framebuffer byte order (red and blue swapped on GRUB boots).
- `1b4a017` more than 4096 locals in one freestanding function is a diagnostic, not an internal index error.

### Ownership checker holes
- `44d594d` arrays and slices of own/ref/mut refused as struct fields (two owners from `q.a[0]`).
- `cd512f0` `addr()` of an own/ref/mut value is an unsafe operation.
- `357500e` hosted code refuses own/ref/mut in every type position, not only parameters.
- `817848d` arrays and slices of own/ref/mut refused in every position (globals, locals, parameters,
  `slice(p, n)`), not only struct fields.
- `66edf73` `addr()` of a place reached through a `ref[T]` is an unsafe operation.

### Test and debug infrastructure
- `4e8e48b` stall dumps record QEMU's threads and the box from the host side (tests/os/hostcap.sh).
- `e7bc71f` fail-fast lost-lock and stalled-tick checks print PANIC-STALL instead of hanging.
- `f421b86` tools/ostools, the OS-test toolchain preflight that reinstalls QEMU/GRUB/xorriso/OVMF.

## 0.18.0 (cut at 1fa2883)

### c2forge (C subset to Forge)
- `515ff04` file-scope variables with integer constant initializers, wrapped as C converts them.
- `6f20a1a` integer constant expressions folded for array sizes.
- `2f75b57` `++`/`--` inside expressions.
- `8099896` string literals and char array string initializers.
- `25c273a` fix: `/` and `%` in constant expressions truncate toward zero as in C.
- `e688155` integer global initializers may be constant expressions (shifts, bitwise ops, `sizeof`, C division).
- `ab1aa5a` 1-D integer brace lists at file scope; array sizes taken from the initializer.
- `a84048e` tentative definitions and extern redeclarations merge into one definition.
- `4b8dd49` float and double global initializers (scalars and 1-D brace lists).

All of them match gcc at O2 and O0 on their tests.

### Optimizer and bench (Phase 12.1, 12.4)
- `879f794` tools/bench.forge, the Phase 12.4 tracker (self-compile and bench-vs-native numbers, regression check).
- `67b7f8f` perf(compiler): reused name buffers; self-compile 2354 ms to 1560 ms.
- `ce066fa` step 1, opt-in `--fs-opt`: leaf-function scalars in caller-saved registers, push/pop peephole.
- `e22d2c1` `--fs-opt` divides by literal constants with multiply-and-shift (fsloop 297 ms to 184 ms).
- `79e8282` fix(bench): `bench check` takes each value as its best over the newest 3 records.
- `6e764dd` step 2: functions with calls promote slots into callee-saved registers.
- `8471ed7` step 3: the kernel is built with `--fs-opt` after a SysV audit of every asm routine
  (`smep_probe` fixed; kernel code 534,272 to 495,157 bytes).
- `dd5c0d3` step 3b: the UEFI loader (-8.7%) and kernel modules (-14%) are built with `--fs-opt`.
- `b6d5906` step 3c: the user programs are built with `--fs-opt` (code -4.2%, frame accesses -20%).
- `d0e42b9` f64/f32 globals and arrays take float or integer literals, stored as IEEE bits. Reseed.

### Networking (Phase 8)
- `c969e25` ICMP echo: e1000 and virtio-net ping the QEMU gateway after ARP and check the reply.
- `1fa2883` UDP echo on port 7 (IP and UDP checksums checked, ARP answered), tested through a QEMU hostfwd port.

## 0.17.4 (fixes)

- `4ecde04` fix(kernel): no `hlt` in the post-KERNEL-OK wait, so efi-loader-gpt cannot stall 60 s.
- `f5c66be` fix(build): ESP volume serial and ISO UUID pinned, so two clean builds match.
- `43b821c` fix(kernel): TSC-bound THRE wait in `serial_putc`, so a backed-up serial pipe cannot wedge the kernel.
- `4f84fac` fix(test): QEMU stdio drained before HMP hang dumps; the 60 s stall checked every loop iteration.
- `45fd6a5` fix(kernel): Linux `rt_sigreturn` leaves by iretq and restores rcx and r11, so a resumed fault
  keeps every register.
- `0bbe40c` docs(kernel): verification-scope appendix in kernel-core.md.
- `2aba6e2` chore(unsafe): tests/unsafe baseline ratcheted from 716 to the live 709.

## 0.17.3 (security: VT-d)

- `a1c4c5b` VT-d default deny, every DRHD programmed, and a 65,536-entry context-table audit.
- `643d72e` VT-d fault recording and requester-ID aliasing, tested with edu behind a PCIe-to-PCI bridge.
- `a4dbaa6` a written DMA policy for machines without a remapping unit; strict mode refuses drv 402.
- `3f64450` VT-d interrupt remapping with queued invalidation and source-validated IRTEs.
- `385bdaf` docs(plan): BUILD_PLAN no longer lists the seven closed DMA/IOMMU gaps as open.

## 0.17.2

- `bc37abd` fix(c2forge): static locals and same-name inner-block shadowing are rejected with clear errors.
- `877f206` feat(ffi): PyConfig/PyStatus/PyMethodDef layouts generated from the pinned CPython headers; a
  non-pinned or free-threaded libpython is refused.

## 0.17.1

Base: `5b8e7af`.
