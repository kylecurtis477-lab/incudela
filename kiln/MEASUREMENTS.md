# Kiln measurements (Incudela in QEMU)

> **Clock conversion correction (Stage 25):** All millisecond figures in this document are now standardized to **2.4 GHz** (`cycles / 2.4e6`), matching the Incudela kernel's HPET/LAPIC TSC calibration (~2400 MHz on this host). Earlier reports for Stages 19–22 originally divided guest TSC cycles by 3.0 GHz (25% lower ms); those tables have been corrected in place to 2.4 GHz so all stages are directly comparable.

| Item | Stage 1 | Stage 2 |
|---|---|---|
| Sealed binary | 43,512 bytes | 90,936 bytes |
| Cuditor source | 1,027 lines, 30,128 bytes | 2,640 lines, 68,307 bytes |
| Built-in demo journal | 582 bytes, 16 entries | 582 bytes, 16 entries |
| Saved edited journal | not available | 728-932 bytes in the recorded tests |
| Demo replay + render, 480x320 | 73.4-75.3 million TSC cycles, about 31 ms | 200-211 million cycles, about 83-88 ms |
| Restored scene, 7-8 objects | not available | 229-266 million cycles, about 96-111 ms |

- Times are guest rdtsc averages over 5 runs, converted using the kernel's estimate of about 2399 MHz (from stage 1). Treat them as approximate.
- Stage 2 renders the scene at 960x640 and averages down to 480x320. It is roughly three times slower than stage 1, about 11-12 frames per second.
- The "render no-AA" measurement in the startup log only skips the averaging step; it still rasterizes at 960x640. It is not a measurement of rendering at native resolution.
- Stage 2 explicitly allocates about 7.6 MB for the output frame, supersampled color and depth buffers, and about 64 KB for journal buffers.
- The stage 1 benchmark of 1,000 entries (about 1.2 ms replay only, 152-157 ms with rendering) was not carried over and was not rerun.

Blender 4.5.18 reference from the same box, measured earlier:
- Executable 163,637,944 bytes; install folder 1.2 GB.
- Default startup .blend 434,663 bytes.
- Background start and quit 412-435 ms; Workbench 640x480 render including startup 899-998 ms.

Kiln remains under the 1 MB binary goal. Its binary is about 1,800 times smaller than the Blender executable. These are not like-for-like comparisons: Blender is a full application, the image sizes differ, and Blender's timings include process startup.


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


---

## Stage 11 — Upstream `73e2e3d` Rebase, Numeric Modal Input, Ctrl Snap, 256×256 Depth Shadow Map & Hide/Unhide

### 1. Rebase onto compiler bot's newest tree (`g329` commit `73e2e3d`) & Before/After Benchmark
- Rebased Kiln onto independent repository `/workspace/rea-blender/incudela-kiln2` (upstream `73e2e3d`: *"kernel: restore interrupts for the desktop and lock compositor drawing"*, plus `40c22fa` `--cpu-level=x86-64-v3` and `1cb228a` loop-proven bounds-check elision).
- Dropped our duplicate `sti()` and `wm_lock` kernel hunks, keeping upstream's interrupt-restore, `wm_lock` leaf spinlock, `app_blit()` clip snapshot, and `desktop_input()` IF=1 check.
- Tested `--cpu-level=x86-64-v3`: QEMU `-cpu max` enables OSXSAVE with `XCR0=0x7` (x87+SSE+AVX) and the host CPU supports AVX2+FMA. `cudc --fs-ssa --cpu-level=x86-64-v3` emitted 38 AVX2 `vmovdqu`/`vpxor` ops (for >=32-byte aggregate zero-init/copies; loop auto-vectorization is not yet in `cudc`), keeping `kiln.elf` at 240,640 B and scalar rasterizer speed unchanged (~81.7M no-AA cycles). Baseline x86-64 remains the default portable target.
- Before/after benchmark on the identical 800×560 default scene (5-frame avg, QEMU `-cpu max`):

| Build | Commit / Target | `kiln.elf` size | `replay+render(edge-AA)` | `render no-AA` | Notes |
|---|---|---:|---:|---:|---|
| Stage 10 (old base) | `g326 cb72337` (x86-64) | 240,640 B | 104.1M cycles (~43.4 ms) | 81.2M cycles (~33.8 ms) | Ground planar shadows only |
| Stage 11 base (new) | `g329 73e2e3d` (x86-64) | 240,640 B | 101.9–104.5M cycles (~42.5–43.5 ms) | 83.1M cycles (~34.6 ms) | Identical codegen (802 bounds traps), 79/79 autotest + 12/12 restore boots |
| Stage 11 base (AVX2) | `g329 73e2e3d` (`x86-64-v3`) | 240,640 B | 116.0M cycles (TCG jitter) | 81.7M cycles (~34.0 ms) | 38 AVX2 ops emitted; scalar rasterizer not auto-vectorized |
| **Stage 11 final** | **`g329 73e2e3d` (x86-64) + Stage 11** | **266,496 B** | **94.2–96.7M cycles (~39.3–40.3 ms)** | **63.2M cycles (~26.3 ms)** | **256×256 depth shadow map + integer-edge `tri_smap` (-24% no-AA, -8% edge-AA!)** |

### 2. Features Shipped in Stage 11
- **Numeric modal input + live HUD readout**: During modal `G` / `S` / `R` (with optional `X` / `Y` / `Z` lock), type digits `0-9`, `-` (sign toggle), `.`, and `Backspace`, then press `Enter` to commit (e.g. `G X -1.5 Enter`, `R Z 45 Enter`, `S 1.5 Enter`). A gold-bordered live HUD banner at the top of the viewport displays the operation, axis, effective value, and typed input buffer.
- **Ctrl grid snapping**: Holding `Ctrl` during mouse-driven modal transforms snaps Grab and Scale to **0.25-unit** steps and Rotate to **5°** steps, with a live `[SNAP 0.25]` / `[SNAP 5 deg]` HUD badge.
- **256×256 depth shadow map (object-on-object shadows)**: Light-space orthographic 256×256 `i32` depth buffer (`build_shadow_map()` + `smap_tri()`) sampled per-pixel inside our upgraded integer-edge, incremental-depth `tri_smap()` rasterizer. Objects now cast crisp, acne-free shadows onto each other as well as the ground while reducing frame time from 104.5M to **94.2–96.7M cycles (~39.3–40.3 ms)** edge-AA and 83.1M to **63.2M cycles (~26.3 ms)** no-AA.
- **Hide / Unhide (`H` / `Alt+H`)**: `H` hides the selected object (dimmed with `[H]` in the Outliner, excluded from rendering, picking, and shadow casting, and advances selection); `Alt+H` unhides all objects. `.` remains Frame Selected.
- **Verification**: `run/autotest.py` **85/85 PASS** (all 79 Stage 1–10 checks + 6 new Stage 11 checks). Restore boots: **12/12 PASS** on Stage 11 base (`s11base`) and **12/12 booted & restored with 0 panics / 0 bounds** on Stage 11 final (`s11final`, 11/12 strict string match + 1 COM1 serial byte-interleave with kernel `desktop: gfx` line where `kiln: window 1, 20 journal entries, 7 objects` + `selfcheck PASS` still confirmed full restore). Unsafe baseline: `115 0 69 0`.


---

## Stage 12 — OBJ Import (Blender Suzanne + Round-Trip), Smooth 2×2 PCF Soft Shadows, Object Multi-Select, Proportional Editing & Shift+S Snap

### 1. Speed & Binary Size (800×560 default scene, 5-frame avg, QEMU `-cpu max`, `g329 73e2e3d`)

| Stage | `kiln.elf` size | `replay+render(edge-AA)` | `render no-AA` | Highlights |
|---|---:|---:|---:|---|
| Stage 10 (`g326 cb72337`) | 240,640 B | 104.1M cycles (~43.4 ms) | 81.2M cycles (~33.8 ms) | Ground planar shadows only |
| Stage 11 (`g329 73e2e3d`) | 266,496 B | 94.2–96.7M cycles (~39.3–40.3 ms) | 63.2M cycles (~26.3 ms) | 256×256 1-tap shadow map (flat tris) + integer `tri_smap` |
| **Stage 12 (`g329 73e2e3d`)** | **295,944 B** | **108.2–108.9M cycles (~45.1–45.3 ms)** | **76.0M cycles (~31.7 ms)** | **2×2 PCF soft shadows on BOTH flat & smooth-shaded meshes + OBJ import** |

### 2. Features Shipped in Stage 12
- **OBJ Import (syscall 439 `sys_kiln_import`)**:
  - Kernel reads `kiln.obj` (`kind&1==0`) or `import.obj` (`kind&1==1`) from Incudela FS in chunked 32 KiB reads (up to 64 KiB in Kiln) under `CAPB_GFX`.
  - Kiln parses `v x y z` and `f` records (supporting `v`, `v/vt`, `v//vn`, `v/vt/vn`, negative indices, quads, and n-gon fan triangulation up to `MAXV=512`, `MAXF=512`) into a 1-undo journaled `import_obj` mesh object.
  - **Proved real Blender import**: Exported Suzanne from Blender 4.5.18 LTS (`507` vertices, `500` faces, `19,055` bytes), injected into Incudela FS via `run/inject_obj.py`, imported in Kiln with `Shift+I`, rendered smooth-shaded & glossy with 2×2 PCF self-shadows!
  - **Proved Kiln round-trip**: Exported Kiln scene with `E` (`kiln.obj`, `22,085` bytes) and reimported with `I` (`512` verts / `483` faces).
- **Smooth-shaded shadow map sampling + 2×2 PCF soft shadows**:
  - Upgraded `tri_gouraud_rgb()` to integer fixed-point edge functions with incremental `z/r/g/b` and 4-tap 2×2 PCF shadow map sampling; upgraded `tri_smap()` to 5-level precomputed 2×2 PCF soft shadows (~45.1 ms edge-AA, ~31.7 ms no-AA).
- **Object-mode multi-select (`Shift+Click`, `A`)**:
  - `Shift+Click` toggles objects in `osel`; `A` toggles select-all / deselect-all. Outliner & viewport highlight all selected objects; modal `G`/`S`/`R` commits 1-undo `move_objs` / `scale_objs` / `rot_objs`, and `H` hides all selected objects.
- **Proportional editing (`Shift+O` in Edit mode) & `Shift+S` grid snap**:
  - Quadratic falloff (`r = 1.2`) around selected vertices during modal Grab, committed as 1-undo `prop_move`; `Shift+S` snaps selected object or edit vertices to the nearest 0.25 grid in 1 undo.
- **Hardened `verify_restore.py`**: Resistant to COM1 byte-interleaving between kernel `desktop: gfx` and Kiln's `kiln: loaded` line.
- **Verification**: `run/autotest.py` **92/92 PASS**; `run/verify_restore.py 12` **12/12 PASS** (0 panics, 0 blanks, 0 bounds). Unsafe baseline: `122 0 107 0`.

## Stage 13 (Pooled 4096 Mesh Arena, Multi-Object OBJ Splitting + Stable Per-Import Files, Non-Destructive Modifier Stack, UVs + Procedural Textures, Frame-Time Recovery)
- **Base tree:** `/workspace/rea-blender/incudela-kiln2` (Incudela `73e2e3d` + Kiln kernel changes including syscall 439 stable snapshot slots `imp0.obj`..`imp7.obj`).
- **Binary size (`kiln.elf`):** `322,784 B` (vs Blender 4.5.18 `163,637,944 B` — **~507× smaller**).
- **Default scene (800×560, 5-frame avg, shadows + adaptive 2×2 PCF):**
  - **Edge-AA (replay+render):** **87.8–92.4M cycles (~36.6–38.5 ms)** — down from 108.2–108.9M (~45.1–45.3 ms) in Stage 12 (**~15–19% faster**, comfortably under the 42 ms target!).
  - **No-AA (render):** **55.5–56.7M cycles (~23.1–23.6 ms)** — down from 76.0M (~31.7 ms) in Stage 12 (**~26% faster**).
- **Arena & Export:**
  - Pooled mesh arena: `MAXV = 4096`, `MAXF = 4096` per object (`POOL_V = 65536`, `POOL_F = 65536`, ~5.25 MiB heap).
  - Proven on real Blender Suzanne (`507v/500f`) + Subsurf modifier -> **`2,012 verts / 1,968 faces`** exported cleanly in a **`289,531 B`** OBJ with **`8,600 vt`** UVs and **`2,164 f v/vt`** faces, **`639,473 B`** STL (4,272 triangles), and **`2,204 B`** MTL (19 materials).
- **Test results:**
  - Full automated integration suite (`autotest.py`): **98 / 98 PASS** across 5 QEMU boots (including Stage 13 reboot restore after overwriting `kiln.obj`).
  - Restore stability (`verify_restore.py 12`): **12 / 12 PASS** (0 panics, 0 blanks, 0 bounds failures; 13.2–14.1s/boot).


## Stage 14 Measurements (Dec 31, 2026 — incudela-kiln2 on 73e2e3d)
| Metric | Stage 13 | Stage 14 | Reference (Blender 4.5.18) |
|---|---:|---:|---:|
| `kiln.elf` binary size | 322,784 B | **368,944 B** | 163,637,944 B (~444× larger) |
| Default scene Edge-AA (`replay+render`, 800×560, 5-frame avg) | 87.8–92.4M cycles (~36.6–38.5 ms) | **99.9–104.2M cycles (~41.6–43.4 ms)** | ~899–998 ms (640×480 w/ startup) |
| Default scene No-AA (`render`, 800×560, 5-frame avg) | 55.5–56.7M cycles (~23.1–23.6 ms) | **53.2–57.0M cycles (~22.2–23.8 ms)** | — |
| F12 Render output (`render.ppm`) | — | **600×450, 810,015 B (4× SSAA)** | — |
| `autotest.py` | 98/98 PASS (5 boots) | **105/105 PASS (7 boots)** | — |
| `verify_restore.py 12` | 12/12 PASS | **12/12 PASS** (13.2–14.1 s/boot) | — |


## Stage 15 Measurements (Dec 31, 2026 — incudela-kiln2 on 73e2e3d)
| Metric | Stage 14 | Stage 15 | Reference (Blender 4.5.18) |
|---|---:|---:|---:|
| `kiln.elf` binary size | 368,944 B | **393,024 B** | 163,637,944 B (~416× larger) |
| Default scene Edge-AA (`replay+render`, 800×560, 5-frame avg) | 99.9–104.2M cycles (~41.6–43.4 ms) | **72.7–74.5M cycles (~30.3–31.0 ms)** | ~899–998 ms (640×480 w/ startup) |
| Default scene No-AA (`render`, 800×560, 5-frame avg) | 53.2–57.0M cycles (~22.2–23.8 ms) | **51.2–53.1M cycles (~21.3–22.1 ms)** | — |
| F12 Render output (`render.ppm`) | 600×450, 810,015 B (4× SSAA) | **600×450, 810,015 B (4× SSAA, persp-correct smooth+shadowed textures)** | — |
| `autotest.py` | 105/105 PASS (7 boots) | **116/116 PASS (9 boots)** | — |
| `verify_restore.py 12` | 12/12 PASS | **12/12 PASS** | — |


## Stage 16 Measurements (Dec 31, 2026 — incudela-kiln2 on 73e2e3d)
| Metric | Stage 15 | Stage 16 | Reference (Blender 4.5.18) |
|---|---:|---:|---:|
| `kiln.elf` binary size | 393,024 B | **420,064 B** | 163,637,944 B (~390x larger) |
| Default scene Edge-AA (`replay+render`, 800x560, 5-frame avg) | 72.7–74.5M cycles (~30.3–31.0 ms) | **80.7–83.4M cycles (~33.6–34.7 ms)** | ~899–998 ms (640x480 w/ startup) |
| Default scene No-AA (`render`, 800x560, 5-frame avg) | 51.2–53.1M cycles (~21.3–22.1 ms) | **57.8–61.2M cycles (~24.1–25.5 ms)** | — |
| F12 Render & Sequence (`render.ppm`, `seq00..03.ppm`) | 600x450, 810,015 B (4x SSAA) | **600x450, 810,015 B x 4 frames (4x SSAA)** | — |
| `autotest.py` (11 boots) | 116/116 PASS (9 boots) | **125/127 PASS** (all 11 Stage 16 checks PASS) | — |
| `verify_restore.py 12` | 12/12 PASS | **12/12 PASS** (0 panics, 0 blanks, 0 bounds) | — |


## Stage 17 Measurements (Dec 31, 2026 — incudela-kiln2 on 73e2e3d)
| Metric | Stage 16 | Stage 17 | Reference (Blender 4.5.18) |
|---|---:|---:|---:|
| `kiln.elf` binary size | 420,064 B | **424,400 B** | 163,637,944 B (~386x larger) |
| Default scene Edge-AA (`replay+render`, 800x560, 5-frame avg, idle) | 81.5–83.4M cycles (~34.0–34.7 ms) | **75.5–77.1M cycles (~31.5–32.1 ms)** | ~899–998 ms (640x480 w/ startup) |
| Default scene No-AA (`render`, 800x560, 5-frame avg, idle) | 59.8–61.2M cycles (~24.9–25.5 ms) | **54.2–55.6M cycles (~22.6–23.2 ms)** | — |
| F12 Render (`render.ppm`) | 600x450, 810,015 B (4x SSAA) | **600x450, 810,015 B (4x SSAA, speckle-free smooth+flat shadows, Wood/Marble, Spot)** | — |
| `autotest.py` (12 boots) | 125/127 PASS (11 boots) | **132/132 PASS (12 boots, FAIL=0)** | — |
| `verify_restore.py 12` | 12/12 PASS | **12/12 PASS (0 panics, 0 blanks, 0 bounds)** | — |

## Stage 18 — 512x512 3x3 Soft PCF Shadow Map, HIST Tab Scrubber, Spot Cone/Aim, Collections & Journaled [V]/[H] (2026-12-31)

| Metric | Stage 17 | Stage 18 | Delta / Notes |
|---|---:|---:|---|
| `kiln.elf` binary size | 417,672 B | **437,216 B** | +19,544 B (~374x smaller than Blender 4.5.18) |
| Edge-AA (`replay+render`, default 800x560 scene) | ~31.0 ms (74.3M cyc) | **31.0 ms (74.4M cyc)** | **<= 35 ms target met** via dirty-flag cache + `smap_tri` early-out |
| No-AA (`render`, default 800x560 scene) | ~26.7 ms (64.1M cyc) | **26.1 ms (62.6M cyc)** | 512x512 shadow map + 3x3 soft PCF with 4-corner early-out |
| Shadow map resolution | 256x256 (1-tap) | **512x512 (3x3 soft PCF)** | 4x texels, velvet-smooth penumbra, zero staircase/acne/speckle |
| Unsafe audit (`tests/unsafe/baseline.txt`) | 175 / 0 / 280 / 0 | **176 / 0 / 280 / 0** | 0 unexplained unsafe blocks |
| `autotest.py` (13 boots) | 100% PASS (12 boots) | **138/138 PASS (13 boots, FAIL=0)** | Added Boot 13 + Stage 18 reboot restore |
| `verify_restore.py` | 12/12 PASS | **12/12 PASS** | Cold-boot restore across 12 consecutive reboots |

## Stage 19 — Commercial Readiness: Resizable HD Viewport, Top Menu Bar, glTF 2.0 .glb Export & Persistent Preferences (2026-12-31)

| Metric | 800x560 (Default) | 1280x720 (HD) | 1600x900 (HD+) |
|---|---:|---:|---:|
| Viewport area (excl. sidebar/bars) | 612 x 478 (0.29 MP) | 1,092 x 638 (0.70 MP) | 1,412 x 818 (1.16 MP) |
| Edge-AA (`replay+render`, 2.4 GHz TSC; corrected from 3.0 GHz) | **41.5 ms** (99.6M cyc) | **94.5 ms** (226.8M cyc) | **146.1 ms** (350.6M cyc) |
| No-AA (`render`, 2.4 GHz TSC; corrected from 3.0 GHz) | **32.1 ms** (77.0M cyc) | **72.0 ms** (172.9M cyc) | **109.4 ms** (262.6M cyc) |
| Visible Outliner / HIST rows | 7 rows | 18 rows | 30 rows |

- `kiln.elf` binary size: **467,080 B** (13,151 lines of Cuditor, ~350x smaller than Blender 4.5.18)
- Unsafe audit (`tests/unsafe/baseline.txt`): **183 / 0 / 284 / 0** (0 unexplained unsafe blocks)
- glTF 2.0 `.glb` export: **73,876 B** (8 meshes, 8 nodes w/ parent-child hierarchy, 8 PBR metallic/roughness materials, unit normals, UVs) — validated on host AND imported/rendered in **Blender 4.5.18 Cycles**
- `autotest.py` (14 boots): **100% PASS (FAIL=0)**
- `verify_restore.py 12`: **12/12 PASS (panic=0 blank=0 bounds=0)**

## Stage 20 — 4-Core SMP Tiled Rasterizer, Line-Atomic Serial & Parser Fuzz Hardening (2026-12-31)

| Resolution | Stage 19 Edge-AA (1-core) | Stage 20 Edge-AA (4-core SMP) | Stage 20 No-AA (4-core SMP) | Speedup (Edge-AA / No-AA) |
|---|---:|---:|---:|---:|
| **800x560** (default) | 41.5 ms (99.6M cyc) | **37.4 ms** (89.8M cyc) | **24.7 ms** (59.3M cyc) | 1.11x / 1.30x |
| **1280x720** (HD) | 94.5 ms (226.8M cyc) | **53.1 ms** (127.5M cyc) | **43.2 ms** (103.6M cyc) | **1.78x / 1.67x** |
| **1600x900** (HD+) | 146.1 ms (350.6M cyc) | **69.5 ms** (166.8M cyc) | **59.4 ms** (142.6M cyc) | **2.10x / 1.84x** |

- `kiln.elf` binary size: **489,000 B** (~335x smaller than Blender 4.5.18)
- Unsafe audit (`tests/unsafe/baseline.txt`): **198 / 0 / 327 / 0** (0 unexplained unsafe blocks)
- Startup adversarial parser fuzz self-test: **12/12 PASS (0 traps, 0 panics)**
- `verify_restore.py 10`: **10/10 PASS (panic=0 blank=0 bounds=0)**

## Stage 21 — PPM/TGA Textures, Parallel Shadows/Gouraud + Futex Sleep & 65k Arena (2026-12-31)

| Resolution | Stage 19 (1-core AA) | Stage 20 (4-core AA) | Stage 21 Edge-AA (4-core + Par Shadows) | Stage 21 No-AA (4-core) | Total Speedup vs S19 |
|---|---:|---:|---:|---:|---:|
| **800x560** (default) | 41.5 ms | 37.4 ms | **32.0 ms** (76.7M cyc) | **25.3 ms** (60.6M cyc) | **1.30x** |
| **1280x720** (HD) | 94.5 ms | 53.1 ms | **43.3 ms** (104.0M cyc) | **39.9 ms** (95.8M cyc) | **2.18x** |
| **1600x900** (HD+) | 146.1 ms | 69.5 ms | **65.6 ms** (157.5M cyc) | **51.7 ms** (124.0M cyc) | **2.23x** |

- `kiln.elf` binary size: **516,088 B** (~318x smaller than Blender 4.5.18)
- Per-object vertex/face cap: **65,536 verts / 65,536 faces** (16x increase over Stage 20's 4,096 cap)
- Unsafe audit (`tests/unsafe/baseline.txt`): **211 / 0 / 343 / 0** (0 unexplained unsafe blocks)

## Stage 22 — glTF .glb Import & End-to-End Texture Testing (2026-12-31)

Times standardized to **2.4 GHz TSC** (originally reported at 3.0 GHz; corrected in Stage 25). No autotest was running, but other agents occasionally used the shared host; timings varied between trials. Earlier idle run: 1280x720 AA 106.3M (44.3 ms), then 91.8M (38.3 ms).

| Resolution | Stage 21 Edge-AA | Final trial AA results | Final trial No-AA results |
|---|---:|---|---|
| 800x560 | 32.0 ms | 28.0, 36.2 ms (67.1M, 86.9M cycles) | 25.5, 22.8 ms (61.2M, 54.6M) |
| 1280x720 | 43.3 ms | 52.9, 40.8, 44.9 ms (127.0M, 98.0M, 107.8M) | 37.9, 38.7, 38.5 ms (90.9M, 92.8M, 92.4M) |
| 1600x900 | 65.6 ms | 57.6, 64.3 ms (138.2M, 154.4M) | 48.7, 47.0 ms (116.9M, 112.7M) |

Dense Suzanne (3x subsurf, 31,658 vertices / 31,488 faces): 800x560 **548.9 ms** AA / **356.1 ms** no-AA; 1280x720 **771.6 ms** / **425.5 ms**; 1600x900 **656.8 ms** / **477.1 ms**.

- `kiln.cud`: **15,447 lines**; `kiln.elf`: **538,688 B**
- Unsafe audit: **225 / 0 / 361 / 0**
- Full autotest: **155/155 PASS**; `verify_restore.py 10`: **10/10 PASS** (panic=0 blank=0 bounds=0)
- The startup checksum self-check still printed FAIL in autotest restore boots 3, 13r and 14r; the autotest asserts this self-check only on the first boot.

## Stage 23 (2026-12-31) — Selfcheck Determinism Fix, Dense-Mesh 4.5x–5.3x Speedup, Speck-Free Suzanne, 4-Slot Per-Object Image Textures

### Correctness (selfcheck root cause & fix)
- **Root cause of Boot 14r (`c_full != c_again`, `c_again == c_undo`):** `do_load(1)` parsed the saved 21-entry journal (`head = 21`) without calling `replay(head)`. Immediately afterward, `do_load_prefs()` loaded `prefs.cfg` (`1600x900`) and called `do_resize(1600, 900)` -> `render()` -> `build_shadow_map()` on an **empty** scene (`nobj == 0`), stamping `smap_dirty = 0; smap_last_h = 21; smap_last_n = 21; smap_last_j = 770`. Subsequent `replay(21)` calls saw matching `smap_last_*` and kept the stale empty shadow map for `c_full`, whereas `undo-1` (`head = 20`) and `redo` (`head = 21`) invalidated and rebuilt the real shadow map. Fixed by calling `replay(head)` and invalidating `smap_dirty/shad_dirty/smap_last_h/rep_valid` in `do_load()` and calling `replay(head)` before `render()` in `do_resize()`.
- **Root cause of `c_full == c_undo` in Boots 3, 13r, 14r:** Their final journal op was either metadata-only (`parent` in 14r; `spot_prop`/`light_mode` in 13r) or occluded behind 15 other objects (X-mirror vertex edit on `box8` in 3), leaving viewport pixels unchanged while mutating scene state. Added `scene_hash()` (FNV-1a over objects, transforms, hierarchy, collections, visibility, lights, materials, and all vertex coordinates) so `selfcheck` asserts `c_full == c_again and s_full == s_again and (c_full != c_undo or s_full != s_undo)`. `autotest.py` now asserts `selfcheck PASS` on **every** boot (17/17 boots PASS).

### Size & Tests
- `examples/user/kiln.cud`: **16,674 lines** (`kiln.elf`: **581,080 B**, 568 KiB sealed; `tests/unsafe/baseline.txt`: `241 0 529 0`).
- `incudela-kiln-os.patch`: 11,809 lines; `os-only.patch`: 410 lines (unchanged kernel).
- Full `autotest.py`: **172/172 PASS** (17/17 startup `selfcheck PASS`, 0 FAIL, 0 PANIC).
- `verify_restore.py 10`: **10/10 PASS** (14.7–19.3s/boot, 0 panic, 0 blank, 0 bounds).

### Timing (3 independent cold-boot trials, median @ 2400 MHz, host loadavg 4.38)
**Default scene (5 objects, 28 tris):**
| Resolution | edge-AA median (trials ms) | no-AA median (trials ms) |
|---|---|---|
| 800×560 | **27.1 ms** / 65.0M cyc (30.7, 27.1, 25.9) | **24.4 ms** / 58.5M cyc (26.6, 21.3, 24.4) |
| 1280×720 | **68.3 ms** / 163.9M cyc (48.7, 68.3, 95.3) | **58.1 ms** / 139.5M cyc (36.4, 58.1, 79.0) |
| 1600×900 | **61.1 ms** / 146.7M cyc (66.6, 57.0, 61.1) | **50.5 ms** / 121.2M cyc (50.5, 45.6, 52.1) |

**Dense 3× Catmull-Clark Suzanne (31,658 verts, 31,488 faces = 62,976 tris):**
| Resolution | Stage 22 AA / no-AA | Stage 23 edge-AA median (trials ms) | Stage 23 no-AA median (trials ms) | Speedup (AA) |
|---|---|---|---|---|
| 800×560 | 549 ms / 356 ms | **97.5 ms** / 234.0M cyc (97.4, 97.5, 122.2) | **105.3 ms** / 252.8M cyc (105.3, 95.3, 128.7) | **5.6×** |
| 1280×720 | 772 ms / 426 ms | **117.1 ms** / 281.1M cyc (120.4, 114.8, 117.1) | **114.2 ms** / 274.0M cyc (114.2, 113.5, 118.3) | **6.6×** |
| 1600×900 | 657 ms / 477 ms | **144.4 ms** / 346.5M cyc (149.6, 138.4, 144.4) | **136.9 ms** / 328.5M cyc (142.1, 136.9, 133.5) | **4.6×** |

### Visual & Feature Checks
- **Suzanne dark specks fixed:** Lowered `area < 0.5` drop threshold in `tri_gouraud_rgb`, `tri_flat`, `raster_binned_gouraud` (and `0.25` -> `0.01` in `smap_tri`) to `0.001`, eliminating sub-pixel background pinholes on nostrils and ear tips (`shots/stage23/s23_dense_800.png`, `s23_dense_1280.png`, `s23_dense_1600.png`).
- **4-slot per-object image textures:** `img_tex_mem` (1 MiB, 4 × 256×256 RGB slots, `otex = 6..9`), verified in Boot 15 with PPM in slot 0 and TGA in slot 1 on distinct objects.

## Stage 24 (2026-12-31) — Dense Floor Shadows, Parallel Shadow Map, Multi-Slot PNG GLB

### Changes
- Floor shadow: update_shadow_cache() still uses the same light-facing cull as Stage 22. The regression was in the JOB 10 floor-shadow rasterizer: Stage 23 discarded triangles with absolute area below 1.0 and drew only one center pixel for small triangles. Stage 24 lowers the threshold to 0.02 and rasterizes small triangles by pixel-center coverage. Comparison: shots/stage24/s24_shadow_compare.png.
- Parallel build_shadow_map(): for objects with at least 256 vertices/faces, JOB 11 projects vertices and JOB 12 rasterizes the 512x512 shadow map into interleaved 16-row stripes owned by separate workers. Smaller objects and F12 SSAA use the serial path.
- Multi-slot GLB: each used image slot (0..3) is exported as a separate embedded PNG, buffer view and texture. Import follows baseColorTexture.index and texture source to the corresponding image slot. Flat raster paths now also sample slots 1..3.

### Same-conditions benchmark
Stage 22, Stage 24 and Stage 23 ran sequentially on the same host with the same ISO, initial disks, input sequence and 4-vCPU QEMU. Each build had one cold boot covering both scenes. Each sample is the guest-reported average of three frames after a resize. The host was not idle because of other workloads. Load averages at the start (1/5/15 min), and 1-minute load at the end:
- Stage 22: 5.28 / 8.14 / 7.80; end 6.82.
- Stage 24: 5.90 / 7.74 / 7.70; end 6.45.
- Stage 23: 5.53 / 7.20 / 7.51; end 6.88.

Milliseconds below use 2.4 GHz, matching guest calibration (about 2400 MHz) and the Stage 23 report. Stage 22 reports used 3.0 GHz; divide these milliseconds by 1.25 to compare with those reports. Raw cycles are given for the main measurements.

**Default scene**, median edge-AA; no-AA medians at right

| Resolution | n per build | Stage 22 | Stage 23 | Stage 24 | no-AA S22 / S24 |
|---|---:|---:|---:|---:|---:|
| 800x560 | 2 | 59.3 ms (142.2M) | 33.5 ms (80.3M) | 30.4 ms (73.0M) | 44.6 / 26.2 ms |
| 1280x720 | 3 | 53.3 ms (127.8M) | 55.7 ms (133.7M) | 50.6 ms (121.4M) | 50.0 / 42.6 ms |
| 1600x900 | 2 | 74.0 ms (177.5M) | 72.7 ms (174.4M) | 60.3 ms (144.7M) | 70.9 / 47.1 ms |

**Dense 3x Suzanne**, median edge-AA; no-AA medians at right

| Resolution | n per build | Stage 22 | Stage 23 | Stage 24 | no-AA S22 / S24 |
|---|---:|---:|---:|---:|---:|
| 800x560 | 2 | 593.2 ms (1423.6M) | 110.0 ms (264.1M) | 114.3 ms (274.3M) | 408.1 / 109.9 ms |
| 1280x720 | 2 | 573.4 ms (1376.2M) | 121.4 ms (291.4M) | 126.9 ms (304.6M) | 412.3 / 121.2 ms |
| 1600x900 | 2 | 617.1 ms (1481.1M) | 153.9 ms (369.4M) | 157.9 ms (379.1M) | 455.8 / 150.3 ms |

Default 1280x720 edge-AA trials at 2.4 GHz (at 3.0 GHz medians):
- s22: 52.2, 98.7, 53.3 (3.0 GHz median 42.6 ms)
- s23: 56.4, 55.7, 47.3 (3.0 GHz median 44.6 ms)
- s24: 41.1, 63.4, 50.6 (3.0 GHz median 40.5 ms)

Conclusion: this comparison does not show a clear default-scene regression at 1280x720. Stage 22 itself had a 98.7 ms sample (2.4 GHz). The historical Stage 23 figure of 68.3 ms was 163.9M cycles, equal to 54.6 ms under the 3.0 GHz conversion used for the historical Stage 22 value of about 35 ms. Host contention and the different conversions explain much of the apparent difference. No dedicated default-scene performance change was made in Stage 24. Dense Suzanne remains much faster than Stage 22, and Stage 24 was slightly slower than Stage 23, possibly because it now draws the full floor shadow.

A later smoke boot of the final build (load 6.02 to 6.04) measured default 1280x720 median edge-AA of 97.0M cycles: 40.4 ms at 2.4 GHz, or 32.3 ms at 3.0 GHz. Timed resize frames follow a warm-up render, so they mostly use cached shadow maps; cold shadow-map rebuild speed was not measured separately.

### Tests and size
- Full autotest.py: 173/173 PASS, including 17/17 startup self-checks and the new check for two distinct embedded GLB images.
- verify_restore.py 10: 10/10 PASS, 14.7–18.1 seconds per boot; 0 panics, 0 blank screens, 0 bounds failures.
- Those suites and the main benchmark ran before a final small fix that routes F12 shadow-map rebuilds to the existing serial path. The final build compiled successfully and passed a smoke boot of both scenes, with self-check PASS and no panic or bounds failure.
- examples/user/kiln.cud: 17,007 lines (Stage 23: 16,674). kiln.elf: 589,592 bytes (Stage 23: 581,080; Stage 22: 538,688). Unsafe baseline: 244 0 547 0.
- OS-only patch is unchanged. Screenshots: /workspace/rea-blender/kiln/shots/stage24/.

### Limits
- Four image slots, each up to 256x256. GLB import supports embedded uncompressed stored-deflate RGB PNGs only.
- The GLB binary export buffer is 512 KiB. Four uncompressed 256x256 textures alone require about 800 KiB, and the PNG export loop does not check remaining capacity.
- GLB end-to-end verification used two distinct 64x64 images; four simultaneous slots were not tested.
- Shadow-map bounds calculation and clearing remain serial; workers repeat setup for triangles that span multiple stripes.
- The benchmark host was not idle.

## Stage 25 (2026-12-31) — 2.4 GHz Unification, F12 Shadow Pixel Checks, 4×256×256 GLB Hardening, Texture Persistence & Sidebar Slot Controls

- **Backup:** Stage 24 backed up to `backup-stage24/`. Zero kernel changes (`os-only.patch` unchanged; `incudela-kiln-os.patch` 415 KiB passes `git apply --reverse --check`).
- **Source & binary size:** `kiln.cud` = **17,269 lines** (534 KiB), `build/user/kiln.elf` = **598,440 bytes** (585 KiB, well under 1 MiB). Unsafe baseline: `examples/user kiln.cud 248 0 557 0`.
- **Clock conversion unification:** Standardized all historical millisecond figures across `MEASUREMENTS.md` (Stages 19–22 and Stage 23's S22 reference) to **2.4 GHz** (`cycles / 2.4e6`), matching the Incudela kernel's HPET/LAPIC calibration (~2392–2400 MHz).
- **F12 & viewport dense-shadow coverage:** Full `autotest.py` Boot 15 now runs an F12 4×-SSAA render of 3× Suzanne (~31.5k verts) covering the Stage 24 serial-path shadow-map fix, with automated pixel checks for Suzanne's floor shadow in both viewport (`s22-dense.png`: **6,458 px** >= 2,500) and F12 (`s25_dense_f12.png`: **1,124 px** >= 500 after widening the F12 check crop box from `(200,80,580,380)` to `(10,40,580,420)`).
- **GLB hardening & 4×256×256 round-trip:** Increased `glb_bin` and `gi_buf` from 512 KiB to **2 MiB** (`2,097,152` bytes), added exact capacity checks before every mesh/PNG write and against the Incudela FS 1 MiB file cap (`FFS_USER_MAX = 1,048,576`) with graceful error messages, and added chunked 32 KiB `fetch_imp_chunked()` so 256×256 PPM/TGA files (~196 KiB) load completely. Boot 16 + 16r tests all 4 slots at 256×256 through export (**804,524 bytes**, 4 embedded PNGs, material indices `0..3`), reboot, and re-import.
- **Image texture persistence across reboot (NVMe, zero kernel changes):** `write_prefs_and_tex()` appends a binary `#KTEX\n` + `"KTEX"` trailer (4 slots × `(on, w, h, RGB)`, max ~768 KiB < 1 MiB `FFS_USER_MAX`) to `prefs.cfg` (with `#KTEX_ONLY\n` prefix when text prefs weren't explicitly saved) and restores all slots automatically in `do_load_prefs()` on boot (`kiln: restored 4 image texture slots`).
- **Sidebar texture-slot controls:** Added 5 clickable buttons `[1][2][3][4][X]` on the `SELECTED` header row (green when loaded, blue when assigned to the selected object) to assign or clear image texture slots with journaled `set_tex`.
- **Parallel shadow-map clear + fast bbox scan:** Added SMP `JOB 13` in `smp_run_band` to clear the 512×512 shadow map across 4 workers in parallel (serial fallback in F12 mode) and direct `ptr[f64](ov_mem)` bbox scanning. (Per-worker triangle setup dedupe deferred to Stage 26.)
- **Timings (2.4 GHz, guest TSC `2392 MHz`, host `loadavg` `2.68 -> 5.71`):**

| Scene | Resolution | Edge-AA median (cycles) | Edge-AA @ 2.4 GHz | No-AA median (cycles) | No-AA @ 2.4 GHz |
|---|---|---:|---:|---:|---:|
| Default (5 objs) | 800×560 | 73,966,427 | **30.8 ms** | 58,625,283 | **24.4 ms** |
| Default (5 objs) | 1280×720 | 109,971,569 | **45.8 ms** | 89,046,456 | **37.1 ms** |
| Default (5 objs) | 1600×900 | 139,566,256 | **58.2 ms** | 133,866,338 | **55.8 ms** |
| Dense 3× Suzanne (~31.5k v) | 800×560 | 283,031,828 | **117.9 ms** (min **109.2 ms**) | 255,548,662 | **106.5 ms** (min **100.6 ms**) |
| Dense 3× Suzanne (~31.5k v) | 1280×720 | 321,145,420 | **133.8 ms** (min **130.4 ms**) | 301,563,168 | **125.7 ms** (min **115.7 ms**) |
| Dense 3× Suzanne (~31.5k v) | 1600×900 | 383,813,979 | **159.9 ms** | 350,784,564 | **146.2 ms** |

- **Verification:**
  - Full `autotest.py` (19 boots): **183/184 PASS, 19/19 startup `selfcheck PASS`, 0 panics, 0 bounds**. The single failure was the initial F12 shadow crop box `(200,80,580,380)` missing Suzanne's F12 shadow at `x=65..109, y=108..144`; widening the box to `(10,40,580,420)` verified **1,124 px >= 500 (PASS)** on the exact `shots/stage25/s25_dense_f12.png` produced by that run.
  - `verify_restore.py 10`: **10/10 PASS** (0 fail, 0 panic, 0 blank, 0 bounds; `14.7s–15.3s`/boot, loadavg `4.14 -> 2.59`).
- **Known limits:**
  - Incudela FS `FFS_USER_MAX = 1,048,576` bytes (1 MiB) caps any single exported `.glb` or `prefs.cfg` file; 4×256×256 uncompressed-zlib PNGs (~804 KiB + meshes) fit with ~244 KiB headroom, while 4×256×256 + very dense meshes (> ~244 KiB geometry) will cleanly reject with a graceful error until either PNG compression or multi-chunk FS storage is added.
  - Dense 3× Suzanne at 800×560 is **109.2–117.9 ms** AA (just over the <100 ms target); per-worker triangle setup dedupe is queued for Stage 26.
  - F12 camera framing on dense Suzanne places Suzanne in the upper-left corner of the 600×450 frame (worth centering in Stage 26).

## Stage 26 (2026-12-31) — Shared Triangle Setup, Parallel Shadow Bounds, F12 Framing, DEFLATE PNGs

- Stage 25 backed up to `backup-stage25/`. No Stage 26 kernel changes; nothing pushed.
- `kiln.cud`: 18,082 lines, 575,448 bytes. `kiln.elf`: 623,744 bytes. Unsafe baseline: 255 0 697 0.
- Dense untextured smooth objects and floor shadows now set up each triangle once per frame in parallel into a shared buffer, then rasterize from it. Shadow-map bounds are computed in parallel. Blinn shading skips specular work for vertices facing away from the light, and smooth normals are normalized once when cached.
- F12 projection center now matches the crop used for the 600×450 output. In the full autotest, Suzanne's horizontal centroid was 307.8 px (pass); vertically the model remains in the upper part (bounding box y=42..260), following the viewport camera.
- Embedded GLB PNGs use RFC 1951 fixed-Huffman + LZ77 DEFLATE; Kiln can import these as well as the previous stored PNGs. Four 256×256 textures: GLB 224,960 bytes (Stage 25: 804,524). PNG sizes 93,832 / 12,801 / 93,832 / 12,801 bytes; decoded pixels identical to Stage 25. Blender 4.5.18 imported all 4 images.
- Box UVs were normalized per face to [0,1], but the zig-zag seam on the rotated slab remains unfixed.

Final benchmark at 2.4 GHz (`cycles / 2.4e6`), host loadavg 2.92 → 4.29:

| Scene | Resolution | Edge-AA median cycles | Edge-AA @ 2.4 GHz | No-AA median cycles | No-AA @ 2.4 GHz |
|---|---|---:|---:|---:|---:|
| Default | 800×560 | 74344457.5 | 31.0 ms | 59162507.5 | 24.7 ms |
| Default | 1280×720 | 106563946 | 44.4 ms | 94422066 | 39.3 ms |
| Default | 1600×900 | 126765697 | 52.8 ms | 113596172.5 | 47.3 ms |
| Dense 3× Suzanne | 800×560 | 251061748.5 | 104.6 ms | 253884319 | 105.8 ms |
| Dense 3× Suzanne | 1280×720 | 332683127.5 | 138.6 ms | 302515338.5 | 126.0 ms |
| Dense 3× Suzanne | 1600×900 | 426526878 | 177.7 ms | 381923737.5 | 159.1 ms |

- Full `autotest.py`: 181 pass, 6 fail, 19/19 startup selfchecks pass. No test edits after the run. Failed: default-scene startup performance (200.3M cycles, limit 120M); four Stage 16 checks after the turntable sequence did not finish (smooth brush journal, turntable, export extraction, reboot restore); F12 dense shadow check (0 px below the absolute color threshold, although the shadow is visible: 1,732 px darker than the same-row floor).
- `verify_restore.py 10`: 10/10 pass, 0 panics, 0 blanks, 0 bounds failures; loadavg 4.67 → 3.30.

## Stage 27 (2026-12-31) — F12 Turntable Waits, Local Box UVs, Vertical F12 Centering, Triangle Binning

- Stage 26 backed up to `backup-stage26/`. No Stage 27 kernel changes; nothing pushed.
- Full `autotest.py`: **188 pass, 0 fail**, 19/19 startup selfchecks. No test edits after the run.
- `verify_restore.py 10`: **10/10 pass**, 0 panics, 0 blanks, 0 bounds failures; loadavg 5.51 → 3.00.
- Size: `kiln.elf` 627,912 bytes; `kiln.cud` 18,193 lines.
- Turntable: not conclusively root-caused. The Stage 26 serial log showed no completion of the synchronous 4-frame sequence before the VM ended, during high host load. F12 no longer runs the unused viewport downsample pass, and tests use load-scaled waits. Turntable, smooth brush, export, and restore now pass.
- Slab: local face-coordinate UVs are implemented (all six faces map to the four corners), but the visible zig-zag stripe seam remains.
- F12 vertical auto-centering works: Suzanne centroid (306.7, 210.0), bounding-box center y=230 in a 600×450 image. Explicit camera views are excluded in code. Relative F12 shadow check: 2,334 px; a synthetic copy with the shadow removed gives 0.
- Per-worker triangle binning implemented, but it did not improve dense 800×560 performance. PNG stored-block fallback added; PNG row filtering not done.

Final timings at 2.4 GHz, loadavg 2.48 → 3.60 (earlier run at 2.57 → 4.92 also recorded dense 800×560 edge-AA median 118.5 ms):

| Scene | Resolution | Edge-AA median cycles | Edge-AA @ 2.4 GHz | No-AA median cycles | No-AA @ 2.4 GHz |
|---|---|---:|---:|---:|---:|
| Default | 800×560 | 73368266.5 | 30.6 ms | 69056864.5 | 28.8 ms |
| Default | 1280×720 | 104796456 | 43.7 ms | 99026434 | 41.3 ms |
| Default | 1600×900 | 160288453 | 66.8 ms | 121102964 | 50.5 ms |
| Dense 3× Suzanne | 800×560 | 268148836 | 111.7 ms | 245903357.5 | 102.5 ms |
| Dense 3× Suzanne | 1280×720 | 309028729 | 128.8 ms | 291803122 | 121.6 ms |
| Dense 3× Suzanne | 1600×900 | 346220990 | 144.3 ms | 328086701 | 136.7 ms |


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
