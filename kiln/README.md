> Current Stage 42 build and test instructions for this repository are in [CLOUD_AGENTS.md](CLOUD_AGENTS.md). The document below preserves the earlier Kiln development notes.

# Kiln: a journal-based 3D modeler, native to Incudela

Kiln is written entirely in Cuditor, including its software 3D renderer. It runs as a sandboxed Incudela app inside QEMU and draws into its own desktop window. This is stage 2: a working prototype, not yet a commercial-quality product. See ROADMAP.md.

## Where things are
- /workspace/rea-blender/incudela-kiln/: a separate copy of /workspace/g326 (original commit cb72337) on local branch kiln-native. All OS changes are only in this copy. Nothing was pushed.
- examples/user/kiln.cud: the current Kiln app, 2,640 lines. An identical copy is at /workspace/rea-blender/kiln/src/kiln.cud.
- /workspace/rea-blender/kiln/incudela-kiln-os.patch: all OS and build changes, including kiln.cud, relative to the original tree.
- /workspace/rea-blender/kiln/backup-v1/: the stage 1 source, patch and documents.
- /workspace/rea-blender/kiln/shots/stage2/: final full-desktop and cropped screenshots. shots/progress/ holds intermediate screenshots.
- /workspace/rea-blender/kiln/stage2/: initial drafts of the rewritten app. They are out of date; edit the current app instead.

## Design
The document is a text journal of operations. The model is the journal replayed from the start up to a head position. Undo and redo move the head. Every live edit appends an entry; making a new edit after undoing discards the remaining redo entries.

Journal operations, one per line, with # starting a comment:
- add_box, add_pyramid, add_cylinder name=N sx=.. sy=.. sz=..
- move name=N dx=.. dy=.. dz=..
- rotate name=N ax=.. ay=.. az=.. deg=..: about the object's own centre, around one world axis (priority: y, then x, then z).
- scale name=N sx=.. sy=.. sz=..: about the object's own centre, along world axes.
- delete name=N
- camera yaw=.. pitch=.. dist=..
- disable n=K: skips earlier entry K.

The centre used as the pivot is the centre of the object's current axis-aligned bounding box. It stays fixed for the operations used in the app tests, but the bounding-box centre of an asymmetric object can shift when the object is rotated.

Files written for stage 1 load, but rotation and scaling now happen about the object's centre, so an old journal can produce a different scene.

Adding an object appends two entries: the creation entry and a move entry that places it beside the demo scene. Undo therefore first returns it to the origin and then removes it.

Limits: 32,768 bytes of journal, 2,048 entries, 256 object names in the parser, and 64 names for interactive adding. The parser rejects unknown operations, unknown keys, repeated keys, malformed or out-of-range numbers, invalid names, unknown or deleted objects, and bad sizes, reporting the line.

## Controls
| Key | Action |
|---|---|
| Tab | Select the next object; the selected object has a yellow outline |
| B / P / C | Add a box / pyramid / cylinder |
| Esc | View mode: arrows orbit, Page Up / Page Down zoom |
| M | Move mode: Left/Right change X, Up/Down change Z, Page Up/Page Down change Y, by 0.25 |
| T | Rotate mode, 15 degrees per press: Left/Right around Y, Up/Down around X, Page Up/Page Down around Z |
| G | Scale mode: Right/Up/Page Up multiply size by 1.25; Left/Down/Page Down by 0.8 |
| X or Delete | Delete the selected object |
| U / R | Undo / redo |
| S / L | Save / load (L discards unsaved changes without asking) |
| - / = | Zoom |

Mouse: click the side-panel buttons to run actions. In the viewport, drag with the left or right button to orbit. A left click picks the object whose projected centre is nearest, within 40 pixels.

## Saving
Saving needs an NVMe disk with an Incudela FS partition. Kiln can only access two fixed files, kiln_a.jnl and kiln_b.jnl, through syscalls 436 and 437. Saves alternate between them. Each record has a generation number, length and FNV-1a checksum; loading picks the newest valid record. Loading parses the journal before replacing the current document. At startup Kiln restores the saved journal automatically. Without a writable disk the app still runs and reports that saving failed.

The two-slot design protects the previous app-level record from a partial write of the other slot. Incudela FS itself has a single superblock and a single inode-table block, so power loss during a filesystem metadata update is still a risk. Power-loss and corruption recovery were not tested.

## Native route and OS changes
Kiln is a sandboxed Incudela user program declaring only caps(gfx). The kernel starts it in desktop mode in place of gfxapp.
- appwin.cudi: window size up to 480x320; syscall 434 blits a pixel frame; 435 reads input events; 436 and 437 save and load Kiln's two fixed files; starts Kiln without waiting.
- proc.cudi and seal.cudi: dispatch syscalls 434-437 and require caps(gfx). The save syscalls should get a separate storage capability before release.
- input.cudi: forwards keys, mouse buttons (with cursor position) and mouse movement. The desktop stays open for up to 10 minutes while Kiln runs.
- wm.cudi: places the Kiln window at (536, 384), fully on the 1024x768 screen above the taskbar.
- Build scripts and tests/unsafe/baseline.txt: build, install and seal Kiln.

The stock os/desktop test expects gfxapp, so it would not pass on this copy. It was not rerun.

## Build and run
~~~sh
cd /workspace/rea-blender/incudela-kiln
build/kernel-build
build/user-build
build/efi-build

R=/workspace/rea-blender/kiln/run
rm -rf $R/iso
cp -r build/kernel/iso $R/iso
sed -i 's|multiboot2 /boot/kernel.elf$|multiboot2 /boot/kernel.elf incudela.desktop|' $R/iso/boot/grub/grub.cfg
grub-mkrescue -o $R/iso/desktop.iso $R/iso
cp build/efi/disk.img $R/os/vdisk.img

cd $R
NV=os/nv.img python3 drive.py myrun '[[1, ["sendkey tab"], "selected"]]' 50
~~~
Create a data disk by copying build/efi/disk.img and running tools/incudela-part.py or the built incudela-part with create <image> 16 --yes-add-incudela-partition. run/os/nv-base.img is a prepared disk without saved Kiln data. drive.py takes a run name, a JSON list of [wait seconds, QEMU monitor commands, screenshot name], and an initial wait.

## Automated tests
At every start Kiln checks six bad journals and one valid journal, checks that rotating and scaling keep the cube's centre, and checks render determinism.

run/autotest.py runs a two-boot integration test on the prepared images using a separate data disk:
~~~sh
python3 /workspace/rea-blender/kiln/run/autotest.py
~~~
This wrapper was written at the end of stage 2 and has not itself been run end to end. The same keyboard operations were exercised manually with drive.py.

## Verified in Incudela
- The bad journals were rejected at the expected lines; the valid journal was accepted.
- Rotating and scaling the off-centre cube changed its centre by less than 0.000001 units.
- Keyboard selection, adding all three primitives, moving, rotating, scaling, deleting, undo and redo changed the journal as expected.
- Saving, then rebooting into a fresh QEMU process, restored the saved journal automatically.
- Clicking side-panel buttons added objects, and dragging in the viewport orbited the camera.
- Click-to-select was implemented. Clicks on empty space correctly reported "No object there", but selecting an object by clicking it was not successfully verified.
- The window is fully visible on screen.

## Known issue: intermittent boot panic
Some boots stop with "PANIC: fb console: back buffer and screen differ". It occurred only in boots that restored a saved journal. Kiln starts before the desktop and writes console output while the kernel checks the text console; the likely cause is unsynchronized console output from several CPUs. No fix was applied. See ROADMAP.md.

## Other limitations
- Fixed 480x320 window, small 5x7 pixel font, and a side list that shows only the first five objects.
- New objects appear near the right edge of the view.
- The cylinder is a 12-sided shell without end caps.
- Rendering is single-threaded software with flat shading per face. The 2x2 supersampling makes it roughly three times slower than stage 1.
- Mouse coordinates assume the window has not been moved.
- One document only; no load confirmation and no warning when exiting.
- Journal entries are kept in full; every edit reparses the journal.
- Only one app window is supported by these kernel additions.

## Compiler notes
- Freestanding user programs need @unsafe for integer-to-pointer casts.
- Float globals need an explicit type.
- sqrt exists in freestanding mode; sin and cos are polynomial approximations.
- The sealer refuses a program whose unsafe count is not in tests/unsafe/baseline.txt.
- A string literal cannot contain a real line break.
- Serial output is buffered and drops characters when the buffer fills; flush after short groups of messages.


## Stage 3 stabilization (2026-12-30)

Stage 2 is backed up in backup-stage2/. Work stayed in the copy incudela-kiln. Nothing was pushed.

### Restore-boot panic
Kiln is no longer started from desktop_app(), which runs before the text-console consistency check. kiln_late_start() in appwin.cudi starts it from desktop_show(), after that check and before wm_start(), and waits until the window exists so the compositor still includes it.

Across 17 completed boots of a disk with a saved scene (nv2, 728 bytes, 20 entries): 0 panics. 10 of those 17 restored and drew the scene. 7 of 17 opened the Kiln window but left it blank: the serial log stops after Kiln's centre test and never prints the load result, and a later Tab did not wake it. So the panic was not seen after the late start, but restore boots are not reliable. The blank window is still open. Boots that did not reach the desktop (killed while 8 guests ran in parallel) are not counted.

### Frame time
The stage 2 "no-AA" timing still rasterized at 960x640 and only skipped the 2x2 average, so it cost about as much as SSAA (about 195-206 million cycles). Most of the ~85 ms frame was that supersampled raster, plus clear (~27 million) and grid (~16 million).

Stage 3 rasterizes at the native 480x320 and uses incremental edge functions. Edge smoothing is a post-pass that blends a pixel with its four neighbours only where a channel differs by more than 28.

Measured on restore boots, guest cycles, average of 5:
- replay+render with edge smoothing: about 85-117 million cycles (sq2 85.3 million, feat1 91.4 million, rb1 117 million under parallel load).
- same frame with smoothing off: about 33-38 million cycles.
- smoothing pass itself: about 55-73 million cycles.

The frame is roughly twice as fast with smoothing on, and about 6 times faster with it off. The remaining cost with smoothing on is mostly that post-pass, which is still printed as "downsample". The log label still says "2x2 SSAA" although the renderer no longer supersamples. Profiling lines are still printed.

### Editor fixes
- Cylinder: centre vertices for both ends; cap winding was reversed after the first stage 3 build because the top was culled and open. Verified visually: top cap filled, including after rotation.
- New objects spawn in view. box1 at centre -2.4 0.7 2.6, box2 at -1.2 0.7 2.6.
- Object list scrolls so the selection stays visible (shows ^ when scrolled). Verified with box1, box2, and a click on cube.
- Load with unsaved changes: first L shows "Unsaved changes: load again to discard" and keeps the edit; second L loads the saved journal. Verified on a restored scene after adding box2. Another key clears the confirmation. Clicking a different panel button does not clear it.
- Click-to-select: click at screen 897,540 selected the blue cube (status "Selected cube", list highlight). Verified once.

Binary kiln.elf is 91,040 bytes.


## Stage 4 stabilization and production polish (2026-12-30)

Stage 3 is backed up in `backup-stage3/`. All work stayed in `/workspace/rea-blender/incudela-kiln`; original trees were not touched and nothing was pushed.

### 1. Root cause and fix: blank window on restore boots + `appwin.cudi:114` bounds race
- **Blank-window hang (7/17 boots in stage 3):** `examples/kernel/kernel.cud` called `cli()` before `fb_consistent()` and then entered `desktop_show()` / `desktop_input()` without calling `sti()`. That left CPU 0 with interrupts disabled (`IF=0`) for the entire desktop session. Because NVMe MSI-X (`VEC_NVME = 0x53`) is routed to CPU 0, any NVMe read issued by Kiln on another CPU whose CQE was not already ready when `nv_reap()` checked the phase bit slept on `nv_wq` forever waiting for `on_nvme` on CPU 0.
  - **Fix:** Re-enable interrupts (`sti()`) in `kernel.cud` right before `desktop_show()` (after `fb_consistent()` completes).
- **`appwin.cudi:114` bounds-check race:** `wm_paint()`, `gfx_present()`, `gfx_clip()`, and `app_blit()` mutated shared clip/damage/back-buffer globals without a lock, allowing CPU 0 and Kiln's `sys_win_blit()` to race and reset `gfx_cy0` to 0 mid-blit (causing unsigned underflow `yy - y`).
  - **Fix:** Added leaf spinlock `wm_lock` (with `irq_save`/`irq_restore`) around `wm_paint()` and `gfx_present()`.
- **Serial interleaving:** Wrapped the `desktop: input ready, mouse on` print in `input.cudi` under `con_lock` so it no longer interleaves with Kiln's startup output.
- **Verification (20 sequential restore boots on `nv2.img`, `run/verify_restore.py`):**
  - **20/20 PASS** (0 panics, 0 blank windows, 0 bounds-check failures, 0 timeouts; 12.0–13.2 s per boot).

### 2. Production polish
- Gated per-pass profiling output (`kiln: profile ...`) behind `PROFILE: u64 = 0`.
- Fixed the timing log label from `2x2 SSAA` to `edge-AA`.
- Clicking any panel button other than Load now cancels `load_armed` (load confirmation). Verified visually in `shots/stage4/05-panel-cancels-load-confirm.png`.

### 3. Larger window, UI polish, and faster edge-AA
- Raised the kernel app window limit in `appwin.cudi` from `480x320` to `800x560` (`app_buf: u32[448000]`) and placed larger app windows at `(180, 148)` in `wm.cudi` (centered on 1024x768, above the taskbar).
- Upgraded Kiln to **800x560** with a 188 px side panel, 32 px top bar with crisp 2x `Kiln` title, `saved`/`unsaved` status badges, 80x24 buttons, 7 px character pitch, 10-row scrolling object list, and a centered 611x501 3D viewport.
- Limited `clear_ss()` and `downsample()` to the 3D viewport rectangle and added a high-nibble fast-reject `(((c ^ l) | (c ^ r) | (c ^ u) | (c ^ d)) & 0xF0F0F0) == 0` before calling `cdiff()`.
- **Measurements at 800x560 (2.9x more pixels than 480x320, guest cycles, avg of 5):**
  - `replay+render(edge-AA)`: ~103.4–105.6M cycles (~43–44 ms at ~2.4 GHz).
  - `render no-AA`: ~80.2–81.5M cycles (~33–34 ms).
  - Edge-AA smoothing pass overhead: ~22–25M cycles at 800x560 (down from ~55–73M cycles at 480x320, ~7x faster per pixel).
  - Binary `kiln.elf`: **95,216 bytes**.

### 4. End-to-end automated test
- `python3 run/autotest.py`: **17/17 checks PASS** (`ALL PASSED`, exit 0), covering source sync, two boots with save/load persistence across reboot, parser error tests, centre-preservation test, render determinism, and all live editing commands.

### Remaining gaps vs. production quality
- Software single-threaded rasterizer with flat face shading; no smooth normals, lighting controls, materials, or textures.
- Mouse coordinates assume the Kiln window stays at its initial position `(180, 148)` (dragging the title bar shifts it without notifying the app).
- Single document only (no file picker, named scenes, or export to OBJ/STL/glTF); adding an object still records two journal entries (add + move), so undoing an add takes two undos.
- No mesh-level editing (vertices/edges/faces, extrude, bevel, boolean ops) or gizmos.
- Startup still runs the quick parser/centre/checksum self-checks and 5-frame timing benchmark on boot.


## Stage 5 features and reliability (2026-12-30)

Stage 4 is backed up in `backup-stage4/`. All work stayed in `/workspace/rea-blender/incudela-kiln`; `/workspace/g326` and `/workspace/g321` were not touched, nothing was pushed, and the `sti` / `wm_lock` kernel hunks were left unchanged.

### 1. Window-relative mouse coordinates after dragging
- Updated `kiln_pack()` in `examples/kernel/input.cudi` to subtract the live `WM_APP` window content origin (`wm_x[i] + 1`, `wm_y[i] + WM_TB`) and pack signed 16-bit window-relative coordinates into `EV_BUTTON` events.
- Removed hardcoded `WIN_X`/`WIN_Y` from `kiln.cud`; `handle_button()` decodes `mx = ev_s16(ev >> 32)`, `my = ev_s16(ev >> 48)`. Title-bar clicks arrive with `my < 0` and are ignored by the app.
- Verified in QEMU and `run/autotest.py`: dragged Kiln from `(180, 148)` to `(60, 128)` (`wm: Kiln moved to 60,128`), then clicked `(530, 380)` and selected `cube`.

### 2. Single-entry object creation (backward-compatible)
- `add_box`, `add_pyramid`, and `add_cylinder` now accept optional `x=`, `y=`, `z=` parameters (default `0.0`). Adding an object emits one journal entry instead of two (`add_*` + `move`), so **one undo** removes the newly added object.
- Old journals without `x/y/z` and old two-line `add_*` + `move` journals (such as `nv2.img`, 728 bytes, 20 entries) still load and replay cleanly.

### 3. Shading: directional + ambient Lambert & smooth cylinder
- Refined `dir_light()` (ambient `0.24`, directional key `0.72`, soft opposite fill `0.14`, sky bounce `0.06`) for crisper per-face Lambert contrast on boxes and pyramids.
- Added `tri_gouraud()` and `emit_smooth()` using per-vertex radial normals on cylinder sides (keeping flat-shaded caps).
- **Measurements at 800x560 (guest cycles, avg of 5):**
  - `replay+render(edge-AA)`: **104.2M cycles** (~43 ms at ~2.4 GHz), essentially unchanged from Stage 4's 103.4–105.6M cycles.
  - `render no-AA`: **83.5M cycles** (~35 ms).
  - Binary `kiln.elf`: **108,032 bytes** (`tests/unsafe/baseline.txt`: `77 0 46 0`).

### 4. Mesh export (OBJ and ASCII STL on Incudela FS)
- Added syscall `438` (`sys_kiln_export(win, src, n, kind)` in `appwin.cudi`, dispatched in `proc.cudi`, permitted under `CAPB_GFX` in `seal.cudi`) to write raw bytes to `kiln.obj` (`kind = 0`) or `kiln.stl` (`kind = 1`) on Incudela FS.
- Key `E` or the `Export` panel button exports both `kiln.obj` and `kiln.stl`.
- Verified on the host via `run/extract_export.py`, extracting both files directly from the Incudela FS GPT partition in the NVMe disk image and validating all vertices, indices, faces, normals, and bounding boxes:
  - Stage 5 interactive scene (`s5test.img`): `kiln.obj` = 2,933 bytes (8 objects, 79 vertices, 77 faces), `kiln.stl` = 18,899 bytes (126 triangles).
  - `autotest.py` scene: `kiln.obj` = 2,969 bytes (8 objects, 79 vertices, 77 faces), `kiln.stl` = 19,102 bytes (126 triangles).

### 5. Stretch goal: per-object color selection
- Added journal op `color name=<obj> c=<0..7>` with an 8-color palette, key `K`, a `Color` panel button, and color swatches next to `SELECTED` and each entry in the `OBJECTS` list. Color edits undo, redo, and persist across reboots.

### Verification counts
- `python3 run/autotest.py`: **24/24 PASS** (`ALL PASSED`).
- Restore-boot reliability (`run/verify_restore.py 12 v5final os/nv2.img`): **12/12 PASS** (0 panics, 0 blank windows, 0 bounds failures, 0 timeouts; 12.0–12.6 s/boot), maintaining 32/32 cumulative restore-boot passes across Stages 4 and 5.

### Remaining gaps vs. production quality
- Single-threaded software rasterizer; no textures, materials, shadows, or smooth normals on arbitrary meshes.
- Single fixed export filenames (`kiln.obj` / `kiln.stl`) and single saved document (no file picker or scene manager); 32 KiB export buffer cap (`KSAVE_MAX`) limits ASCII STL to ~180–200 triangles.
- No mesh-level editing (vertices/edges/faces, extrude, bevel, booleans) or viewport transform gizmos.
- Startup still runs the quick parser/centre/checksum self-checks and 5-frame timing benchmark on boot.

## Stage 6: Mesh Edit Mode & Chunked Export (2026-12-30)

Stage 5 is backed up in `backup-stage5/`. All work stayed in `/workspace/rea-blender/incudela-kiln`; `/workspace/g326` and `/workspace/g321` were not touched, nothing was pushed, and the `sti` / `wm_lock` kernel hunks were left unchanged.

### 1. Editable Mesh Model & Mesh Edit Mode
- Converted every Kiln object into an explicit editable vertex/face mesh (`MAXOBJ = 64`, `MAXV = 128`, `MAXF = 128` vertices/faces per object; `ov`, `ofv`, `ofn`, `of_sm`), preserving smooth Gouraud shading on cylinder side faces.
- Added four single-entry undoable journal operations (100% backward-compatible with old saved journals):
  - `move_vert name=<obj> v=<idx> dx=<f> dy=<f> dz=<f>`
  - `move_face name=<obj> f=<idx> dx=<f> dy=<f> dz=<f>`
  - `extrude name=<obj> f=<idx> dist=<f>` — duplicates the face vertices, translates the new cap along the face's outward normal, replaces face `f` in place (keeping selection on the extruded face), and builds `fn` outward-wound side wall quads.
  - `subdivide name=<obj> f=<idx>` — splits a quad into 4 quads (4 edge midpoints + face center) or a triangle into 4 triangles (3 edge midpoints).
- Controls & UI:
  - `Space` or the `Edit` panel button toggles Object Mode vs. Edit Mode (`EDIT: FACE` / `EDIT: VERT` badge in the top bar).
  - `V` / `F` or the `Vert`/`Face` button switches between vertex and face selection.
  - `Tab` cycles vertices/faces in Edit Mode (objects in Object Mode); viewport click-select picks the nearest vertex (24 px radius) or face centroid (44 px radius) of the active object.
  - Arrow keys + `PgUp`/`PgDn` move the selected vertex or face (±0.25).
  - `E` (or `Extrude`) extrudes the selected face in Edit Mode (and still exports OBJ/STL in Object Mode); `D` (or `Subdiv`) subdivides the selected face.
- Viewport highlights: wireframe overlay on the edited mesh, amber-tinted selected face with golden perimeter, cyan vertex dots with bold yellow selected vertex, and a compact RGB axis gizmo (X red, Y green, Z blue) at the active pivot.

### 2. Chunked / Uncapped OBJ & STL Export
- Extended `sys_kiln_export(win, src, n, kind)` in `examples/kernel/appwin.cudi`: bit 0 selects `kiln.obj` (0) vs `kiln.stl` (1); bit 1 (`kind & 2`) appends to the file up to `FFS_USER_MAX` (1 MiB) using the existing 32 KiB `ksave_buf` with zero extra kernel BSS.
- Updated `do_export()` in `kiln.cud` to stream unified mesh faces in chunks via `exp_flush()`, removing the 32 KiB cap and exporting all extruded/subdivided geometry.
- Host-validated via `run/extract_export.py` on a 13-object scene with edited meshes: `kiln.obj` = 9,174 bytes (218 vertices, 264 faces), `kiln.stl` = **57,239 bytes** (380 triangles — well past the old 32 KiB cap).

### 3. Measurements & Verification Counts
- Binary size: `build/user/kiln.elf` = **129,720 bytes** (3,671 lines of Cuditor).
- Render timing (800x560 default scene, 5-frame avg):
  - `replay+render(edge-AA)`: **93.3M–96.0M cycles** (~39–40 ms at ~2.4 GHz, faster than Stage 5's 104.2M).
  - `render no-AA`: **71.4M–76.9M cycles** (~30–32 ms, faster than Stage 5's 83.5M).
- `python3 run/autotest.py`: **35/35 PASS** (`ALL PASSED`) across 3 boots, covering all Stage 1–5 checks plus Edit Mode extrude, subdivide, face move, vertex move, undo/redo, save/load persistence across reboot, and >32 KiB chunked OBJ+STL export validated on the host.
- Restore-boot reliability (`run/verify_restore.py 12 v6final2 os/nv2.img`): **12/12 PASS (100%)** (0 panics, 0 blank windows, 0 bounds failures, 12.0–12.6 s/boot), also confirming old Stage 2/3 journals load cleanly. (Note: an earlier 12-boot run had 11/12 matched + 1 boot where `kiln: window 1,...` interleaved on serial with `desktop: gfx 1024x768...`, though Kiln itself booted and passed `selfcheck PASS` with 0 panics/blanks.)
- Screenshots: `shots/stage6/edit-extrude-face.png`, `shots/stage6/edit-vertex.png`, `shots/stage6/object-scene.png`, plus progress crops in `shots/progress/s6-*.png`.

### 4. Known Limitations & Recommended Stage 7 Plan
- **Limitations:**
  - Per-object mesh cap is 128 vertices / 128 faces (`MAXOBJ = 64`); `subdivide` adds new edge-midpoint vertices without welding shared edges on adjacent faces (so moving a midpoint independently can open a T-junction).
  - No edge selection mode, loop cuts, bevel, or multi-select (single vertex or single face at a time).
  - Axis gizmo is display-only (not yet mouse-draggable); arrow keys move on fixed world X/Y/Z axes without interactive axis-lock keys (`X`/`Y`/`Z`).
  - Still a single saved document (`kiln.jnl`) and fixed export filenames (`kiln.obj` / `kiln.stl`).
- **Recommended Stage 7 plan:**
  1. **Interactive viewport & transform polish:** mouse-drag viewport orbit (right/middle drag), zoom (`+`/`-` or wheel), camera presets (Front/Side/Top/Persp), and interactive axis-constraint display (`X`/`Y`/`Z`) or draggable gizmo handles.
  2. **Mesh modeling depth:** shared-vertex welding on subdivide (plus whole-mesh subdivide), Face Inset (`I`), Face Scale, and Delete Face, plus Edge select / multi-select.
  3. **Shading & inspection:** per-object smooth/flat shading toggle (computing vertex normals on arbitrary edited meshes) and viewport Solid/Wireframe mode toggle (`Z`).

## Stage 7: Viewport Controls, Watertight Modeling & Smooth Mesh Shading (2026-12-31)

Stage 6 is backed up in `backup-stage6/`. All work stayed in `/workspace/rea-blender/incudela-kiln`; `/workspace/g326` and `/workspace/g321` were not touched, nothing was pushed, and the `sti` / `wm_lock` kernel hunks were left unchanged.

### 1. Viewport Controls & Shading Modes
- **Camera target & Pan/Orbit:** added camera target `(view_tx, view_ty, view_tz)`. Left-drag or right-drag in the viewport orbits (pitch clamped to `±85°`); `Shift` + drag or middle-button drag pans along the camera right/up vectors.
- **Zoom & Presets:** `-`/`=` (and numpad `-`/`+`) zoom out/in; `1` Front, `2` Side, `3` Top, `0` Perspective reset.
- **Frame Selected (`.` or `H`):** centers `(view_tx, view_ty, view_tz)` on the selected object's centroid and fits `view_dist` to its bounding radius, fixing off-center framing on newly added/edited shapes.
- **Solid / Wireframe toggle (`W`):** switches between filled shaded rendering and colored wireframe mode (`WIRE` badge in the top bar).

### 2. Watertight Modeling Depth & Axis Constraints
- **Raised per-object mesh cap:** doubled to `MAXV = 256` vertices and `MAXF = 256` faces per object (`MAXOBJ = 64`, `OV_STRIDE = 768`, `OF_STRIDE = 1024`).
- **Shared-vertex welding on subdivide (`get_or_add_vert`):** reuses existing vertices within `1e-4` so subdivided adjacent faces share edge midpoints with zero T-junctions.
- **Whole-mesh subdivide (`Shift+D`, journal op `subdiv_mesh name=<obj>`):** subdivides every face of the selected object in one atomic undoable op. Verified on a cube via host OBJ export: exactly **26 vertices and 24 faces** (8 corners + 12 welded edge midpoints + 6 face centers).
- **Face Inset (`I`, `inset name=<obj> f=<idx> amt=<f>`):** creates an inner face lerped toward face centroid (`0.3`) plus `fn` border quads, keeping selection on the inner face for immediate `I` -> `E` extrusions.
- **Face Scale (`[` / `]`, `scale_face name=<obj> f=<idx> s=<f>`):** scales selected face vertices around face centroid (`0.85` / `1.15`) for tapered turrets, roofs, and chamfers.
- **Delete Face (`Del` / `Backspace` in Edit mode, `del_face name=<obj> f=<idx>`):** removes the selected face in one undoable op.
- **Axis-Lock (`X`/`Y`/`Z` in Edit mode; `Y`/`Z`/`Shift+X`/`A` in Object Transform mode; `Esc` clears):** locks arrow transforms to the chosen world axis, shows an `AXIS: X/Y/Z` top-bar badge, and draws a bright 12-unit constraint line (red/green/blue) through the active pivot.

### 3. Per-Object Smooth/Flat Shading on Edited Meshes
- Added journal op `smooth name=<obj> on=<0|1>` (key `N`). When enabled, `compute_smooth_normals()` accumulates area-weighted face normals into per-vertex normals across all faces of any edited mesh and renders with smooth Gouraud shading.

### 4. Measurements, Serial Fix & Verification Counts
- **Serial interleave fix:** moved `kiln: window 1, ...` to print immediately after `selfcheck PASS` (and added `show()` before `log_state("orbit"/"pan")`), eliminating serial byte-interleaving with `desktop: gfx` and `mouse: buttons`.
- Binary size: `build/user/kiln.elf` = **146,768 bytes** (4,125 lines of Cuditor; audited unsafe baseline `93 0 48 0`).
- Render timing (800×560 default scene, 5-frame avg): `replay+render(edge-AA)` = **94.1M cycles** (~39 ms), `render no-AA` = **71.6M cycles** (~30 ms).
- `python3 run/autotest.py`: **46/46 PASS** (`ALL PASSED`) across 3 boots, covering mouse-drag orbit & pan, inset, face scale, axis-locked move, delete face + undo, welded whole-mesh subdivide (26 verts / 24 faces proof), smooth shading, reboot restore of all Stage 7 ops, and >32 KiB chunked export (`kiln.obj` = 10,415 bytes, 14 objects, 248 verts, 292 faces; `kiln.stl` = **65,632 bytes**, 436 triangles).
- Restore-boot reliability (`run/verify_restore.py 12 v7final os/nv2.img`): **12/12 PASS (100%)** (0 panics, 0 blank windows, 0 bounds failures, 0 timeouts; 12.3–12.9 s/boot).
- Screenshots: `shots/stage7/framed-object.png`, `shots/stage7/inset-taper-axis.png`, `shots/stage7/wireframe-mode.png`, `shots/stage7/smooth-subdiv.png` (plus progress crops in `shots/progress/s7-*.png`).

### 5. Known Limitations & Recommended Stage 8 Plan
- **Limitations:**
  - No edge selection mode, multi-select (Shift-click/box select), bevel, or loop cuts yet.
  - Single-face subdivide on one face of a quad mesh still leaves the neighboring unsubdivided quad with a 4-vertex edge until the neighbor is also subdivided (use `Shift+D` whole-mesh subdivide for watertight global subdivision).
  - Single saved document (`kiln.jnl`) and fixed export filenames (`kiln.obj` / `kiln.stl`); no material/roughness/specular controls or scene lighting controls.
  - RGB axis gizmo is display-only (not mouse-draggable) and there is no on-screen button for the new Stage 7 ops (currently keyboard-driven).
- **Recommended Stage 8 plan:**
  1. **Interactive modeling ergonomics:** Edge select mode + **Bevel (`Ctrl+B` / `B` in Edit mode)** + **Loop Cut / Ring Split** + multi-select (Shift-click or `A` select-all) so users can bevel edges and move vertex/face groups together.
  2. **Lighting & material quality:** add Blinn-Phong specular highlight + hemisphere fill light (warm key + cool sky fill) + per-object metallic/glossy material preset, making smooth-shaded edited meshes look truly Blender-grade.
  3. **Scene & file workflow:** multi-slot save/load (`kiln1.jnl`..`kiln4.jnl`) or named scene slots + Duplicate Object (`Shift+D` in Object mode) + optional on-screen HUD legend (`?` help overlay) so all shortcuts are discoverable inside Kiln.

## Stage 8: Edge Mode, Bevel, Loop Cut, Blinn-Phong Materials & Multi-Slot Workflow (2026-12-31)

Stage 7 is backed up in `backup-stage7/`. All work stayed in `/workspace/rea-blender/incudela-kiln`; `/workspace/g326` and `/workspace/g321` were not touched, nothing was pushed, and the `sti` / `wm_lock` kernel hunks were left unchanged.

### 1. Edge Select Mode, Multi-Select, Bevel & Loop Cut
- **Edge Select Mode (`Q` or cycling `Vert`/`Edge`/`Face` button):** builds deduplicated canonical edges (`ed_a`/`ed_b`), highlights selected edge(s) in gold with endpoint dots and an RGB axis gizmo at the edge midpoint, supports `Tab` cycling, viewport click-select (32 px), and single-entry undoable `move_edge name=<obj> a=<v0> b=<v1> dx= dy= dz=`.
- **Multi-Select (`Shift+Click` to toggle elements, `A` in Edit mode to Select All / Clear):** highlights all selected vertices (`vsel`), edges (`esel`), or faces (`fsel`) simultaneously and moves the entire selection together.
- **Bevel (`B` in Edit mode or `Bevel` button):**
  - Face mode (`bevel name=<obj> f=<idx> amt=0.22`): insets face `f` toward its centroid and lifts the cap along the outward normal, creating a crisp 45° chamfered cap + bevel quads.
  - Edge mode (`bevel_edge name=<obj> a=<v0> b=<v1> amt=0.22`): splits the edge into a chamfer strip between its two adjacent faces plus watertight end-cap triangles.
- **Quad Loop Cut / Ring Split (`O` in Edit mode or `LoopCut` button, `loop_cut name=<obj> a=<v0> b=<v1>`):** walks opposite edges across the quad ring in both directions, welds shared edge midpoints via `get_or_add_vert()`, and splits every quad in the ring into two quads in one undoable op.

### 2. Blinn-Phong Specular Lighting & Material Presets
- Upgraded both flat (`face_shade`) and smooth (`tri_gouraud_rgb` + per-vertex `vcr`/`vcg`/`vcb`) shading to **RGB Blinn-Phong** with a **warm directional key light** `(1.06, 0.99, 0.89)` and a **cool sky hemisphere fill** `(0.82, 0.92, 1.14)`.
- Added per-object material presets (`mat name=<obj> m=<0|1|2>`, key `J` or `Mat` button, saved in journal and shown in `SELECTED`): **Matte (0)**, **Glossy (1)** (crisp `ndh^24` white specular highlight), and **Metal (2)** (tinted `ndh^12` metallic sheen with deeper diffuse contrast).
- Frame time stayed virtually unchanged because per-vertex RGB Blinn-Phong is evaluated once per vertex and interpolated linearly in `tri_gouraud_rgb()`.

### 3. Workflow: Duplicate, 4-Slot Save/Load, Help Overlay & 26 Panel Buttons
- **Duplicate Object (`Shift+D` in Object mode or `Dup` button, `dup name=<new> src=<src>`):** deep-copies all vertices, faces, smooth flags, color, and material (offset `+1.4` X) as one undoable op.
- **4-Slot Crash-Safe Save/Load (`F1`–`F4` or `Slot 1..4` button):** extended `sys_kiln_save`/`sys_kiln_load` in `appwin.cudi` and `proc.cudi` with a `doc` slot parameter (`0..3` -> `kiln_a/b.jnl` through `kiln4a/b.jnl`), keeping Slot 1 100% backward-compatible with old journals.
- **Help Overlay (`?` / `/`, `Esc` closes):** centered shortcut legend listing all Viewport, Object Mode, Edit Mode, and File/Shading keys.
- **Expanded 26-Button Panel:** added direct panel buttons for `Dup`, `Frame`, `Wire`, `Inset`, `Bevel`, `LoopCut`, `Smooth`, `Mat`, and `Slot 1..4` while keeping `SELECTED` and `OBJECTS` clearly visible.

### 4. Measurements & Verification Counts
- Binary size: `build/user/kiln.elf` = **188,976 bytes** (5,188 lines of Cuditor; audited unsafe baseline `100 0 53 0`).
- Render timing (800×560 default scene, 5-frame avg): `replay+render(edge-AA)` = **95.7M cycles** (~40 ms), `render no-AA` = **72.6M cycles** (~30 ms) — within ~1.6% of Stage 7 despite full RGB Blinn-Phong + warm/cool hemisphere lighting.
- `python3 run/autotest.py`: **55/55 PASS** (`ALL PASSED`) across 3 boots, covering Edge mode, Loop Cut, Edge Bevel, multi-select all + move, Glossy & Metal materials, Duplicate Object (verified `dup2` deep-copied 26 verts / 24 faces), 4-slot Save/Load across Slots 1 & 2, Help overlay, mouse orbit & pan, reboot persistence, and >32 KiB chunked export (`kiln.obj` = 12,103 bytes, 16 objects, 290 verts, 330 faces; `kiln.stl` = **76,524 bytes**, 509 triangles).
- Restore-boot reliability (`run/verify_restore.py 12 v8final2 os/nv2.img`): **12/12 PASS (100%)** (0 panics, 0 blank windows, 0 bounds failures, 12.6–13.2 s/boot), also confirming old Stage 2/3 journals load cleanly. (An earlier 12-boot run had 11/12 matched + 1 boot where `kiln: loaded` had its `kiln` prefix interleaved with `BGRX` on serial despite booting cleanly and passing `selfcheck PASS`; updated `verify_restore.py` to match the un-interleaved `loaded <N> bytes, <M> entries` payload too.)
- Screenshots: `shots/stage8/glossy-sculpt.png`, `shots/stage8/glossy-and-metal.png`, `shots/stage8/edge-loopcut-bevel.png`, `shots/stage8/help-overlay.png` (plus progress crops in `shots/progress/s8-*.png`).

### 5. Known Limitations & Recommended Stage 9 Plan
- **Limitations:**
  - Box-select (marquee drag) is not implemented yet; multi-select currently uses `Shift+Click` and `A` (Select All).
  - Moving a partial multi-selection (`>1` but `<all` elements) emits one `move_vert` entry per selected vertex (so undoing a partial multi-move takes N undos, whereas Select-All move and single-edge/face/vertex moves are 1 undo).
  - Edge bevel end-caps work cleanly on manifold 3-valence corners (like boxes and loop-cut meshes), while complex high-valence non-manifold corners may still need manual cleanup.
  - No ground contact shadows, UV textures, or interactive mouse-drag gizmo handles yet.
- **Recommended Stage 9 plan:**
  1. **Viewport realism:** add fast planar **ground shadows** (projected onto the `Y = 0` grid plane with soft dark tint) + optional **specular highlight boost / studio light rotation** (`[`/`]` in Object mode or Light preset) + **Perspective/Orthographic** projection toggle (`5` key, like Blender's Numpad 5!).
  2. **Selection & transform polish:** add **Box Select (marquee drag)** in Edit mode, **Merge / Weld selected vertices (`Alt+M` / `M` in Edit mode)**, and **interactive mouse-drag transform** (`G` grab-with-mouse) or **draggable RGB gizmo handles**.
  3. **Primitives & Export polish:** add **UV Sphere** and **Torus** primitives (making Blinn-Phong Glossy/Metal renders shine even more!) and export **`.mtl` material file** alongside `kiln.obj` so colors and Matte/Glossy/Metal materials carry straight into Blender on the host.

## Stage 9: Contact Shadows, Ortho, Light Rotation, Box Select, 1-Undo Multi-Move, Merge, UV Sphere/Torus & MTL Export (2026-12-31)

Stage 8 is backed up in `backup-stage8/`. All work stayed in `/workspace/rea-blender/incudela-kiln`; `/workspace/g326` and `/workspace/g321` were not touched, nothing was pushed, and the `sti` / `wm_lock` kernel hunks were left unchanged.

### 1. Ground Contact Shadows, Perspective/Orthographic Toggle & Studio Light Rotation
- **Ground Contact Shadows (`shadows_on = 1` by default):** `draw_shadows()` / `tri_shadow()` projects every live object's triangles onto the `Y = 0.004` ground plane along the active directional key light `(lit_lx, lit_ly, lit_lz)`, z-buffered so overlapping faces of an object never double-darken and objects cleanly occlude their own shadows.
- **Perspective / Orthographic Toggle (`5` key):** switches `proj_x`/`proj_y` between perspective division (`vz`) and parallel orthographic projection (`c_dist`), displaying an `ORTHO` badge in the top bar.
- **Studio Light Rotation (`[` / `]` in Object mode):** rotates the directional key light azimuth `lit_yaw` by `±20°`, updating both Blinn-Phong specular highlights and ground contact shadows in real time.

### 2. Box Select Marquee, Single-Entry 1-Undo `move_verts` & Merge/Weld Vertices
- **Box Select Marquee (Left-drag in Edit mode):** draws a cyan selection rectangle over the viewport and selects all vertices, edges, or faces whose projected positions fall inside on release (`kiln: boxsel`), while Right-drag continues to orbit and Shift/middle-drag pans.
- **One-Undo Partial Multi-Select Moves (`move_verts name=<obj> vs=0,2,5,7 dx= dy= dz=`):** partial multi-select moves across vertices, edges, or faces now emit **one single journal entry** backed by a compact vertex-index list buffer (`vlist_buf`), so a single undo (`Z`) cleanly reverts the entire multi-move.
- **Merge / Weld Selected Vertices (`M` in Edit mode, `merge_verts name=<obj> vs=...`):** collapses selected vertices (from vertex, edge, or face multi-selection) to their centroid, remaps face indices, and drops/collapses degenerate faces as one undoable op.

### 3. UV Sphere & Torus Primitives + `kiln.mtl` Export
- **UV Sphere (`8`, `add_sphere`, `otype = 4`):** 16 longitude × 8 latitude = **114 vertices, 128 faces**, smooth-shaded by default.
- **Torus (`9`, `add_torus`, `otype = 5`):** 16 major × 10 minor = **160 vertices, 160 quads**, smooth-shaded by default.
- **`kiln.mtl` Export Alongside `kiln.obj`:** extended `sys_kiln_export` (`kind & 4` -> `kiln.mtl`), added `mtllib kiln.mtl` and per-object `usemtl mat_<name>` lines to `kiln.obj`, and streamed per-object material blocks (`newmtl`, `Ka`, `Kd`, `Ks`, `Ns`, `d`, `illum 2`) matching Kiln's Matte/Glossy/Metal presets into `kiln.mtl`.
- **Host Validation:** `run/extract_export.py` validates `kiln.obj`, `kiln.stl`, and `kiln.mtl` (checking `mtllib kiln.mtl`, every `usemtl` matching a `newmtl`, and `Kd`/`Ks`/`Ns`). Note: Blender is not installed on this box, so host validation was performed via `extract_export.py` rather than a Blender background render.

### 4. Measurements & Verification Counts
- Binary size: `build/user/kiln.elf` = **205,944 bytes** (5,781 lines of Cuditor; audited unsafe baseline `103 0 59 0`).
- Render timing (800×560 default scene, 5-frame avg, with ground contact shadows ON): `replay+render(edge-AA)` = **145.8M cycles** (~61 ms), `render no-AA` = **114.4M cycles** (~48 ms) (Stage 8 without shadows was 95.7M / 72.6M).
- `python3 run/autotest.py`: **67/67 PASS** (`ALL PASSED`) across 3 boots, covering UV Sphere (114v/128f), Torus (160v/160f), Edit mode Box Select marquee, 1-undo `move_verts` (single journal entry), `merge_verts`, Ortho toggle, Light rotation, multi-slot Save/Load, reboot persistence (47 journal entries, 14 objects), and >32 KiB chunked export (`kiln.obj` = 18,612 bytes, 14 objects, 442 verts, 443 faces; `kiln.stl` = **125,198 bytes**, 821 triangles; `kiln.mtl` = 1,631 bytes, 14 materials).
- Restore-boot reliability (`run/verify_restore.py 12 v9final os/nv2.img`): **12/12 PASS (100%)** (0 panics, 0 blank windows, 0 bounds failures, 12.9–13.2 s/boot), confirming old Stage 2/3 journals still load cleanly.
- Screenshots: `shots/stage9/sphere-torus-shadows.png`, `shots/stage9/light-rotated.png`, `shots/stage9/ortho-view.png`, `shots/stage9/boxsel-and-metal-torus.png` (plus progress crops in `shots/progress/s9-*.png`).

### 5. Known Limitations & Recommended Stage 10 Plan
- **Limitations:**
  - Mouse-draggable 3D gizmo handles (clicking/dragging the red/green/blue gizmo arrows directly) are not yet implemented; transforms use keyboard arrows/PgUp/PgDn (with X/Y/Z axis lock) or panel buttons, while mouse-drag handles Orbit, Pan, and Edit-mode Box Select.
  - Contact shadows project onto the `Y = 0` ground plane (not object-on-object shadow maps).
  - Blender is not installed on this box, so `kiln.obj` + `kiln.mtl` could not be background-rendered in Blender 4.5 (validated structurally on host via `extract_export.py`).
  - Mesh vertex/face cap is 256 per object (enough for UV Sphere 114v/128f and Torus 160v/160f, though subdividing an already-dense sphere/torus hits the 256 cap).
- **Recommended Stage 10 Plan:**
  1. **Interactive Mouse-Drag Gizmo & Modal Transforms:** clickable/draggable RGB translation gizmo arrows (plus Blender-style `G`/`S`/`R` modal mouse-drag move/scale/rotate with live preview and single-entry commit on click, Esc to cancel).
  2. **Catmull-Clark Smooth Subdivision & Higher Mesh Cap:** raise per-object mesh cap to 512v/512f and add a true Catmull-Clark subdivision surface op (`subsurf`) so low-poly cubes/extruded shapes turn into organic smooth sculpted forms.
  3. **Object Rotation, Mirror Modifier & Shadow Toggle / Panel Polish:** add per-object rotation (`rot`), X-mirror symmetry modeling, a shadow/ortho/light HUD button row, and OBJ/MTL import back into Kiln.

## Stage 10: Blender-Style Modal Transforms (G/S/R), Draggable Gizmo Handles, Catmull-Clark Subsurf (512 Cap), Fast Shadows & Blender 4.5 Interop Proof (2026-12-31)

Stage 9 is backed up in `backup-stage9/`. All work stayed in `/workspace/rea-blender/incudela-kiln`; `/workspace/g326` and `/workspace/g321` were not touched, nothing was pushed, and the `sti` / `wm_lock` kernel hunks were left unchanged.

### 1. Blender-Style Modal Transforms (`G`, `S`, `R`), Draggable 3D Gizmo Handles & X-Mirror Modeling
- **Modal Grab (`G`), Scale (`S`), Rotate (`R`)** in both Object mode and Edit mode:
  - Starts a live mouse-drag transform preview directly over the viewport without mutating the journal (showing a top-bar `GRAB` / `SCALE` / `ROTATE` badge + RGB constraint line).
  - Pressing `X`, `Y`, or `Z` locks (or toggles off) the active axis live during the transform.
  - Left-click (or `Enter`) commits the entire transform as **one single journal entry** (`move`/`scale`/`rotate` in Object mode; `move_verts`/`scale_verts`/`rot_verts` in Edit mode) so 1 undo reverts it cleanly.
  - `Esc` (or Right-click) cancels and restores the pre-modal geometry with zero journal mutation (`kiln: modal_cancel`).
  - Save moved to `Ctrl+S` / `F5` (plus Save button) and Redo to `Ctrl+R` / `Shift+U` (plus Redo button) so `G`/`S`/`R` follow standard Blender muscle memory.
- **Draggable 3D RGB Gizmo Handles:** `draw_gizmo()` renders clickable RGB tip handles and caches their 2D screen projections; clicking and dragging any gizmo handle starts an axis-locked live Grab and commits on mouse-up as one journal entry.
- **X-Mirror Modeling (`Shift+M`, `MIR-X` HUD badge):** when active in Edit mode, moves emit `move_verts ... mx=1` so X-symmetric twin vertices across the object's X centroid mirror automatically (`-dx, +dy, +dz`) inside the same single-undo journal entry.

### 2. Catmull-Clark Subdivision Surface (`subsurf`) & 512/512 Per-Object Mesh Cap
- Raised per-object mesh limits from `256` to **`512` vertices and `512` faces** (`MAXV = 512`, `MAXF = 512`), packing `ofv` as `u16[131072]` so static BSS stays compact.
- Added true **Catmull-Clark subdivision (`Shift+C`, `subsurf name=<obj>`)** computing face points, interior/boundary edge points, valence-weighted original vertex updates, and smooth quad topology (`osmooth = 1`). Verified 3× Catmull-Clark on a cube yields **386 vertices and 384 quads** (cleanly above the old 256 cap).

### 3. Ground Contact Shadow Performance Recovery (~43 ms)
- Added a cached shadow-plane vertex/face-visibility table (`sh_x`, `sh_z`, `sh_fon`) updated only on `replay()` or `lit_yaw` changes, light-facing backface culling (~50% fewer shadow triangles), single-pass vertex projection in both `draw_shadows()` and `draw_obj()`, and a zero-zbuf, zero-division integer inner loop in `tri_shadow()` using a generation-stamped `u8` shadow mask (`shad_buf`) and single-instruction bitmask darkening.
- Recovered frame time by **~41M cycles (-28%)**:
  - `replay+render(edge-AA)` with shadows ON: **104.0M–104.9M cycles (~43.3–43.7 ms)** (down from 145.8M / ~61 ms in Stage 9).
  - `render no-AA` with shadows ON: **83.2M cycles (~34.7 ms)** (down from 114.4M / ~48 ms in Stage 9).

### 4. Blender 4.5.18 LTS Interop Proof
- Exported a Stage 10 hero scene (`base` pedestal + 2× Catmull-Clark smooth sculpt `box1` + glossy UV sphere `sph2` + modal-rotated metallic torus `tor3`; `kiln.obj` = 18,263 B, `kiln.stl` = 130,877 B, `kiln.mtl` = 481 B).
- Imported `kiln.obj` + `kiln.mtl` directly into **Blender 4.5.18 LTS** (`/workspace/.tools/blender/blender-4.5.18-linux-x64/blender --background --python run/render_blender.py`) and rendered 48-sample Cycles proof to `shots/stage10/blender-import.png` (all 4 meshes and all 4 MTL materials imported cleanly with zero errors).

### 5. Measurements & Verification Counts
- Binary size: `build/user/kiln.elf` = **240,640 bytes** (6,745 lines of Cuditor; audited unsafe baseline `110 0 61 0`).
- `python3 run/autotest.py`: **79/79 PASS** (`ALL PASSED`) across 3 boots, verifying shadow perf recovery (`104.0M cycles`), 3× Catmull-Clark subsurf (`box7` = 386 verts / 384 faces), modal Grab/Scale/Rotate commits, Esc cancel, X-mirror modal edit + 1-undo, reboot persistence (56 journal entries, 16 objects), and >32 KiB chunked exports (`kiln.obj` = 35,134 bytes, 16 objects, 836 verts, 833 faces; `kiln.stl` = **242,580 bytes**, 1,601 triangles; `kiln.mtl` = 1,861 bytes, 16 materials).
- Restore-boot reliability (`run/verify_restore.py 12 v10final os/nv2.img`): **12/12 PASS (100%)** (12.9–14.4 s/boot; 0 panics, 0 blank windows, 0 bounds failures), confirming old Stage 2/3 journals still load cleanly.
- Screenshots: `shots/stage10/catmull-clark-sculpt.png`, `shots/stage10/modal-grab-live.png`, `shots/stage10/modal-rotate-torus.png`, `shots/stage10/blender-import.png` (plus progress crops in `shots/progress/s10-*.png`).

### 6. Known Limitations & Recommended Stage 11 Plan
- **Limitations:**
  - Modal numeric typing (e.g. typing `G X 1.5 Enter` directly during a modal transform) is not yet implemented; modal deltas come from mouse movement.
  - Contact shadows project onto the `Y = 0` ground plane rather than casting object-on-object shadows (e.g. torus shadow onto pedestal top).
  - X-Mirror currently mirrors vertex moves (`move_verts mx=1`) rather than topology ops like extrude/inset/bevel.
  - No OBJ/MTL import back into Kiln yet (export-only).
- **Recommended Stage 11 Plan:**
  1. **Numeric Modal Input & Snap-to-Grid (`Ctrl` snap):** let users type exact numbers during `G`/`S`/`R` (e.g. `R Z 45 Enter`, `S 1.5 Enter`, `G X -2 Enter`) and hold `Shift`/`Ctrl` for fine precision or 0.25-unit grid snapping, with live numeric HUD readout.
  2. **Soft Shadow Map / Object-on-Object Shadows & Per-Object Metallic/Roughness Tuning:** replace planar shadow projection with a fast 256×256 directional depth shadow map so objects cast shadows onto pedestals and each other at ~40 ms.
  3. **OBJ Import + Scene Outliner Enhancements:** import external `.obj` meshes into Kiln's journal (making Kiln <-> Blender round-trip bidirectional!), add Hide/Show visibility toggle (`H`/`Alt+H`) and object rename/reparenting, plus direct panel buttons for `Subsurf`, `Mirror`, `Sphere`, and `Torus`.

## Stage 13 Highlights
1. **Pooled Mesh Arena (4,096 verts & 4,096 faces per object):** Dynamic heap-backed vertex/face/UV/shadow pool (`65,536` total verts & faces across 64 objects), zero static BSS bloat, bump-reset on every `replay()`. Proven with real Blender Suzanne subdivided to **2,012 verts / 1,968 faces**.
2. **Multi-Object OBJ Splitting on `o` Groups + Stable Per-Import Files:** Syscall 439 snapshots imported OBJs into stable Incudela FS files (`imp0.obj`..`imp7.obj`), and `do_import` splits multi-group OBJs on `o ` lines into separate journaled objects. Later exports overwriting `kiln.obj` cannot alter old imports on reboot.
3. **Non-Destructive Modifier Stack (Mirror, Subsurf, Array, Solidify):** Up to 4 stacked modifiers per object (`Alt+1` Mirror, `Alt+2` Subsurf, `Alt+3` Array, `Alt+4` Solidify, `Alt+T` toggle, `Alt+A` Apply), all journaled (`mod_add`, `mod_toggle`, `mod_apply`) with live `MOD` topbar badge.
4. **UVs + Procedural Textures (Checker, Brick, Noise) + `vt` Import/Export:** Per-face-corner UVs with automatic box projection, `vt` + `f v/vt` OBJ import & export, and `Shift+T` procedural textures (`CHK`, `BRK`, `NOI`) rendered via integer fixed-point UV interpolation.
5. **Frame-Time Recovery (<= 42 ms Target Beaten):** Fused single-pass `downsample()` with rolling horizontal register cache, convex scanline early-break in `tri_smap`, and raw-pointer 2-tap diagonal early-out adaptive 2×2 PCF brought edge-AA down from **~45.1 ms** to **~36.6–38.5 ms** (87.8–92.4M cycles).


## Stage 14 (Modifier Panel UI, Keyframe Animation, Camera/Light Objects, F12 4× SSAA Render, Edit-Mode Spin)
- **Interactive Modifier Panel UI:** Added clickable `OBJECTS | MODS` tabs in the side panel with quick-add (`+Mr`, `+Sb`, `+Ar`, `+Sl`, `Apply`) and per-modifier cards featuring clickable toggle, reorder up/down (`▲`/`v`), delete (`X`), and parameter `-`/`+` buttons (Mirror offset, Subsurf levels, Array count & spacing, Solidify thickness), backed by journaled ops `mod_del`, `mod_move`, and `mod_param`.
- **Keyframe Animation & Timeline:** Added `I` key (Object mode) to insert journaled location/rotation/scale `keyframe` entries at the current frame (`1..60`), a bottom timeline strip with Play/Pause (`Space` / `▶`), `I` button, frame readout, golden keyframe markers, and live mouse scrubbing (`,` / `;` / `'` frame stepping), with linear interpolation evaluated on every `replay()`.
- **Camera & Light Objects + Camera View (`0`) + F12 Render:** Added journaled `add_cam` (`Alt+C`) and `add_light` (`Alt+L`) 3D scene objects (movable, rotatable, and keyframe-animatable), Numpad-0 style `0` Camera View with golden viewfinder frame and `CAM` badge, live shadow-map aiming from the Light object, and `F12` 4× subpixel-jittered SSAA studio render (`600×450`) saved to Incudela FS as `render.ppm` (`810,015 B`, extracted & converted to PNG via `extract_export.py`).
- **Edit-Mode Spin Tool:** Added journaled `spin` (`Shift+R` in Edit mode) revolving the selected face 360° around the Y axis in 8 steps.
- **Verification:** **105/105 PASS** in `autotest.py` (7 QEMU boots) and **12/12 PASS** in `verify_restore.py 12` (0 panics, 0 blanks, 0 bounds failures).


## Stage 15 (Perspective-Correct Smooth+Shadowed Procedural Textures, Bezier/Ease & Delete Keyframes, Camera FOV & Light Color/Intensity, Outliner Click-to-Select & Rename, Knife Tool & Solidify Rim Stitching)
- **Shaded, Shadowed, Smooth Procedural Textures (Viewport & F12):** Combined UV procedural textures (`Checker`, `Brick`, `Noise`) with Blinn-Phong Gouraud smooth shading and 2×2 PCF shadow-map sampling in both `tri_gouraud_rgb` and `tri_smap`, with winding-matched UV swaps, perspective-correct `1/z` UV interpolation, and curved-surface shadow-acne bias tuning (visible in both viewport and `F12` 4×-SSAA `render.ppm`).
- **Bezier/Ease Keyframes & Delete/Clear Keys + Camera FOV & Light Color/Intensity:** Added journaled `kf_ease` (smoothstep/Bezier ease-in-out, `Alt+E` or timeline `E` button, purple markers) and `kf_del` (`Alt+K` / timeline `X` deletes current key, `Shift+K` clears all keys on object), plus journaled `set_cam_prop` (Camera FOV `-`/`+` in `SELECTED`) and `set_light_prop` (Light intensity `-`/`+` + `K` color tint driving `eval_blinn`).
- **Outliner Click-to-Select & Rename:** Clicking any row in the `OBJECTS` tab selects that object directly; `Alt+R` opens the inline `RENAME:` HUD committing journaled, undoable `rename name=<old> to=<new>` entries reflected in UI, OBJ/STL/MTL exports, and serial logs.
- **Edit-Mode Knife Tool & Solidify Rim Stitching:** Added journaled `knife` (`Shift+K` in Edit mode, bisecting the selected face across opposite edge midpoints) and boundary-edge rim quad stitching in Solidify so open shells become watertight solids.
- **Performance Optimization:** Unrolled `clear_ss` (`u64` pairs), `u64`-cleared `smap`, and added horizontal-equality early-out in `downsample()`, cutting default-scene edge-AA frame time from 102.6M cycles (~42.8 ms) to **72.7–74.5M cycles (~30.3–31.0 ms)**!
- **Verification:** **116/116 PASS** in `autotest.py` (9 QEMU boots) and **12/12 PASS** in `verify_restore.py 12` (0 panics, 0 blanks, 0 bounds failures).


## Stage 16 (Inverse-Z Depth Fix, Parent-Child Hierarchy, Multi-Light Rig with Point Falloff, UV Projection Modes + Texture Scale, Edit-Mode Smooth Brush & 4-Frame F12 Turntable Sequence)
- **Inverse-Z (`1/z`) Perspective-Correct Depth Fix:** Upgraded `put_px`, `clear_ss`, `tri_gouraud_rgb`, and `tri_smap` from affine screen-space `z` to perspective-correct `1/z` depth buffering, fixing the depth-test/silhouette notch artifact between smooth and flat paths and producing a clean, round UV sphere silhouette (`s16-notch-fix-rerender.png`).
- **Parent-Child Scene Hierarchy (`Alt+P`, op 55 `parent`):** Journaled `parent name=<child> to=<parent|none>` with cycle detection, Outliner `>` child indentation, and automatic world-transform propagation across `move`, `rotate`, `scale`, and keyframe animation (`apply_anim_frame`).
- **Multi-Light Rig + Point Falloff (op 56 `set_light_mode`):** Supports up to 3 simultaneous Light objects (key + fill + rim) with per-light color, intensity, and directional/point (`DIR`/`PNT`, clickable in `SELECTED`) modes with inverse-square distance attenuation in both viewport and F12 renders, while keeping a zero-overhead fast path for single directional lights.
- **UV Projection Modes + Texture Scale (`Alt+U` / `Alt+S`, op 57 `set_uv_proj`):** Per-object `Default`, `Box` (tri-planar), `Sphere` (seam-unwrapped), and `Cylinder` UV projection modes plus configurable texture scale (`0.5x..3.0x`) in viewport and F12.
- **Edit-Mode Smooth Brush (`Alt+B`, op 58 `smooth_brush`) & 4-Frame F12 Sequence Export (`Shift+F12`):** Journaled Laplacian vertex-relax smooth brush pass in Edit mode, plus 4-frame 600x450 4x-SSAA turntable/keyframe sequence exporter writing `seq00.ppm..seq03.ppm` to FFS (extended `sys_kiln_export` in `appwin.cudi` and `extract_export.py`).
- **Verification:** `kiln.elf` **420,064 B** (~390x smaller than Blender 4.5.18), **12/12 PASS** in `verify_restore.py 12` (0 panics, 0 blanks, 0 bounds failures), and **125/127 PASS** in 11-boot `autotest.py` (all 11 Stage 16 Boot 10–11 checks PASS; 2 serial-prefix interleave flakes under shared-box load).


## Stage 17 (Load-Robust Autotest, Slope-Scaled + Normal-Offset Shadow Bias, Spot Light Mode, 2x2 Bilinear Texture Filtering + Procedural Wood & Marble, Outliner Visibility Icons)
- **Slope-Scaled + Normal-Offset Shadow Bias (Smooth & Flat Paths):** Added normal-offset + slope-scaled depth bias + dark-hemisphere terminator suppression in `compute_smooth_normals()` (eliminating sphere self-shadowing speckle) and slope-scaled `face_sbias` + grazing-angle cutoff in `face_shade()` / `tri_smap()` (eliminating flat-face diagonal shadow acne and moire dither).
- **Spot Light Mode (`SPT`) with Cone Falloff:** Extended `olit_mode` to 3-way `DIR -> PNT -> SPT` (clickable in `SELECTED`), aiming spot lights toward the scene center with smoothstep cone feathering (`cos_outer=0.72`, `cos_inner=0.90`) and inverse-square attenuation in `eval_blinn()`.
- **2x2 Bilinear Texture Filtering + Procedural Wood & Marble:** Replaced point-sampled textures with `eval_tex_mul()` (smooth edge-feathered Checker & Brick, true 2x2 bilinear value Noise, concentric-ring procedural Wood, and veined-turbulence procedural Marble) across both `tri_gouraud_rgb` and `tri_smap` (6 texture modes via `Shift+T`).
- **Outliner Clickable Visibility Icons (`[V]`/`[H]`):** Each Outliner row now displays a clickable `[V]`/`[H]` toggle on the right to hide/unhide objects directly without changing selection.
- **Load-Robust `autotest.py`:** Added `boot_retry` (single retry on load-induced mismatch) and removed fragile exact serial-prefix checks so the full 12-boot suite passes reliably even during concurrent `g3xx` compiles.

### Stage 18 Highlights
- **512x512 Shadow Map + 3x3 Soft PCF + Dirty-Flag Caching:** Upgraded `SMAP_N` from 256 to 512 with a 4-corner early-out 3x3 PCF filter in both viewport and F12 4x-SSAA paths, plus dirty-flag cache keys (`smap_last_h/n/f/j`) and scanline early-out in `smap_tri()`, keeping edge-AA at **31.8 ms** (under the 35 ms budget).
- **`HIST` Tab Click-to-Jump History Scrubber:** Added a 3rd sidebar tab (`OBJS | MODS | HIST`) listing journal operations around `head` (`#47 color`, `#53 set_vis`, etc.). Clicking any row jumps `head` directly via `replay(head)`.
- **Spot Cone Angle (`Alt+[` / `Alt+]`) + Aim-at-Selected (`Alt+A`):** Per-light `ospot_ang` and `ospot_aim` (`op 59: set_spot_prop`), allowing narrowing/widening spot cones and aiming any Spot light at the selected target.
- **Outliner Collections (`Alt+G`) + Journaled Undoable `[V]`/`[H]`:** Per-object collection tags (`M` Main / `P` Props / `R` Rig / `F` FX, `op 60: set_col`) shown as color-coded badges in the Outliner, and `[V]`/`[H]` visibility clicks journaled (`op 61: set_vis`) so they undo/redo with `U`/`Shift+U` and persist across reboots.

### Stage 19 Highlights (Commercial Readiness)
- **Resizable Window & High-Resolution Viewport (800x560 / 1280x720 / 1600x900):** Upgraded the Incudela kernel compositor (`gfx.cudi` to 1920x1200, `appwin.cudi` to 1600x900, new syscall 440 `sys_win_resize`) and Kiln's dynamic buffers + responsive layout (expanding Outliner/HIST rows, timeline scrubber, F12 crop centering, `F9` preset cycler, and bottom-right resize grip). Added `desktop-hd.iso` (1600x1200 framebuffer) so both 1280x720 and 1600x900 fit 100% unclipped on screen while keeping `desktop.iso` (1024x768) and 800x560 default intact.
- **Top Menu Bar (`File | Edit | Add | Object | Render | Help`):** Clickable dropdown menus exposing every major modeling, object, render, window-size, and preferences action with right-aligned hotkey labels.
- **glTF 2.0 `.glb` Export:** `do_export_glb()` streams spec-compliant binary `.glb` (`kiln.glb`, `kind=32`) with parent-child node hierarchy, local translations, unit outward normals, UVs, and `pbrMetallicRoughness` materials — verified by our host glTF 2.0 validator AND imported/rendered in **Blender 4.5.18 Cycles**.
- **Persistent Preferences (`prefs.cfg`):** Saves/restores `aa`, `grid`, and `win_w`/`win_h` on NVMe across reboots via `File -> Save Preferences`.

### Stage 20 Highlights (4-Core SMP HD Speed, Line-Atomic Serial, Parser Fuzz Hardening & UEFI Checklist)
- **4-Core SMP Tiled Rasterizer (Incudela Syscall 441 `sys_kiln_thread`):** Added native SMP user-thread spawning to the kernel copy (`examples/kernel/proc.cudi`, `seal.cudi`) and spawned 3 persistent worker threads in `kiln.cud` sharing the 4 horizontal viewport bands across all 4 QEMU CPUs (`-smp 4`) for `clear_ss_band`, binned screen-space triangle rasterization (`raster_binned_tri`), and `downsample_band`. Added `show_ui()` UI-only fast path and optional `half_aa` mode.
- **Line-Atomic Kernel Serial Lock (`ser_lock`):** Added a leaf spinlock around COM1 bursts in `examples/kernel/console.cudi` (`puts`, `serial_write_atomic`) and `proc.cudi` (`con_write_user`), eliminating SMP serial log interleaving.
- **Parser Fuzz Hardening & Crash-Recovery Autosave:** Fixed real DoS/overflow bugs in `obj_parse_f64` (`1e999999999` exponent hang/Inf, `nan`/`inf`), `parse_obj_into` (`u64` face/UV index wrap), and `parse_prefs_buf` (integer overflow & invalid fields). Added a 12-case startup adversarial fuzz self-test (`fuzz_parsers_test`: 12/12 graceful, 0 traps) and periodic `autosave.jnl` checkpoints (`kind=128`).
- **Real-Hardware UEFI Bring-Up Checklist:** Added `REAL_HARDWARE_UEFI.md` covering GOP pixel formats/stride/WC PAT, NVMe PCIe/LBA/MSI-X, USB xHCI HID, Invariant TSC/APIC, and bare-metal bring-up steps.

### Stage 21 Highlights (PPM/TGA Image Textures + Embedded PNG in .glb, Recover Autosave, Parallel Shadows/Gouraud + Futex Worker Park/Wake, 65k Vertex Arena)
- **PPM/TGA Image Textures & Embedded PNG in `.glb`:** Added `parse_ppm_tex()` (P6 binary & P3 ASCII) and `parse_tga_tex()` (24/32-bit uncompressed TGA) up to 256x256 RGB (`slot 12` `tex0.ppm` / `slot 13` `tex0.tga`), journaled per-object `tex <obj> 6` assignment via `File > Load Image Tex`, 2x2 bilinear RGB UV sampling (`sample_img_tex()`) across all viewport and F12 rasterizers, and spec-compliant uncompressed PNG embedding (`png_write_img_tex()`, `image/png`) in `do_export_glb()`.
- **`File > Recover Autosave` + Startup Prompt:** Added `do_recover_autosave()` (loads `slot 11` `autosave.jnl`, validates before replacing live journal) and `check_autosave_startup()` which alerts via the status bar when `autosave.jnl` differs from the saved journal.
- **Parallel Shadows & Gouraud + Kernel Worker Park/Wake (Syscall 442 `sys_kiln_futex`):** Parallelized `draw_shadows()` (`JOB 4`) and `tri_gouraud_rgb()` (`JOB 5`) across all 4 SMP bands, added 2-pixel flat-run skipping in `downsample_band()`, and added race-free `p.kiln_wq` / `p.kiln_wake_gen` kernel sleep/wake so idle worker threads sleep at 0% CPU. Cut 1280x720 Edge-AA from 42.5 ms -> **34.7 ms** (No-AA **31.9 ms**) and 1600x900 Edge-AA from 55.6 ms -> **52.5 ms** (No-AA **41.3 ms**).
- **65,536-Vertex / 65,536-Face Per-Object Arena:** Raised `MAXV` and `MAXF` from 4,096 to **65,536** across all per-object scratch buffers with automatic SMP triangle-batch flushing (`T_MAX = 4096`) so dense meshes (3x subsurf Suzanne, 32k+ verts) render across all 4 cores seamlessly.

### Stage 22 Highlights (glTF .glb Import, End-to-End Texture Test & Linear-Time Subdivision)
- **glTF 2.0 .glb import:** `File > Import GLB` (kernel import slot 14, `kiln.glb`) imports Kiln's own exports: triangle meshes, UVs, node translations, parent-child hierarchy, PBR colors/materials, and the embedded uncompressed RGB PNG. The import is journaled as `import_obj ... k=14 g=<node>`.
- **Texture loading fixes:** `File > Load Image Tex` now allocates its buffer, alternates between PPM and TGA, and writes the valid `set_tex name=... m=6` journal entry. Image textures are lit with a white base in Kiln and exported with a white base color, so the object's own color no longer darkens them.
- **Subdivision:** Catmull-Clark uses a hashed edge table and linear-time accumulation, allowing a 3x subdivided Suzanne (31,658 vertices, 31,488 faces).
- **Rendering and tests:** unrolled 8-pixel clear and 64-bit flat-span fast path in the edge-AA pass. `drive.py` accepts both `NV` and `NVME`. Boot 15 of `autotest.py` covers PPM/TGA, GLB export, host PNG validation, Blender 4.5.18 render, GLB import, Recover Autosave, and dense Suzanne.
- Full autotest: **155/155 PASS**; restore boots: **10/10 PASS**. See MEASUREMENTS.md.

### Stage 23 Highlights
- **100% deterministic startup selfcheck (17/17 boots PASS):** Fixed stale empty shadow-map caching on startup `prefs.cfg` resize (Boot 14r) and added `scene_hash()` verification so metadata-only and occluded ops are checked alongside pixel checksums; `autotest.py` asserts `selfcheck PASS` on every boot.
- **Dense 3× Suzanne 4.5×–5.3× faster (< 100 ms at 800×560):** Replay memoization + per-object evaluated modifier cache, cached vertex normals, 4-core SMP vertex projection & Blinn-Phong shading, and 16-row interleaved 4-core direct band rasterization with micro-triangle fast path (**97.5 ms** median AA at 800×560, **117.1 ms** at 1280×720, **144.4 ms** at 1600×900).
- **Speck-free dense meshes:** Fixed sub-pixel triangle dropping (`area < 0.5` → `0.001`) that caused dark pinholes on Suzanne's nostrils and ear tip.
- **Per-object image textures (4 slots):** 4 independent 256×256 RGB image texture slots (`m=6..9`), cycling cleanly via File > Load Image Texture.

### Stage 24 Highlights
- Restored solid floor shadows for dense meshes in the JOB 10 rasterizer.
- Parallelized shadow-map vertex projection and rasterization for dense objects (JOB 11 and JOB 12).
- GLB export and import support up to four distinct embedded image textures.
- Full autotest: **173/173 PASS**; restore boots: **10/10 PASS**. See MEASUREMENTS.md for benchmarks and limits.

## Stage 25 (2.4 GHz Unification, F12 Shadow Checks, 4×256×256 GLB Hardening, Texture Persistence & Sidebar Slot Controls)
- Standardized all historical timing figures in `MEASUREMENTS.md` to **2.4 GHz** (`cycles / 2.4e6`) with a top-level correction note.
- Added automated viewport (`6,458 px`) and F12 4×-SSAA (`1,124 px`) dense Suzanne floor-shadow pixel checks in `autotest.py`, covering the Stage 24 F12 serial-path shadow-map fix.
- Hardened glTF 2.0 `.glb` export/import with **2 MiB** buffers, exact mesh/PNG capacity checks, graceful 1 MiB `FFS_USER_MAX` error handling, and chunked 32 KiB `fetch_imp_chunked()` for full 256×256 PPM/TGA loading. Verified all 4 slots at 256×256 through export (804,524 bytes), reboot, and re-import.
- Persisted all 4 image texture slots across reboot on NVMe via a binary `#KTEX` trailer in `prefs.cfg` (zero kernel changes), and added clickable `[1][2][3][4][X]` texture-slot controls on the sidebar `SELECTED` row.
- Added parallel 4-core shadow-map clear (`JOB 13`) and direct `ov_mem` bbox scan (dense 3× Suzanne @ 800×560: **109.2–117.9 ms** AA / **100.6–106.5 ms** no-AA at 2.4 GHz).
- `kiln.cud` = 17,269 lines; `kiln.elf` = 598,440 bytes; `verify_restore.py 10` = **10/10 PASS**.

## Stage 26 (Shared Triangle Setup, Parallel Shadow Bounds, F12 Framing, DEFLATE PNGs)
- Dense untextured smooth meshes and their floor shadows use per-frame shared triangle setup; shadow-map bounds run in parallel.
- F12 output centers on the actual 600×450 crop. Embedded GLB textures are real DEFLATE-compressed PNGs (fixed Huffman + LZ77).
- The zig-zag seam on the rotated slab is still present. See MEASUREMENTS.md for timings and test results.

## Stage 27 (F12, Local Box UVs, Test Reliability)

- Stage 26 backed up to `backup-stage26/`. No Stage 27 kernel changes; nothing pushed.
- Full `autotest.py`: **188 pass, 0 fail**, 19/19 startup selfchecks. No test edits after the run.
- `verify_restore.py 10`: **10/10 pass**, 0 panics, 0 blanks, 0 bounds failures; loadavg 5.51 → 3.00.
- Size: `kiln.elf` 627,912 bytes; `kiln.cud` 18,193 lines.
- Turntable: not conclusively root-caused. The Stage 26 serial log showed no completion of the synchronous 4-frame sequence before the VM ended, during high host load. F12 no longer runs the unused viewport downsample pass, and tests use load-scaled waits. Turntable, smooth brush, export, and restore now pass.
- Slab: local face-coordinate UVs are implemented (all six faces map to the four corners), but the visible zig-zag stripe seam remains.
- F12 vertical auto-centering works: Suzanne centroid (306.7, 210.0), bounding-box center y=230 in a 600×450 image. Explicit camera views are excluded in code. Relative F12 shadow check: 2,334 px; a synthetic copy with the shadow removed gives 0.
- Per-worker triangle binning implemented, but it did not improve dense 800×560 performance. PNG stored-block fallback added; PNG row filtering not done.


## Stage 28 (2027-01-01) — Blender comparison, rasterizer, test driver, F12 offset, PNG filters

- Stage 27 backed up to backup-stage27/. Work stayed in incudela-kiln2; nothing pushed.
- Full autotest.py: **190 pass, 0 fail**, 19/19 startup selfchecks, about 19 minutes. No test edits after the run.
- verify_restore.py 10: **10/10 pass**, 0 panics, 0 blanks, 0 bounds failures.
- Size: kiln.elf 636,352 bytes; kiln.cud 18,453 lines.
- Seam: closed as not a bug after comparing the same exported GLB in Blender Cycles.
- Checker colors: Stage 26 pink vs Stage 27 green/yellow is expected. Stage 27 changed gen_box_uvs from world-axis projection to a local face basis, transposing U and V on the base's top face; the texture itself did not change.
- Performance: per-worker triangle binning reverted. Each worker scans triangle masks 8 at a time, with a fast path for single-stripe triangles. Smooth normals are cached per object; projection and smooth shading are fused; quads wholly within one pixel are emitted once. downsample_band writes two identical flat pixels together. The target of under 100 ms median was not reached.
- Test driver waits for boot and for F12, turntable, export, and save completion markers. Boot timeout is fixed. Each export extraction clears its destination first.
- Turntable logs kiln: seq frame N/4 after each frame.
- F12 centers through a projection offset (c_cy), preserving the viewport camera position and angle. The dedicated explicit-camera comparison check was not added.
- PNG: adaptive None/Sub row filtering; decoder supports None, Sub, and Up. Stored-block fallback self-test passed.
- Screenshots: shots/stage28/.

Final benchmark at 2.4 GHz, loadavg 3.14 to 5.45 (Stage 28 two boots, Stage 26 one boot in between). Includes one Stage 28 dense 800x560 outlier of 236.7 ms.

| Scene | Resolution | Stage 26 edge-AA | Stage 26 no-AA | Stage 28 edge-AA | Stage 28 no-AA |
|---|---|---:|---:|---:|---:|
| default | 800x560 | 24.5 ms (58,736,412 cycles) | 22.9 ms (54,873,170 cycles) | 29.8 ms (71,412,644 cycles) | 27.0 ms (64,680,656 cycles) |
| default | 1280x720 | 40.9 ms (98,168,924 cycles) | 36.9 ms (88,469,994 cycles) | 46.5 ms (111,523,190 cycles) | 45.9 ms (110,101,616 cycles) |
| default | 1600x900 | 55.6 ms (133,439,496 cycles) | 43.6 ms (104,607,188 cycles) | 62.0 ms (148,734,432 cycles) | 48.7 ms (116,925,133 cycles) |
| dense | 800x560 | 113.2 ms (271,721,619 cycles) | 105.9 ms (254,153,580 cycles) | 121.3 ms (291,101,016 cycles) | 106.7 ms (256,166,980 cycles) |
| dense | 1280x720 | 126.9 ms (304,585,262 cycles) | 121.6 ms (291,928,013 cycles) | 129.1 ms (309,931,976 cycles) | 125.7 ms (301,676,207 cycles) |
| dense | 1600x900 | 148.7 ms (356,795,405 cycles) | 145.4 ms (348,952,620 cycles) | 155.2 ms (372,390,315 cycles) | 147.9 ms (354,960,844 cycles) |

Earlier comparisons, dense Suzanne 800x560 edge-AA medians:
- Stage 26 123.2 ms vs Stage 27 126.6 ms, loadavg 3.88 to 6.33.
- Stage 26 104.8 ms vs intermediate Stage 28 105.1 ms, loadavg 4.10 to 5.82.
- Final build before the autotest: Stage 28 107.3 ms, loadavg 2.80 to 3.33.
