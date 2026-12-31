# Pigment — native Incudela raster studio (milestone 1)

Pigment is an original Cuditor image editor, not a copy of Adobe Photoshop's
interface, assets, or implementation. It targets the same broad category of
layered raster editing. No Adobe executable was available or analyzed, and no
proprietary code was used.

## What is implemented

- Freestanding, bounds-checked Cuditor application; native ring-3 ELF, signed
  by the existing user-program builder, with only `gfx,fs` capabilities.
- 144 × 104 maximum document, at most four straight-alpha ARGB8 layers.
- Brush and hard eraser (radius 0–12), continuous interpolated strokes,
  contiguous exact-color four-connected flood fill, eight color swatches.
- Layer selection, addition, visibility, 8-bit opacity, normal/multiply/screen
  compositing, invert, grayscale and clear layer.
- One undo/redo transaction, including a complete stroke, layer edits,
  and New; a new edit invalidates redo.
- P6 PPM import (8-bit, bounded to the document size); P3 flattened export
  against white via the existing console/serial channel. Import validates the
  entire input before replacing the document; no native on-disk save yet.
- A compact original workspace with an authored demo landscape and transparent
  checkerboard. The application has no Linux compatibility or libc dependency.

The code is organized into `examples/user/pigment.cud` (entry and file import),
`pigment_core.cudi` (OS-independent raster engine), and `pigment_ui.cudi`
(workspace and gesture handling).

## Build and boot

Build on the same Linux x86-64 machine used for Incudela development:

```sh
./build.sh
sh examples/efi/build.sh
```

Both the Cuditor and reference shell user/EFI builders include Pigment at
`/EFI/Incudela/bin/pigment` and generate a correctly sealed app using the
build tree's signing key. Never distribute the private signing key.

For BIOS/QEMU, add the entire token `incudela.studio` to the multiboot2 kernel
command line. This explicitly selects Pigment instead of the normal desktop
smoke-test clients. For example, after the repository's usual OS harness has
built its virtual disk and bootable ISO tree:

```sh
bash tests/os/pigment.sh
```

That is an **automated regression**, not a long-running desktop launch. It
builds a temporary studio ISO, boots the VM, clicks the native canvas and
Quit, then checks the actual screendump for a painted pixel. For manual use,
copy `build/kernel/iso`, append `incudela.studio` to the multiboot2 line in
the copy's `boot/grub/grub.cfg`, rebuild with `grub-mkrescue`, and boot with
the same virtual ESP disk/device options as `tests/os/desktop.sh`, with a
visible QEMU display instead of `-display none`. The studio session remains
active for up to 15 minutes or until Quit (this is still the OS's boot-test
desktop, not a persistent login session).

To open a custom image at boot, put a valid P6 PPM named `pigment.ppm` in
`EFI/Incudela/docs` on the ESP before building the boot disk (for the OS test
harness, update its virtual disk image, not a physical drive). Add BOTH
`incudela.studio incudela.studio.import` to the kernel command line. The app
reads `/efi/incudela/docs/pigment.ppm`; an invalid/missing file retains the
demo and logs why. For a host conversion, resize the image to fit within
144 × 104 and export binary P6 with maximum sample 255.

### Controls

- Click/drag on the image; Brush / Erase / Fill select the tool.
- Click a swatch, R−/R+ to change radius, or L1–L4 to choose a layer.
- +Lay adds a layer; Eye toggles visibility; Mode cycles the blend mode;
  O−/O+ changes opacity by 32. The two right-hand gauges show radius and opacity.
- Inv / Gray / Clear edit the active layer. Undo / Redo swap one transaction.
- New creates a transparent image. Dump writes a P3 PPM to the console
  between `PIGMENT PPM BEGIN` and `PIGMENT PPM END`; capture the serial
  stream and extract those lines (without the markers) into a .ppm file.
  Console logging may interleave; this is a diagnostic export, not persistence.
- Quit ends the opt-in session. It cannot save unsaved work to disk.

## Native ABI extension (experimental)

All three new native syscall numbers are gated by `CAPB_GFX` just like
window open/fill/text. They also verify the window handle and owner:

| Native number | API | Behavior |
|---|---|---|
| 434 | `win_event(win)` | Nonblocking window-local pointer event. 0 empty; 1 press, 2 drag, 3 release, 4 cancel. x bits 8–23, y bits 24–39. Returns ENOSYS outside studio mode. |
| 435 | `win_present(win, finish)` | Schedule redraw on desktop thread. finish 0 redraw; 1 redraw and end studio session. Other finish values EINVAL. |
| 436 | `win_row(win, x, y, pixels)` | Copy a bounded 0xRRGGBB row into the owned canvas; reject invalid coords, lengths and user pointers before writing pixels. |

Input only comes from left presses inside the focused topmost app window
and captured drag/release, not global keyboard/mouse surveillance.
The 128-event FIFO drops the pending gesture on overflow and queues cancel.
The GUI and compositor serialize row/rectangle/text access to the canvas via
the existing WM lock. A whole frame is not yet an atomic buffer swap.
The current OS still supports only one native app window; this change does
not provide window lifecycle, scaling, file dialogs, keyboard events or
general native file creation. The existing `incudela.desktop` smoke-test
path is preserved.

## Reproducible verification

```sh
# Both freestanding engine and production UI tests under the two main codegens.
for src in pigment pigment_ui; do
  for flags in --fs-ssa -O0; do
    build/cudc tests/fs/$src.cud build/pg-test.s "$flags"
    build/fas -o build/pg-test.o build/pg-test.s
    build/fld -o build/pg-test build/pg-test.o
    build/pg-test
  done
done
sh tests/sysfuzz-gates/run.sh
```

32 engine checks and 13 actual UI-handler checks pass under both codegens.
The UI tests use the production draw/gesture functions, with an in-memory
canvas and stub text drawing rather than QEMU. The compiler bootstrap
fixpoint, seed identity and self-built assembler/linker passed. The
modified kernel compiled, assembled and linked; the native app compiled,
assembled, linked, and was sealed by the standard builder. The syscall gate
source test checks 32 undeclared-capability numbers, including all three
new calls. The kernel unsafe report stayed within the existing budget
(169 functions, 0 blocks, 659 ops, 7 top-level asm blocks); Pigment has
no new unsafe source operations (10 trusted ulib functions, 13 ops).
The app performs additional owner/bounds/pointer checks at native startup.

**Unverified:** QEMU/GRUB execution was unavailable in the implementation
environment. Run the existing OS regression and the separate
`tests/os/pigment.sh` before merging; confirm the desktop launches, input
routing works on SMP, the brush pixel matches and native startup security
checks pass. No full OS test suite or EFI image boot is claimed.

## REA evidence

Used [REA (Reverse Engineer Anything)](https://github.com/morluto/rea),
examining repository revision `ec47190da03da0f7022cb23c2f8bcf3c95c120a9`
and running its published CLI package `rea-agents@7.1.0` against the existing
native gfxapp and the new original executable. This was native artifact
inspection, not decompilation of Photoshop.

Reproduce from the repository root:

```sh
build/cudc examples/user/pigment.cud build/pigment.s --fs-ssa
build/fas -o build/pigment.o build/pigment.s
build/fld -o build/pigment.elf build/pigment.o
npx -y rea-agents@7.1.0 inspect-elf-dependencies "$PWD/build/pigment.elf" --json
npx -y rea-agents@7.1.0 inspect-binary-hardening "$PWD/build/pigment.elf" --json
npx -y rea-agents@7.1.0 inspect-artifact "$PWD/build/pigment.elf" --json
```

Observed unsealed artifact SHA-256:
`eff9e6709994f3890fdf99dfe872fa8c941a179cdf41135155637ac619820c3a`.
REA evidence IDs:

- ELF dependencies: `ev_80310646dd9e032a5bca047eb1da2d5d53a1ce167113a1308878702909fdf41f`.
  ELF64 x86-64; absent PT_INTERP/PT_DYNAMIC and empty DT_NEEDED list.
- Binary hardening: `ev_b0bf5b9b59f4b030539f9cedf177e77531657548efda5290fa5a21135846e550`.
  Non-executable stack, non-PIE ET_EXEC; no PT_GNU_RELRO; dynamic stack
  protector and fortify checks unknown. This is static evidence, not proof
  of runtime kernel W^X or security.
- Artifact: `ev_be6f85f3b14a345efb1df45c40f833f2f608b53b5792316c648cd02503788809`.
- Baseline gfxapp: `ev_3cedde47429610c5deb1d67222f06aa83a5d9e2fcf248db32cd7ea545512303e`;
  also static ELF, with absent interpreter and dynamic section. This confirms
  the choice of native freestanding linking.

The REA CLI is not part of the app's build dependencies; it is an optional
engineering verification utility.

## Next milestones

1. Land the QEMU evidence, then generalize native window lifecycle, focus,
   keyboard events, dirty rectangles and bulk buffer presentation.
2. Add a capability-scoped native file-create/rename/fsync API and durable
   atomic project saves. Establish a versioned layered document format.
3. Replace fixed-size raster arrays with bounded tiled allocation; add
   multi-step undo, selection and transforms, layer ordering, masks,
   clipboard and larger documents; establish memory and latency benchmarks.
4. Add tested PNG/JPEG/BMP import/export, color management and adjustable
   nondestructive filters. PSD interoperability is a later separately
   specified compatibility project, not a promise of exact Adobe behavior.
5. Improve brush engine, typography, vector tools and graphics acceleration,
   plus accessibility and full boot/hardware regression coverage.
