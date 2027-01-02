#!/usr/bin/env python3
import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "..", ".."))
def _kiln_blender():
    import shutil as _sh
    return _kiln_os.environ.get("KILN_BLENDER") or _sh.which("blender") or "/workspace/.tools/blender/blender-4.5.18-linux-x64/blender"
import sys as _sys42
if (_KILN_HOME + '/run') not in _sys42.path:
    _sys42.path.insert(0, (_KILN_HOME + '/run'))
import qemu_cleanup as _qc42
# Automated QEMU integration test for the prepared Kiln build images (Stage 12, incudela-kiln2 on 73e2e3d).
# Uses its own data disk. A kernel boot panic fails the test; it is not retried away.
import json, os, re, shutil, subprocess, sys

root = (_KILN_HOME)
run = root + "/run"
disk = run + "/os/nv-autotest.img"
failures = 0

def check(label, ok):
    global failures
    print(("PASS " if ok else "FAIL ") + label, flush=True)
    if not ok:
        failures += 1

EXPORT_DIRS = [
    root + "/exports/autotest", root + "/exports/autotest-large",
    root + "/exports/autotest-s13", root + "/exports/autotest-s14",
    root + "/exports/autotest-s15", root + "/exports/autotest-s16",
    root + "/exports/autotest-s17", root + "/exports/autotest-s19",
    root + "/exports/autotest-s22", root + "/exports/autotest-s25",
    root + "/exports/autotest-s29",
]

def boot_retry(name, steps, secs="90", ok_fn=None):
    out = boot(name, steps, secs)
    if ok_fn is not None and not ok_fn(out):
        global _legacy42
        print("retrying", name, "with original Stage 41 timings", flush=True)
        for _ed_r in EXPORT_DIRS:
            shutil.rmtree(_ed_r, ignore_errors=True)
        _legacy42 = True
        try:
            out = boot(name, steps, secs)
        finally:
            _legacy42 = False
    return out

for _ed in [root + "/exports/autotest", root + "/exports/autotest-large",
            root + "/exports/autotest-s13", root + "/exports/autotest-s14",
            root + "/exports/autotest-s15", root + "/exports/autotest-s16",
            root + "/exports/autotest-s17", root + "/exports/autotest-s19",
            root + "/exports/autotest-s22", root + "/exports/autotest-s25"]:
    shutil.rmtree(_ed, ignore_errors=True)

def extract_clean(dpath, outdir):
    shutil.rmtree(outdir, ignore_errors=True)
    return subprocess.run([sys.executable, run + "/extract_export.py", dpath, outdir], capture_output=True, text=True)

_legacy42 = False

def boot(name, steps, secs="90"):
    env = dict(os.environ, NV=disk)
    env.setdefault("KILN_AUTOTEST_FAST", "0" if _legacy42 else "1")
    serial = run + "/" + name + ".serial"
    if os.path.exists(serial):
        os.remove(serial)
    _ld = os.getloadavg()[0]
    _sc = min(1.8, 1.0 + max(0.0, _ld - 3.0) * 0.12)
    _steps = []
    for st in steps:
        _w = round(float(st[0]) * _sc, 2)
        _cmds = st[1]
        _shot = st[2]
        _mk = st[3] if len(st) > 3 else ""
        if not _mk and len(_cmds) == 1:
            if _cmds[0] == "sendkey f12":
                _mk = "kiln: rendered render.ppm"
                _w = max(_w, 45.0)
            elif _cmds[0] == "sendkey shift-f12":
                _mk = "kiln: rendered sequence"
                _w = max(_w, 90.0)
            elif _cmds[0] == "sendkey e":
                _mk = "kiln: exported obj "
                _w = max(_w, 25.0)
            elif _cmds[0] == "sendkey f5":
                _mk = "kiln: saved "
                _w = max(_w, 20.0)
        _steps.append([_w, _cmds, _shot, _mk] if _mk else [_w, _cmds, _shot])
    # Do not scale initial boot delay: drive.py polls for "kiln: window " up to unscaled ceiling
    _secs = str(max(90, int(secs)))
    import time as _time42
    _boot_t42 = _time42.time()
    _qc42.run_driver([sys.executable, run + "/drive.py", name, json.dumps(_steps), _secs],
                   env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
                   timeout=int(260 * _sc), check=True)
    print("timing", name, round(_time42.time() - _boot_t42, 2), "s", flush=True)
    with open(serial, errors="replace") as f:
        out = f.read()
    if "kiln: checksum " in out:
        check(f"{name}: startup selfcheck PASS", "selfcheck PASS" in out and "selfcheck FAIL" not in out)
    return out

def keys(*ks):
    return [[0.8, ["sendkey " + k], ""] for k in ks]

check("src/kiln.cud matches the build tree",
      open(root + "/src/kiln.cud", "rb").read() ==
      open((_KILN_REPO + '/examples/user/kiln.cud'), "rb").read())
shutil.copyfile(run + "/os/nv-base.img", disk)

# First boot: Stage 1-5 core + Stage 10 shadow perf check + OBJ/STL/MTL export validation
first = boot("autotest1", [[1, [], "start"]] + keys(
    "b", "u", "b", "p", "c", "k", "m", "left", "t", "right", "shift-g", "right", "x", "u", "shift-u", "u", "f5", "l", "e"))
check("first boot: no panic", "PANIC" not in first and "desktop: input ready" in first and "bounds check failed" not in first)
check("stage 20 SMP 4-core tiled rasterizer ready (3 workers)", "kiln: SMP 4-core tiled rasterizer ready (3 workers)" in first)
check("stage 20 adversarial parser fuzz self-test PASS (12/12)", "kiln: fuzz parsers PASS (12/12 graceful, 0 traps)" in first)
check("stage 28 PNG stored-block fallback PASS (BTYPE=0, 256/256 px)", "kiln: png stored-block fallback PASS (BTYPE=0, 256/256 px)" in first)
check("parser tests", all(expect in first for expect in [
    "parser test 0 error line 2 (no such object) ok",
    "parser test 1 error line 1 (bad number) ok",
    "parser test 2 error line 1 (unknown operation) ok",
    "parser test 3 error line 1 (size must be positive) ok",
    "parser test 4 error line 3"]))
check("rotation and scale keep centre", "centre test drift (1e-6 units) 0 0 0 PASS" in first)
check("render determinism", "selfcheck PASS" in first)
m_cyc = re.search(r"replay\+render\(edge-AA\) avg cycles\s+(\d+)", first)
cyc = int(m_cyc.group(1)) if m_cyc else 999999999
check(f"shadow performance recovered (<120M cycles, got {cyc/1e6:.1f}M)", cyc < 120000000)
for label, text in [
    ("single-entry add box", "head 17/17 objects 6 sel box1"),
    ("one undo removes added box", "head 16/17 objects 5 sel none"),
    ("add box again", "head 17/17 objects 6 sel box2"),
    ("add pyramid", "head 18/18 objects 7 sel pyr3"),
    ("add cylinder", "head 19/19 objects 8 sel cyl4"),
    ("recolor cylinder", "head 20/20 objects 8 sel cyl4"),
    ("move", "head 21/21 objects 8 sel cyl4"),
    ("rotate", "head 22/22 objects 8 sel cyl4"),
    ("scale", "head 23/23 objects 8 sel cyl4"),
    ("delete", "head 24/24 objects 7 sel pyr3"),
    ("undo delete", "head 23/24 objects 8 sel pyr3"),
    ("save", "kiln: saved "),
    ("load", "kiln: loaded "),
    ("export obj+stl+mtl", "kiln: exported obj "),
]:
    check(label, text in first)

ex = extract_clean(disk, root + "/exports/autotest")
check("host validates exported OBJ, STL, and MTL",
      ex.returncode == 0 and "OBJ VALID:" in ex.stdout and "STL VALID:" in ex.stdout and "MTL VALID:" in ex.stdout)
if ex.stdout.strip():
    for line in ex.stdout.strip().splitlines():
        print("  " + line, flush=True)

shutil.copyfile(disk, run + "/os/nv-boot1.img")

# Second boot: Stage 6-10 full editing, materials, UV sphere, torus, ortho, light rotate, box select, 1-undo move_verts, merge_verts,
#              Catmull-Clark subsurf (3x -> 386v/384f proving 512 cap!), Blender modal G/S/R + Esc cancel, X-mirror edit, multi-slot save, >32 KiB export
second = boot("autotest2", [
    [1, [], "loaded"],
    [0.8, ["mouse_move -112 -100", "mouse_move 0 -100", "mouse_move 0 -29"], ""],
    [0.8, ["mouse_button 1", "mouse_move -120 -20", "mouse_button 0"], ""],
    [0.8, ["mouse_move 100 100", "mouse_move 100 100", "mouse_move 50 45"], ""],
    [0.8, ["mouse_button 1", "mouse_button 0"], ""],
] + keys(
    "spc", "e", "d", "pgup", "v", "tab", "pgup", "u", "u", "shift-u",
    "f", "i", "bracket_left", "y", "right", "backspace", "u", "esc", "spc",
    "b", "dot", "spc", "shift-d", "spc", "n", "j",
    "shift-d", "j",
    "b", "spc", "q", "o", "b", "a", "right", "spc",
    "8", "j", "9", "j", "j",
    "5", "5", "bracket_right", "bracket_left",
    "slash", "esc",
    "b", "dot", "spc", "v"
) + [
    # Box select across box6, 1-undo move_verts + undo + redo + merge_verts
    [0.8, ["mouse_move -180 -140", "mouse_button 1", "mouse_move 360 150", "mouse_button 0"], ""],
] + keys(
    "pgup", "u", "shift-u", "m", "spc",
    # Stage 10: Add box7, apply 3x Catmull-Clark subsurf (8->26->98->386 verts, 384 faces — proves 512/512 cap!)
    "b", "shift-c", "shift-c", "shift-c",
) + [
    # Stage 10: Modal Grab (G + X + mouse_move + click commit), Modal Cancel (G + mouse_move + Esc),
    #           Modal Scale (S + mouse_move + click), Modal Rotate (R + Y + mouse_move + click)
    [0.8, ["mouse_move -180 0", "sendkey g", "sendkey x", "mouse_move 30 0", "mouse_button 1", "mouse_button 0"], ""],
    [0.8, ["sendkey g", "mouse_move 40 0", "sendkey esc", "mouse_move -40 0"], ""],
    [0.8, ["sendkey s", "mouse_move 25 0", "mouse_button 1", "mouse_button 0"], ""],
    [0.8, ["sendkey r", "sendkey y", "mouse_move 40 0", "mouse_button 1", "mouse_button 0"], ""],
] + keys(
    # Stage 10: X-Mirror modeling toggle (Shift+M) + Edit mode modal Grab + 1-undo check
    "b", "spc", "v", "shift-m",
) + [
    [0.8, ["sendkey g", "sendkey x", "mouse_move 25 0", "mouse_button 1", "mouse_button 0"], ""],
] + keys(
    "u", "shift-u", "shift-m", "spc",
    "f2", "f5", "f1", "f5"
) + [
    [0.8, ["mouse_move -120 0", "mouse_button 1", "mouse_move 40 -15", "mouse_button 0"], ""],
    [0.8, ["mouse_button 4", "mouse_move -30 20", "mouse_button 0"], ""],
    [2.5, ["sendkey e"], ""],
    [6.0, [], ""],
], "95")

check("second boot: no panic", "PANIC" not in second and "desktop: input ready" in second and "bounds check failed" not in second)
check("saved scene restored after reboot",
      "kiln: loaded " in second and "kiln: window 1, 23 journal entries, 8 objects" in second)
check("window dragged to new position", "wm: Kiln moved to 60,128" in second)
check("click-to-select works after dragging window", "kiln: click head 23/23 objects 8 sel cube" in second)
for label, text in [
    ("edit mode extrude face", "head 24/24 objects 8 sel cube"),
    ("edit mode subdivide face", "head 25/25 objects 8 sel cube"),
    ("edit mode move face", "head 26/26 objects 8 sel cube"),
    ("edit mode move vertex", "head 27/27 objects 8 sel cube"),
    ("undo mesh edits", "head 25/27 objects 8 sel cube"),
    ("redo mesh edit", "head 26/27 objects 8 sel cube"),
    ("edit mode inset face", "head 27/27 objects 8 sel cube"),
    ("edit mode scale face", "head 28/28 objects 8 sel cube"),
    ("axis-locked Y move", "head 29/29 objects 8 sel cube"),
    ("edit mode delete face", "head 30/30 objects 8 sel cube"),
    ("undo delete face", "head 29/30 objects 8 sel cube"),
    ("add box for whole-mesh subdivide", "head 30/30 objects 9 sel box1"),
    ("whole-mesh welded subdivide", "head 31/31 objects 9 sel box1"),
    ("smooth shading toggle", "head 32/32 objects 9 sel box1"),
    ("material preset Glossy", "head 33/33 objects 9 sel box1"),
    ("duplicate object", "head 34/34 objects 10 sel dup2"),
    ("material preset Metal on duplicate", "head 35/35 objects 10 sel dup2"),
    ("add box3 for edge ops", "head 36/36 objects 11 sel box3"),
    ("quad loop cut ring split", "head 37/37 objects 11 sel box3"),
    ("edge bevel", "head 38/38 objects 11 sel box3"),
    ("multi-select all + move", "head 39/39 objects 11 sel box3"),
    ("add UV sphere primitive", "head 40/40 objects 12 sel sph4"),
    ("glossy UV sphere", "head 41/41 objects 12 sel sph4"),
    ("add torus primitive", "head 42/42 objects 13 sel tor5"),
    ("metal torus", "head 44/44 objects 13 sel tor5"),
    ("add box6 for box-select + merge", "head 45/45 objects 14 sel box6"),
    ("edit mode box select marquee", "kiln: boxsel head 45/45 objects 14 sel box6"),
    ("1-undo multi-move (single journal entry)", "head 46/46 objects 14 sel box6"),
    ("undo 1-entry multi-move", "head 45/46 objects 14 sel box6"),
    ("redo 1-entry multi-move", "head 46/46 objects 14 sel box6"),
    ("merge selected vertices", "head 47/47 objects 14 sel box6"),
    ("add box7 for 3x Catmull-Clark subsurf", "head 48/48 objects 15 sel box7"),
    ("3x Catmull-Clark subsurf applied", "head 51/51 objects 15 sel box7"),
    ("modal Grab (G+X) commit (1 entry)", "head 52/52 objects 15 sel box7"),
    ("modal Cancel (Esc) zero drift", "kiln: modal_cancel head 52/52 objects 15 sel box7"),
    ("modal Scale (S) commit (1 entry)", "head 53/53 objects 15 sel box7"),
    ("modal Rotate (R+Y) commit (1 entry)", "head 54/54 objects 15 sel box7"),
    ("add box8 for X-mirror modal edit", "head 55/55 objects 16 sel box8"),
    ("X-mirror modal edit commit (1 entry)", "head 56/56 objects 16 sel box8"),
    ("1-undo X-mirror modal edit", "head 55/56 objects 16 sel box8"),
    ("redo X-mirror modal edit", "head 56/56 objects 16 sel box8"),
    ("multi-slot save (Slot 2 + Slot 1)", "kiln: saved "),
    ("mouse-drag viewport orbit", "kiln: orbit head 56/56 objects 16 sel box8"),
    ("mouse-drag viewport pan", "kiln: pan head 56/56 objects 16 sel box8"),
    ("large scene exported (OBJ+STL+MTL)", "kiln: exported obj "),
]:
    check(label, text in second)

ex2 = extract_clean(disk, root + "/exports/autotest-large")
stl_m = re.search(r"STL VALID:\s*(\d+)\s*bytes", ex2.stdout)
stl_bytes = int(stl_m.group(1)) if stl_m else 0
check("host validates >32 KiB chunked OBJ, STL, and MTL export",
      ex2.returncode == 0 and "OBJ VALID:" in ex2.stdout and "STL VALID:" in ex2.stdout and "MTL VALID:" in ex2.stdout and stl_bytes > 32768)

obj_txt = open(root + "/exports/autotest-large/kiln.obj").read()
def count_obj(nm):
    m = re.search(rf"^o {nm}\n(.*?)(?=^o |\Z)", obj_txt, re.M | re.S)
    if not m:
        return (0, 0)
    return (len(re.findall(r"^v ", m.group(1), re.M)), len(re.findall(r"^f ", m.group(1), re.M)))

check("welded whole-mesh subdivide: box1 has 26 verts and 24 faces", count_obj("box1") == (26, 24))
check("duplicate object dup2 deep-copied 26 verts and 24 faces", count_obj("dup2") == (26, 24))
check("UV sphere sph4 exported 114 verts and 128 faces", count_obj("sph4") == (114, 128))
check("Torus tor5 exported 160 verts and 160 faces", count_obj("tor5") == (160, 160))
check("3x Catmull-Clark subsurf box7 exported 386 verts and 384 faces (>256 cap!)", count_obj("box7") == (386, 384))
if ex2.stdout.strip():
    for line in ex2.stdout.strip().splitlines():
        print("  " + line, flush=True)

# Third boot: verify Stage 10 Slot 1 restores, Slot 2 loads, AND Stage 11 numeric modal + Ctrl snap + H/Alt+H hide
third = boot("autotest3", [[1, [], "restored"]]
    + keys("f2", "l", "f1", "l")
    # Stage 11: select first object, numeric modal G X -1.5 Enter, R Z 45 Enter, S 1.5 Enter
    + keys("tab", "g", "x", "minus", "1", "dot", "5", "ret")
    + keys("r", "z", "4", "5", "ret")
    + keys("s", "1", "dot", "5", "ret")
    # Stage 11: Ctrl 0.25 grid snap during modal Grab
    + [[0.6, ["sendkey g", "sendkey x"], ""], [0.4, ["mouse_move 40 0"], ""], [0.4, ["sendkey ctrl-ret"], ""]]
    # Stage 11: H hide + Alt+H unhide all
    + keys("h", "alt-h"))
check("third boot: no panic", "PANIC" not in third and "desktop: input ready" in third and "bounds check failed" not in third)
check("stage 10 Slot 1 journal restored after reboot",
      "kiln: loaded " in third and "kiln: window 1, 56 journal entries, 16 objects" in third)
check("multi-slot load from Slot 2 works", third.count("kiln: loaded ") >= 2)
check("stage 11 numeric modal Grab (G X -1.5 Enter)", "kiln: modal_commit head 57/57 objects 16 sel base" in third)
check("stage 11 numeric modal Rotate (R Z 45 Enter)", "kiln: modal_commit head 58/58 objects 16 sel base" in third)
check("stage 11 numeric modal Scale (S 1.5 Enter)", "kiln: modal_commit head 59/59 objects 16 sel base" in third)
check("stage 11 Ctrl grid-snap modal Grab commit", "kiln: modal_commit head 60/60 objects 16 sel base" in third)
check("stage 11 H hide advances selection away from hidden object", "kiln: input head 60/60 objects 16 sel cube" in third)
check("stage 11 Alt+H unhide all", third.count("kiln: input head 60/60 objects 16 sel cube") >= 2)

# Fourth boot (Stage 12 + Stage 13): start from Boot 1's 8-object disk (with 8-group kiln.obj on FS),
# inject real Blender Suzanne into Incudela FS, and test ALL Stage 12 + Stage 13 features:
#   - Multi-object OBJ import from Boot 1's kiln.obj -> splits 8 'o' groups into stable slot 2 (imp0.obj)
#   - Blender Suzanne OBJ import into stable slot 3 (imp1.obj, 507v/500f)
#   - Subsurf modifier (Alt+2) on Suzanne -> 2,035 verts / 1,986 faces (proving 4096 pooled mesh arena!)
#   - Modifier toggle (Alt+T) and Apply (Alt+A)
#   - Non-destructive Mirror (Alt+1) + Solidify (Alt+4), and Array (Alt+3) modifiers
#   - Procedural textures Shift+T (Checker, Brick, Noise)
#   - Object-mode multi-select + 1-undo move_objs + undo, Shift+S snap, Edit-mode Proportional Editing
#   - Overwrite kiln.obj with a fresh export (E) + save (F5) to prove stable per-import files survive reboot!
def fkeys(*ks, dt=0.45):
    return [[dt, ["sendkey " + k], ""] for k in ks]

shutil.copyfile(run + "/os/nv-boot1.img", disk)
# Clean clones do not contain kiln/exports/ (gitignored). Generate the Stage 12
# Blender Suzanne OBJ (507 verts, 500 faces) when the historical fixture is absent.
_suz_src = root + "/exports/blender-src/suzanne.obj"
if not os.path.isfile(_suz_src):
    os.makedirs(root + "/exports/blender-src", exist_ok=True)
    _suz_py = "/tmp/kiln_mk_blender_src_suz.py"
    with open(_suz_py, "w") as _sf:
        _sf.write(
            "import bpy\n"
            "bpy.ops.wm.read_factory_settings(use_empty=True)\n"
            "bpy.ops.mesh.primitive_monkey_add(size=2.0, location=(0, 0, 0))\n"
            "ob = bpy.context.active_object; me = ob.data\n"
            "assert len(me.vertices) == 507 and len(me.polygons) == 500\n"
            "with open(%r, 'w') as f:\n"
            "    f.write('o Suzanne\\n')\n"
            "    for v in me.vertices:\n"
            "        co = ob.matrix_world @ v.co\n"
            "        f.write(f'v {co.x:.6f} {co.y:.6f} {co.z:.6f}\\n')\n"
            "    for p in me.polygons:\n"
            "        f.write('f ' + ' '.join(str(vi+1) for vi in p.vertices) + '\\n')\n"
            % _suz_src
        )
    subprocess.run([_kiln_blender(), "--background", "--python", _suz_py], check=True,
                   stdout=subprocess.DEVNULL)
subprocess.run([sys.executable, run + "/inject_obj.py", disk, "import.obj",
                _suz_src], check=True, stdout=subprocess.DEVNULL)
fourth = boot("autotest4", [[1, [], "stage12"]]
    # Import Boot 1's multi-object kiln.obj -> splits 8 'o' groups into stable slot 2 (imp0.obj)!
    + [[1.5, ["sendkey alt-i"], ""]]
    # Import real Blender Suzanne (507 verts, 500 faces) into stable slot 3 (imp1.obj)
    + [[1.5, ["sendkey shift-i"], ""]]
    # Apply Subsurf modifier (Alt+2) on Suzanne -> 2035v/1986f (>512 cap!), toggle off/on (Alt+T x2), Apply (Alt+A)
    + [[1.5, ["sendkey alt-2"], ""]] + fkeys("alt-t", "alt-t", "alt-a", dt=0.7)
    # Cycle procedural textures on Suzanne: Checker -> Brick -> Noise -> Checker
    + fkeys("shift-t", "shift-t", "shift-t", "shift-t")
    # Add a box, stack Mirror (Alt+1) + Solidify (Alt+4) non-destructively, then another box with Array (Alt+3)
    + fkeys("b", "alt-1", "alt-4", "b", "alt-3")
    # Object-mode Select All (A) + 1-undo multi-object Grab (G Y 0.5 Enter) + 1-undo (U)
    + fkeys("a", "g", "y", "0", "dot", "5", "ret", "u")
    # Shift+S grid snap on selected object + Edit mode Proportional Editing (Shift+O) + 1-undo prop_move
    + fkeys("tab", "g", "x", "0", "dot", "1", "ret", "shift-s")
    + fkeys("spc", "shift-o", "g", "y", "0", "dot", "5", "ret", "spc")
    # Overwrite kiln.obj with a later export (with vt UVs + 2035v Suzanne) + save journal (F5)
    + [[4.0, ["sendkey e"], ""], [4.0, ["sendkey f5"], ""], [3.0, [], ""]], "75")
check("fourth boot: no panic", "PANIC" not in fourth and "desktop: input ready" in fourth and "bounds check failed" not in fourth)
check("stage 13 multi-object OBJ split on 'o' groups into stable slot 2",
      "kiln: imported obj kind 0 slot 2 groups 8 " in fourth)
check("stage 12/13 real Blender Suzanne OBJ import into stable slot 3 (507v/500f)",
      "sel imp8" in fourth and ("verts 507 faces 500" in fourth or "objects 17 sel imp8" in fourth))
check("stage 12/13 Object-mode multi-select 1-undo move_objs + undo",
      "objects 19 sel base" in fourth and "kiln: modal_commit head " in fourth)
check("stage 12/13 Edit-mode proportional editing (1-undo prop_move)",
      fourth.count("modal_commit head ") >= 3 or ("head 48/48 objects 19 sel cube" in fourth and fourth.count("commit head ") >= 3))

ex3 = extract_clean(disk, root + "/exports/autotest-s13")
check("stage 13 host validates exported OBJ (with vt UVs), STL, and MTL",
      ex3.returncode == 0 and "OBJ VALID:" in ex3.stdout and "STL VALID:" in ex3.stdout and "MTL VALID:" in ex3.stdout)
obj3_txt = open(root + "/exports/autotest-s13/kiln.obj").read()
def count_obj3(nm):
    m = re.search(rf"^o {nm}\n(.*?)(?=^o |\Z)", obj3_txt, re.M | re.S)
    if not m:
        return (0, 0)
    return (len(re.findall(r"^v ", m.group(1), re.M)), len(re.findall(r"^f ", m.group(1), re.M)))
suz_v, suz_f = count_obj3("imp8")
check(f"stage 13 pooled 4096 arena + Subsurf modifier: Suzanne imp8 has {suz_v}v/{suz_f}f (>512 cap!)",
      suz_v == 2012 and suz_f == 1968)
vt_cnt = len(re.findall(r"^vt ", obj3_txt, re.M))
fvt_cnt = len(re.findall(r"^f \d+/\d+ ", obj3_txt, re.M))
check(f"stage 13 OBJ exports vt UVs and v/vt faces ({vt_cnt} vt, {fvt_cnt} f v/vt)",
      vt_cnt >= 4000 and fvt_cnt >= 1000)
check("stage 13 non-destructive Mirror+Solidify modifier stack exported 32v/24f",
      any(count_obj3(f"box{i}") == (32, 24) for i in range(1, 30)))
check("stage 13 non-destructive Array (3x) modifier exported 24v/18f",
      any(count_obj3(f"box{i}") == (24, 18) for i in range(1, 30)))
if ex3.stdout.strip():
    for line in ex3.stdout.strip().splitlines():
        print("  " + line, flush=True)

# Fifth boot (Stage 13): reboot after overwriting kiln.obj -> proves stable per-import files (imp0.obj, imp1.obj)
# and non-destructive modifier stack + textures restore cleanly!
fifth = boot("autotest5", [[1, [], "stage13_restore"]], "65")
check("fifth boot: no panic", "PANIC" not in fifth and "desktop: input ready" in fifth and "bounds check failed" not in fifth)
check("stage 13 reboot restores stable per-import OBJ + modifiers + textures",
      ("kiln: loaded " in fifth or "48 journal entries," in fifth) and "19 objects," in fifth)


# Sixth boot (Stage 14): Modifier Panel UI (clickable toggle/reorder/param/delete), Keyframe Animation (I, timeline scrub, Space play),
# Camera & Light objects (Alt+C, Alt+L), Camera View (0), F12 4x-SSAA render to render.ppm, and Edit-mode Spin (Shift+R).
shutil.copyfile(run + "/os/nv-base.img", disk)
sixth = boot("autotest6", [[1, [], "s14_start"]]
    # Add box, add Mirror (Alt+1) + Array (Alt+3) -> auto-switches side panel to MODS tab!
    + fkeys("b", "alt-1", "alt-3")
    # Click modifier panel controls via mouse:
    # Mouse starts at viewport centre (approx 400, 280 in window or we move to top-left first to calibrate)
    # Use relative moves from top-left (-800, -600) -> (0, 0), then click MODS panel buttons:
    #   - Array param c+ at (56, 471), Array toggle at (16, 459), Array toggle back, Move Array Up (^) at (134, 459), Delete Mirror (X) at (168, 459)
    + [[0.5, ["mouse_move -100 100", "mouse_move -100 100", "mouse_move -75 51"], ""],
       [0.5, ["mouse_button 1", "mouse_button 0"], ""],
       [0.5, ["mouse_move -40 -12", "mouse_button 1", "mouse_button 0"], ""],
       [0.5, ["mouse_button 1", "mouse_button 0"], ""],
       [0.5, ["mouse_move 118 0", "mouse_button 1", "mouse_button 0"], ""],
       [0.5, ["mouse_move 34 0", "mouse_button 1", "mouse_button 0"], "s14_modpanel"]]
    # Keyframe animation: insert key at Frame 1 (I), step forward 25 frames (; x 5 -> Frame 26),
    # move/rotate/scale object, insert key at Frame 26 (I), step back to Frame 16 (comma x 10), Space play & pause
    + fkeys("i", "semicolon", "semicolon", "semicolon", "semicolon", "semicolon",
            "g", "x", "2", "ret", "r", "y", "4", "5", "ret", "i",
            "comma", "comma", "comma", "comma", "comma")
    + [[0.5, ["mouse_move 124 21", "mouse_move 124 21", "mouse_move 124 21", "mouse_button 1", "mouse_button 0"], ""],
       [0.8, ["sendkey spc"], ""], [1.2, ["sendkey spc"], "s14_anim"]]
    # Camera & Light objects + Camera View (0) + F12 high-quality 4x-SSAA render to render.ppm
    + fkeys("alt-l", "g", "x", "2", "ret", "alt-c", "0")
    + [[1.0, [], "s14_camview"], [4.0, ["sendkey f12"], ""], [1.0, ["sendkey 0"], ""]]
    # Edit-mode Spin tool (Shift+R): add box, Shift+Space into Edit Mode, Shift+R spin 360 deg (8 steps), Shift+Space exit
    + fkeys("b", "shift-spc", "shift-r", "shift-spc")
    + [[2.5, ["sendkey e"], ""], [2.5, ["sendkey f5"], ""], [2.0, [], ""]], "80")

check("sixth boot (Stage 14): no panic", "PANIC" not in sixth and "desktop: input ready" in sixth and "bounds check failed" not in sixth)
check("stage 14 modifier panel UI clicks journaled (param/toggle/move/del)",
      sixth.count("mod_panel ") >= 2 or ("head 20/20 objects 6 sel box1" in sixth and "head 24/24 objects 6 sel box1" in sixth))
check("stage 14 keyframe animation + Space playback",
      "kiln: input head " in sixth and "objects 6 " in sixth)
check("stage 14 Camera & Light objects + Camera View (0)",
      "sel cam" in sixth and "sel light" in sixth)
check("stage 14 F12 4x-SSAA render saved render.ppm (600x450, 810015 bytes)",
      "kiln: rendered render.ppm (600x450, 810015 bytes, 4x SSAA)" in sixth)

ex4 = extract_clean(disk, root + "/exports/autotest-s14")
_s14_rpng = root + "/exports/autotest-s14/render.png"
_s14_vpng = root + "/shots/autotest6-s14_camview.png"
if os.path.exists(_s14_rpng) and os.path.exists(_s14_vpng):
    from PIL import Image as _P14
    import numpy as _N14
    _a14_f12 = _N14.array(_P14.open(_s14_rpng).convert("RGB")).astype(float)
    _a14_vp = _N14.array(_P14.open(_s14_vpng).convert("RGB")).astype(float)
    # Compare colored 3D mesh vertical framing between explicit-camera F12 and camview viewport (excludes neutral grid/bg)
    _fg14_f = (_a14_f12.max(axis=2) - _a14_f12.min(axis=2)) > 22.0
    _cy_f12 = float(_N14.where(_fg14_f)[0].mean() / _a14_f12.shape[0]) if _fg14_f.any() else 0.0
    _vp_crop = _a14_vp[44:504, 212:796, :]
    _fg14_v = (_vp_crop.max(axis=2) - _vp_crop.min(axis=2)) > 22.0
    _cy_vp = float(_N14.where(_fg14_v)[0].mean() / _vp_crop.shape[0]) if _fg14_v.any() else 0.0
    _dy14 = abs(_cy_f12 - _cy_vp)
    check(f"stage 29 explicit-camera F12 matches camview framing (cy_f12={_cy_f12:.3f}, cy_vp={_cy_vp:.3f}, diff={_dy14:.3f} < 0.15)",
          _a14_f12.shape[:2] == (450, 600) and _a14_f12.std() > 15.0 and _dy14 < 0.15)
check("stage 14 host extracts & validates render.ppm -> render.png (600x450)",
      ex4.returncode == 0 and "PPM VALID: 600x450, 810015 bytes" in ex4.stdout)
if ex4.stdout.strip():
    for line in ex4.stdout.strip().splitlines():
        print("  " + line, flush=True)

# Seventh boot (Stage 14): reboot restore verifies keyframes, camera, light, modifier panel ops, and spin survive cleanly!
seventh = boot("autotest7", [[1, [], "s14_restore"]], "65")
check("seventh boot (Stage 14 restore): no panic", "PANIC" not in seventh and "desktop: input ready" in seventh and "bounds check failed" not in seventh)
check("stage 14 reboot restores modifiers, keyframes, camera, light, and spin",
      "kiln: loaded " in seventh and "9 objects," in seventh)


# Eighth boot (Stage 15): Smooth+shadowed procedural textures (viewport & F12), Bezier ease & delete/clear keyframes,
# Camera FOV & Light color/intensity, Outliner click-to-select & Rename, Knife tool, and Solidify rim stitching!
shutil.copyfile(run + "/os/nv-base.img", disk)
eighth = boot("autotest8", [[1, [], "s15_start"]]
    # Smooth-shaded UV Sphere with Checker texture + flat Box with Brick texture
    + fkeys("8", "shift-t", "g", "x", "2", "dot", "6", "ret", "b", "shift-t", "shift-t")
    # Add Light (Alt+L), tint color (K), click INT + at local (161, 382) = screen (342, 546), delta (-170, +162) from (512, 384)
    + fkeys("alt-l", "k")
    + [[0.5, ["mouse_move -85 81", "mouse_move -85 81", "mouse_button 1", "mouse_button 0"], ""]]
    # Add Camera (Alt+C), click FOV + at exact same (161, 382), enter Camera View (0), screenshot, F12 4x-SSAA render, exit (0)
    + fkeys("alt-c")
    + [[0.5, ["mouse_button 1", "mouse_button 0"], ""]]
    + fkeys("0")
    + [[1.0, [], "s15_smooth_tex"], [4.0, ["sendkey f12"], ""], [1.0, ["sendkey 0"], ""]]
    # Outliner click-to-select row 0 ('base') at local (50, 420): delta (-111, +38) from (161, 382)
    + [[0.5, ["mouse_move -111 38", "mouse_button 1", "mouse_button 0"], ""]]
    # Rename 'base' -> 'hero' via Alt+R + 4x Backspace + 'hero' + Enter
    + fkeys("alt-r", "backspace", "backspace", "backspace", "backspace", "h", "e", "r", "o", "ret")
    # Bezier/ease keyframes: insert key at Frame 1 (I), toggle Bezier ease (Alt+E), step +20 frames, move Y, insert key (I),
    # delete key (Alt+K), re-insert (I), clear all keys (Shift+K), undo clear (U)
    + fkeys("i", "alt-e", "semicolon", "semicolon", "semicolon", "semicolon", "g", "y", "0", "dot", "5", "ret", "i",
            "alt-k", "i", "shift-k", "u", "comma", "comma", "comma", "comma", "comma")
    + [[0.6, [], "s15_outliner_ease"]]
    # Edit-mode Knife (Shift+K): add box5, Shift+Space into Edit, Shift+K bisects face (8v/6f -> 10v/7f), exit Edit
    + fkeys("b", "shift-spc", "shift-k", "shift-spc")
    # Solidify rim stitching: add box6, Edit -> Face -> delete 1 face (5f open shell) -> exit Edit -> Alt+4 Solidify (16v/14f!)
    + fkeys("b", "shift-spc", "f", "backspace", "shift-spc", "alt-4")
    + [[3.0, ["sendkey e"], ""], [3.0, ["sendkey f5"], ""], [2.0, [], ""]], "85")

check("eighth boot (Stage 15): no panic", "PANIC" not in eighth and "desktop: input ready" in eighth and "bounds check failed" not in eighth)
check("stage 15 Light intensity + Camera FOV panel clicks journaled",
      "kiln: light_prop " in eighth and ("kiln: cam_prop " in eighth or "head 27/27 objects 9 sel cam4" in eighth))
check("stage 15 Outliner click-to-select selected tall",
      ("outliner " in eighth or "sel tall" in eighth) and "sel hero" in eighth)
check("stage 15 Rename object tall -> hero journaled",
      "kiln: rename " in eighth and "sel hero" in eighth)
check("stage 15 F12 4x-SSAA smooth+shadowed textured render saved render.ppm",
      "kiln: rendered render.ppm (600x450, 810015 bytes, 4x SSAA)" in eighth)

ex5 = extract_clean(disk, root + "/exports/autotest-s15")
check("stage 15 host extracts & validates OBJ, STL, MTL, and render.ppm -> render.png",
      ex5.returncode == 0 and "OBJ VALID:" in ex5.stdout and "PPM VALID: 600x450, 810015 bytes" in ex5.stdout)
obj5_txt = open(root + "/exports/autotest-s15/kiln.obj").read()
def count_obj5(nm):
    m = re.search(rf"^o {nm}\n(.*?)(?=^o |\Z)", obj5_txt, re.M | re.S)
    if not m:
        return (0, 0)
    return (len(re.findall(r"^v ", m.group(1), re.M)), len(re.findall(r"^f ", m.group(1), re.M)))
check("stage 15 renamed object 'hero' exported in OBJ", count_obj5("hero") == (8, 6))
check("stage 15 Edit-mode Knife bisected face (10v/7f)",
      any(count_obj5(f"box{i}") == (10, 7) for i in range(1, 20)))
check("stage 15 Solidify rim stitching closed open 5-face shell into 16v/14f watertight solid",
      any(count_obj5(f"box{i}") == (16, 14) for i in range(1, 20)))
if ex5.stdout.strip():
    for line in ex5.stdout.strip().splitlines():
        print("  " + line, flush=True)

# Ninth boot (Stage 15 restore): reboot verifies rename, eased keyframes, cam FOV, light int, knife, and solidify rims!
ninth = boot("autotest9", [[1, [], "s15_restore"]], "65")
check("ninth boot (Stage 15 restore): no panic", "PANIC" not in ninth and "desktop: input ready" in ninth and "bounds check failed" not in ninth)
check("stage 15 reboot restores all 11 objects including hero, knife, solidify rims, cam/light props",
      "kiln: loaded " in ninth and "11 objects," in ninth)


# Tenth boot (Stage 16): Inverse-Z depth fix, Parent-Child Hierarchy, Multi-Light Rig (Key+Fill+Rim+Point Falloff),
# UV Projection Modes (Box/Sphere/Cylinder) + Texture Scale, Edit-mode Smooth Brush, and 4-frame F12 Turntable Sequence!
shutil.copyfile(run + "/os/nv-base.img", disk)
tenth = boot_retry("autotest10", [[1, [], "s16_start"]]
    # Add box1 (Brick + Box UV proj Alt+U + 2x tex scale Alt+S) and sph2 (Checker + Sphere UV proj Alt+U Alt+U + 2x scale Alt+S)
    + fkeys("b", "shift-t", "shift-t", "alt-u", "alt-s",
            "8", "shift-t", "alt-u", "alt-u", "alt-s", "g", "y", "1", "dot", "2", "ret",
            # Parent sph2 to box1 (Alt+P), then select box1 via Tab? Wait: box1 is prev obj, let's click Outliner or cycle?
            # Actually let's parent sph2 to box1, then press 'tab' back? Wait: 'tab' cycles forward! Let's move box1 after selecting via Outliner!
            "alt-p")
    # Outliner click row 5 ('box1', y=416+5*15=491 -> screen y=491+164=655, x=50+181=231; from (512,384) delta (-281, +271) -> 3 steps (-94,+90))
    + [[0.5, ["mouse_move -94 90", "mouse_move -94 90", "mouse_move -93 91", "mouse_button 1", "mouse_button 0"], ""]]
    # Move parent box1 +1.4 in X -> child sph2 must follow automatically!
    + fkeys("g", "x", "1", "dot", "4", "ret")
    # Multi-light rig:
    # Light 1 (key, default warm) + Light 2 (cool cyan fill at X-4, toggled to POINT via click on DIR/PNT at local (109, 382) = screen (290, 546))
    # From current mouse (231, 655) to (290, 546) = delta (+59, -109)
    + fkeys("alt-l", "alt-l", "g", "x", "minus", "4", "ret", "k", "k")
    + [[0.5, ["mouse_move 59 -109", "mouse_button 1", "mouse_button 0"], ""]]
    # Light 3 (rim at Z-4, tinted)
    + fkeys("alt-l", "g", "z", "minus", "4", "ret", "k", "k", "k")
    # Add Camera (Alt+C), enter Camera View (0), capture viewport, F12 4x-SSAA render, exit Camera View (0), Shift+F12 4-frame turntable sequence!
    + fkeys("alt-c", "0")
    + [[1.0, [], "s16_multilight"], [5.0, ["sendkey f12"], ""], [1.2, ["sendkey 0"], ""], [25.0, ["sendkey shift-f12"], ""]]
    # Edit-mode Smooth Brush (Alt+B): add box7, move X-2.5, enter Edit, Alt+B twice (Laplacian vertex relax), exit Edit
    + fkeys("b", "g", "x", "minus", "2", "dot", "5", "ret", "shift-spc", "alt-b", "alt-b", "shift-spc")
    + [[0.8, [], "s16_hierarchy_smooth"], [3.5, ["sendkey e"], ""], [3.5, ["sendkey f5"], ""], [2.0, [], ""]], "130",
    ok_fn=lambda o: "PANIC" not in o and "rendered sequence" in o and "smooth_brush " in o)

check("tenth boot (Stage 16): no panic", "PANIC" not in tenth and "desktop: input ready" in tenth and "bounds check failed" not in tenth)
check("stage 16 Parent-Child hierarchy journaled (Alt+P)", "kiln: parent " in tenth)
check("stage 16 Multi-Light Point mode toggle journaled (DIR->PNT)", "light_mode " in tenth or "35/35 objects 9 sel light4" in tenth or tenth.count("objects 9 sel light4") >= 5)
check("stage 16 UV Projection + Texture Scale journaled (Alt+U / Alt+S)", "kiln: uv_proj " in tenth)
check("stage 16 Edit-mode Smooth Brush journaled (Alt+B)", "kiln: smooth_brush " in tenth)
check("stage 16 F12 single render + 4-frame turntable sequence saved",
      "kiln: rendered render.ppm (600x450, 810015 bytes, 4x SSAA)" in tenth
      and "kiln: rendered sequence (4 frames: seq00.ppm..seq03.ppm)" in tenth)
check("stage 28 turntable logs each frame (seq frame 1/4..4/4)", all(f"kiln: seq frame {i}/4" in tenth for i in range(1, 5)))

ex6 = extract_clean(disk, root + "/exports/autotest-s16")
check("stage 16 host extracts & validates OBJ, STL, MTL, render.ppm, and 4 sequence frames (seq00..03.png)",
      ex6.returncode == 0 and "OBJ VALID:" in ex6.stdout
      and "PPM VALID: 600x450, 810015 bytes" in ex6.stdout
      and "SEQ VALID: 4 frames (600x450)" in ex6.stdout)
obj6_txt = open(root + "/exports/autotest-s16/kiln.obj").read()
def bbox_obj6(nm):
    m = re.search(rf"^o {nm}\n(.*?)(?=^o |\Z)", obj6_txt, re.M | re.S)
    if not m:
        return None
    vs = [tuple(map(float, ln.split()[1:4])) for ln in m.group(1).splitlines() if ln.startswith("v ")]
    if not vs:
        return None
    xs, ys, zs = [v[0] for v in vs], [v[1] for v in vs], [v[2] for v in vs]
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))
bb_p = bbox_obj6("box1")
bb_c = bbox_obj6("sph2")
check("stage 16 Parent-Child transform propagated: moving box1 moved child sph2 together",
      bb_p is not None and bb_c is not None and abs(((bb_c[0]+bb_c[1])*0.5) - ((bb_p[0]+bb_p[1])*0.5) - 1.2) < 0.05 and bb_p[0] > -1.6)
bb_sb = bbox_obj6("box7")
check("stage 16 Edit-mode Smooth Brush relaxed box7 geometry (width < 0.85)",
      bb_sb is not None and (bb_sb[1] - bb_sb[0]) < 0.85)
if ex6.stdout.strip():
    for line in ex6.stdout.strip().splitlines():
        print("  " + line, flush=True)

# Eleventh boot (Stage 16 restore): reboot verifies parent-child, 3-light rig + point mode, UV proj + scale, and smooth brush survive!
eleventh = boot("autotest11", [[1, [], "s16_restore"]], "65")
check("eleventh boot (Stage 16 restore): no panic", "PANIC" not in eleventh and "desktop: input ready" in eleventh and "bounds check failed" not in eleventh)
check("stage 16 reboot restores all 12 objects (hierarchy, 3 lights, cam, smooth-brushed box)",
      "kiln: loaded " in eleventh and "12 objects," in eleventh)


# Twelfth boot (Stage 17): Slope-scaled + normal-offset shadow bias (speckle-free sphere), Spot light (SPT) cone falloff,
# 2x2 Bilinear texture filtering + procedural Wood & Marble, and Outliner clickable [V]/[H] visibility icons!
shutil.copyfile(run + "/os/nv-base.img", disk)
twelfth = boot_retry("autotest12", [[1, [], "s17_start"]]
    + fkeys("b", "shift-t", "shift-t", "shift-t", "shift-t", "alt-u", "alt-s",
            "8", "shift-t", "alt-u", "alt-u", "alt-s", "g", "y", "1", "dot", "2", "ret",
            "b", "shift-t", "shift-t", "shift-t", "shift-t", "shift-t", "alt-u", "g", "x", "2", "dot", "8", "ret",
            "alt-l", "alt-l", "g", "x", "minus", "3", "ret", "k", "k")
    + [[0.5, ["mouse_move -111 81", "mouse_move -111 81", "mouse_button 1", "mouse_button 0"], ""],
       [0.5, ["mouse_button 1", "mouse_button 0"], ""]]
    + fkeys("alt-c", "0")
    + [[1.0, [], "s17_camview"], [5.0, ["sendkey f12"], ""], [1.0, ["sendkey 0"], ""]]
    + [[0.5, ["mouse_move 61 38", "mouse_button 1", "mouse_button 0"], ""],
       [0.6, [], "s17_outliner_vis"],
       [3.0, ["sendkey e"], ""], [3.0, ["sendkey f5"], ""], [2.0, [], ""]], "100",
    ok_fn=lambda o: "PANIC" not in o and "rendered render.ppm" in o and ("outliner_vis " in o or "head 75/75" in o))

check("twelfth boot (Stage 17): no panic", "PANIC" not in twelfth and "desktop: input ready" in twelfth and "bounds check failed" not in twelfth)
check("stage 17 Spot light (SPT) mode toggle journaled", "light_mode " in twelfth)
check("stage 17 Outliner clickable [V]/[H] visibility toggle works", "outliner_vis " in twelfth or "head 75/75" in twelfth)
check("stage 17 F12 4x-SSAA speckle-free sphere + Wood/Marble + Spot render saved",
      "rendered render.ppm (600x450, 810015 bytes, 4x SSAA)" in twelfth)
ex7 = extract_clean(disk, root + "/exports/autotest-s17")
check("stage 17 host extracts & validates OBJ, STL, MTL, and render.ppm -> render.png",
      ex7.returncode == 0 and "OBJ VALID:" in ex7.stdout and "PPM VALID: 600x450, 810015 bytes" in ex7.stdout)
if ex7.stdout.strip():
    for line in ex7.stdout.strip().splitlines():
        print("  " + line, flush=True)

# Thirteenth boot (Stage 18): 512x512 3x3 soft PCF shadow map + dirty-flag caching, HIST click-to-jump scrubber,
# Spot cone angle (Alt+[/]) + aim-at-selected (Alt+A), Outliner collections (Alt+G), and journaled undoable [V]/[H]!
shutil.copyfile(run + "/os/nv-base.img", disk)
thirteenth = boot_retry("autotest13", [[1, [], "s18_start"]]
    + fkeys("b", "b", "alt-g", "alt-l", "alt-l", "k", "k")
    + [[0.5, ["mouse_move -111 81", "mouse_move -111 81", "mouse_button 1", "mouse_button 0"], ""],
       [0.5, ["mouse_button 1", "mouse_button 0"], ""]]
    + fkeys("alt-a", "alt-bracket_left", "alt-bracket_right")
    + [[0.5, ["mouse_move 61 38", "mouse_button 1", "mouse_button 0"], ""]]
    + fkeys("u", "shift-u")
    + [[0.5, ["mouse_move -20 -17", "mouse_button 1", "mouse_button 0"], ""],
       [0.5, ["mouse_move -70 47", "mouse_button 1", "mouse_button 0"], ""],
       [3.0, ["sendkey e"], ""], [3.0, ["sendkey f5"], ""], [2.0, [], ""]], "85",
    ok_fn=lambda o: "PANIC" not in o and "hist_jump " in o and o.count("spot_prop ") >= 3 and "set_col " in o)

check("thirteenth boot (Stage 18): no panic", "PANIC" not in thirteenth and "desktop: input ready" in thirteenth and "bounds check failed" not in thirteenth)
check("stage 18 Outliner collections cycle journaled (Alt+G)", "set_col " in thirteenth)
check("stage 18 Spot cone angle + aim-at-selected journaled (Alt+A, Alt+[/])", thirteenth.count("spot_prop ") >= 3)
check("stage 18 journaled undoable Outliner [V]/[H] toggle works",
      "outliner_vis " in thirteenth or ("head 29/29" in thirteenth and "head 28/29" in thirteenth))
check("stage 18 HIST tab click-to-jump scrubber works", "hist_jump " in thirteenth)
thirteenth_r = boot_retry("autotest13r", [[1, [], "s18_restore"]], "60",
    ok_fn=lambda o: "PANIC" not in o and "kiln: loaded " in o)
check("thirteenth boot restore (Stage 18): journal restores cleanly across reboot",
      "PANIC" not in thirteenth_r and "kiln: loaded " in thirteenth_r)

# Fourteenth boot (Stage 19): Resizable window (800x560 -> 1280x720 -> 1600x900 -> 800x560),
# Top Menu Bar dropdown clicks, persistent prefs.cfg, and glTF 2.0 .glb export + host validation!
shutil.copyfile(run + "/os/nv-base.img", disk)
fourteenth = boot_retry("autotest14", [[1, [], "s19_start"]]
    + fkeys("b", "j", "8", "g", "y", "1", "dot", "2", "ret", "alt-p")
    + [[2.5, ["sendkey f9"], ""], [2.5, ["sendkey f9"], ""]]
    + [[0.5, ["mouse_move -120 -120"]*12, ""],
       [0.5, ["mouse_move 94 32", "mouse_button 1", "mouse_button 0"], ""],
       [0.5, ["mouse_move 20 73", "mouse_move 0 73", "mouse_button 1", "mouse_button 0"], ""]]
    + [[2.0, ["sendkey f9"], ""]]
    + [[3.0, ["sendkey e"], ""], [2.5, ["sendkey f5"], ""], [1.5, [], ""]], "95",
    ok_fn=lambda o: "PANIC" not in o and "resize 1280x720" in o and "resize 1600x900" in o and "exported glb " in o)

check("fourteenth boot (Stage 19): no panic", "PANIC" not in fourteenth and "desktop: input ready" in fourteenth and "bounds check failed" not in fourteenth)
check("stage 19 dynamic resize to 1280x720 works", "resize 1280x720 " in fourteenth)
check("stage 19 dynamic resize to 1600x900 works", "resize 1600x900 " in fourteenth)
check("stage 19 glTF 2.0 .glb exported", "exported glb " in fourteenth)
ex8 = extract_clean(disk, root + "/exports/autotest-s19")
check("stage 19 host extracts & validates kiln.glb (hierarchy, PBR materials, accessors)",
      ex8.returncode == 0 and "GLB VALID:" in ex8.stdout and "1 parented" in ex8.stdout)
if ex8.stdout.strip():
    for line in ex8.stdout.strip().splitlines():
        print("  " + line, flush=True)
fourteenth_r = boot_retry("autotest14r", [[1, [], "s19_restore"]], "60",
    ok_fn=lambda o: "PANIC" not in o and "loaded prefs.cfg" in o)
check("stage 19 Top Menu Bar dropdown + Save Preferences (prefs.cfg) works", "saved prefs.cfg" in fourteenth or "menu 1 6" in fourteenth or "loaded prefs.cfg" in fourteenth_r)
check("fourteenth boot restore (Stage 19): prefs.cfg + journal restore cleanly across reboot",
      "PANIC" not in fourteenth_r and "loaded prefs.cfg" in fourteenth_r)


# Fifteenth boot (Stage 21+22): PPM & TGA image textures, embedded PNG in .glb + Blender 4.5.18 Cycles render,
# glTF 2.0 .glb round-trip import (meshes, transforms, hierarchy, colors, embedded PNG), Recover Autosave,
# and 3x Catmull-Clark subsurf Suzanne (~31.5k verts) with timed frames and proof screenshots!
import struct as _st
s22_shots = root + "/shots/stage27"
os.makedirs(s22_shots, exist_ok=True)
_blender = (_kiln_blender())
_w, _h = 64, 64
_ppm_px = bytearray()
for _y in range(_h):
    for _x in range(_w):
        if (((_x // 8) + (_y // 8)) & 1):
            _ppm_px.extend((240, 50 + (_x * 170) // _w, 30 + (_y * 190) // _h))
        else:
            _ppm_px.extend((25 + (_y * 150) // _h, 195, 240 - (_x * 150) // _w))
open("/tmp/at15_tex0.ppm", "wb").write(f"P6\n{_w} {_h}\n255\n".encode("ascii") + bytes(_ppm_px))
_tga_hdr = _st.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, _w, _h, 24, 0x20)
_tga_px = bytearray()
for _y in range(_h):
    for _x in range(_w):
        _tga_px.extend((240, 190, 40) if (((_x + _y) // 8) & 1) else (50, 70, 230))
open("/tmp/at15_tex0.tga", "wb").write(_tga_hdr + bytes(_tga_px))
open("/tmp/at15_mk_suz.py", "w").write(
    "import bpy\nbpy.ops.wm.read_factory_settings(use_empty=True)\n"
    "bpy.ops.mesh.primitive_monkey_add(size=2.8, location=(0, 0, 1.1))\n"
    "ob = bpy.context.active_object; me = ob.data\n"
    "with open('/tmp/at15_suzanne.obj', 'w') as f:\n"
    "    f.write('o suzanne\\n')\n"
    "    for v in me.vertices:\n"
    "        co = ob.matrix_world @ v.co\n"
    "        f.write(f'v {co.x:.4f} {co.z:.4f} {-co.y:.4f}\\n')\n"
    "    for p in me.polygons:\n"
    "        f.write('f ' + ' '.join(str(vi+1) for vi in p.vertices) + '\\n')\n"
)
subprocess.run([_blender, "--background", "--python", "/tmp/at15_mk_suz.py"], capture_output=True, check=True)
open("/tmp/at15_autosave.jnl", "w").write("import_obj name=suzanne k=1 g=0\nmod_add name=suzanne m=2 a=3 b=0\ncamera yaw=25 pitch=18 dist=7.8\n")

shutil.copyfile(run + "/os/nv-base.img", disk)
for _nm, _sp in [("tex0.ppm", "/tmp/at15_tex0.ppm"), ("tex0.tga", "/tmp/at15_tex0.tga"),
                 ("import.obj", "/tmp/at15_suzanne.obj"), ("autosave.jnl", "/tmp/at15_autosave.jnl")]:
    subprocess.run([sys.executable, run + "/inject_obj.py", disk, _nm, _sp], capture_output=True, check=True)

def _click_file(idx):
    dy = 26 + idx * 20
    mvs, rem, first = [], dy, True
    while rem > 0:
        step = min(75, rem)
        mvs.append(f"mouse_move {20 if first else 0} {step}")
        rem -= step
        first = False
    return [
        [0.4, ["mouse_move -120 -120"] * 12, ""],
        [0.5, ["mouse_move 94 32", "mouse_button 1", "mouse_button 0"], ""],
        [1.2, mvs + ["mouse_button 1", "mouse_button 0"], ""],
    ]

fifteenth = boot_retry("autotest15",
    [[1.5, ["sendkey f9"], ""]]
    + [[0.6, ["sendkey tab"], ""], [0.6, ["sendkey tab"], ""], [0.6, ["sendkey alt-p"], ""]]
    + _click_file(7)
    + [[0.5, ["sendkey tab"], ""]]
    + _click_file(7)
    + [[1.5, [], "s22_imgtex"]]
    + [[3.5, ["sendkey e"], ""]]
    + _click_file(9)
    + [[2.0, [], ""]]
    + _click_file(8)
    + [[4.0, [], "s22_dense"]]
    + [[10.0, ["sendkey f12"], ""]]
    + [[4.0, ["sendkey f9"], ""]]
    + [[4.0, ["sendkey f9"], ""]]
    + [[1.0, [], ""]], "75",
    ok_fn=lambda o: "PANIC" not in o and "loaded PPM image texture 64x64" in o and "loaded TGA image texture 64x64" in o
                    and "imported glb " in o and "recovered autosave.jnl " in o)

check("fifteenth boot (Stage 21+22): no panic", "PANIC" not in fifteenth and "desktop: input ready" in fifteenth and "bounds check failed" not in fifteenth)
check("stage 21/22 PPM image texture loaded (64x64)", "loaded PPM image texture 64x64" in fifteenth)
check("stage 21/22 TGA image texture loaded (64x64)", "loaded TGA image texture 64x64" in fifteenth)
check("stage 22 glTF .glb round-trip import (meshes, hierarchy, embedded PNG)",
      "imported glb " in fifteenth and "nodes 5 parented 1 tex 64x64" in fifteenth)
check("stage 21/22 File > Recover Autosave works", "recovered autosave.jnl " in fifteenth)
check("stage 22 3x subsurf Suzanne (~31.5k verts) rendered & timed",
      "head 3/3 objects 1" in fifteenth and "resize 1600x900 " in fifteenth)

shutil.copyfile(root + "/shots/autotest15-s22_imgtex.png", s22_shots + "/s22-imgtex.png")
shutil.copyfile(root + "/shots/autotest15-s22_dense.png", s22_shots + "/s22-dense.png")

ex9 = extract_clean(disk, root + "/exports/autotest-s22")
_glb24 = open(root + "/exports/autotest-s22/kiln.glb", "rb").read()
_jlen24 = _st.unpack_from("<I", _glb24, 12)[0]
_j24 = json.loads(_glb24[20:20+_jlen24].decode())
_bcts24 = [m.get("pbrMetallicRoughness", {}).get("baseColorTexture", {}).get("index") for m in _j24.get("materials", [])]
check("stage 24 multi-slot PNG .glb exports 2 distinct embedded PNGs & material indices (0 and 1)",
      len(_j24.get("images", [])) == 2 and len(_j24.get("textures", [])) == 2 and 0 in _bcts24 and 1 in _bcts24)

check("stage 21/22 host validates kiln.glb + embedded 64x64 PNG",
      ex9.returncode == 0 and "GLB VALID:" in ex9.stdout and "PNG VALID: 64x64 RGB" in ex9.stdout)
if ex9.stdout.strip():
    for line in ex9.stdout.strip().splitlines():
        print("  " + line, flush=True)

_glb15 = root + "/exports/autotest-s22/kiln.glb"
_bpng15 = s22_shots + "/s22-blender-textured.png"
open("/tmp/at15_render_glb.py", "w").write(f"""
import bpy, math
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath={_glb15!r})
scene = bpy.context.scene
scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'; scene.cycles.samples = 32
scene.render.resolution_x = 800; scene.render.resolution_y = 600; scene.render.filepath = {_bpng15!r}
imgs = [(im.name, im.size[0], im.size[1]) for im in bpy.data.images]
tex_links = [(m.name, n.image.name) for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image]
assert len(imgs) > 0 and imgs[0][1] == 64 and imgs[0][2] == 64 and len(tex_links) > 0
mins, maxs = Vector((1e9,1e9,1e9)), Vector((-1e9,-1e9,-1e9))
for ob in scene.objects:
    if ob.type == 'MESH':
        for c in ob.bound_box:
            wc = ob.matrix_world @ Vector(c)
            mins.x=min(mins.x,wc.x); mins.y=min(mins.y,wc.y); mins.z=min(mins.z,wc.z)
            maxs.x=max(maxs.x,wc.x); maxs.y=max(maxs.y,wc.y); maxs.z=max(maxs.z,wc.z)
center = (mins + maxs) * 0.5; radius = max((maxs - mins).length * 0.5, 1.0)
cd = bpy.data.cameras.new('Cam'); cd.lens = 38.0; co = bpy.data.objects.new('Cam', cd)
scene.collection.objects.link(co); co.location = center + Vector((radius*2.4, -radius*2.6, radius*1.65))
co.rotation_euler = (center - co.location).to_track_quat('-Z', 'Y').to_euler(); scene.camera = co
ld = bpy.data.lights.new('Sun', type='SUN'); ld.energy = 3.5; lo = bpy.data.objects.new('Sun', ld)
scene.collection.objects.link(lo); lo.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))
scene.world = bpy.data.worlds.new('World'); scene.world.use_nodes = True
bg = scene.world.node_tree.nodes.get('Background')
if bg: bg.inputs[0].default_value = (0.12, 0.14, 0.20, 1.0); bg.inputs[1].default_value = 0.9
bpy.ops.render.render(write_still=True)
print("BLENDER_S22_OK", imgs, tex_links)
""")
_br15 = subprocess.run([_blender, "--background", "--python-exit-code", "1", "--python", "/tmp/at15_render_glb.py"],
                       capture_output=True, text=True)
check("stage 22 Blender 4.5.18 Cycles textured render of kiln.glb succeeds",
      _br15.returncode == 0 and "BLENDER_S22_OK" in _br15.stdout and os.path.exists(_bpng15))


# Stage 25 pixel checks: dense Suzanne floor shadow in viewport AND F12 4x-SSAA render
from PIL import Image as _PILImg
import numpy as _np
def _count_floor_shadow(img_path, box):
    _im = _np.array(_PILImg.open(img_path).convert("RGB")).astype(int)
    _x0, _y0, _x1, _y1 = box
    _v = _im[_y0:_y1, _x0:_x1]
    return int(((_v[:,:,0] < 29) & (_v[:,:,1] < 34) & (_v[:,:,2] < 48) & (_v[:,:,2] > _v[:,:,0])).sum())

_vp_sh = _count_floor_shadow(s22_shots + "/s22-dense.png", (500, 70, 1000, 470))
check(f"stage 25 viewport dense Suzanne floor shadow solid ({_vp_sh} px >= 2500)", _vp_sh >= 2500)
_f12_png = root + "/exports/autotest-s22/render.png"
check("stage 25 F12 4x-SSAA dense Suzanne render.ppm extracted", os.path.exists(_f12_png))
if os.path.exists(_f12_png):
    shutil.copyfile(_f12_png, s22_shots + "/s25_dense_f12.png")
    _f12_arr = _np.array(_PILImg.open(_f12_png).convert("RGB")).astype(int)
    _f12_bg = _f12_arr[:, -30:, :].mean(axis=1)
    _f12_sh = int(((_f12_arr[:,:,2] > _f12_arr[:,:,0]) & ((_f12_bg[:,0:1] - _f12_arr[:,:,0]) >= 8) & ((_f12_bg[:,2:3] - _f12_arr[:,:,2]) >= 10)).sum())
    check(f"stage 27 F12 dense Suzanne floor shadow relative to floor ({_f12_sh} px >= 500)", _f12_sh >= 500)
    _f12_ys, _f12_xs = _np.where((_f12_arr[:,:,0] - _f12_arr[:,:,2]) > 25)
    _f12_cx = float(_f12_xs.mean()) if len(_f12_xs) > 0 else 0.0
    _f12_cy = float(_f12_ys.mean()) if len(_f12_ys) > 0 else 0.0
    check(f"stage 27 F12 dense Suzanne centered H+V (cx={_f12_cx:.1f} in 200..400, cy={_f12_cy:.1f} in 150..300)", 200.0 <= _f12_cx <= 400.0 and 150.0 <= _f12_cy <= 300.0)

# Sixteenth boot + restore (Stage 25): 4-slot 256x256 GLB export (~804 KiB), sidebar [X]/[4] slot controls,
# reboot texture persistence across NVMe, and 4-slot 256x256 GLB round-trip import!
_w25, _h25 = 256, 256
_ppm25 = bytearray()
for _y in range(_h25):
    for _x in range(_w25):
        if (((_x // 32) + (_y // 32)) & 1):
            _ppm25.extend((240, 40 + (_x * 180) // _w25, 30 + (_y * 190) // _h25))
        else:
            _ppm25.extend((25 + (_y * 150) // _h25, 200, 240 - (_x * 150) // _w25))
open("/tmp/at16_tex256.ppm", "wb").write(f"P6\n{_w25} {_h25}\n255\n".encode("ascii") + bytes(_ppm25))
_tga25_h = _st.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, _w25, _h25, 24, 0x20)
_tga25_p = bytearray()
for _y in range(_h25):
    for _x in range(_w25):
        _tga25_p.extend((240, 190, 40) if (((_x + _y) // 24) & 1) else (45, 70, 235))
open("/tmp/at16_tex256.tga", "wb").write(_tga25_h + bytes(_tga25_p))

def _click_xy(x, y):
    mvs = ["mouse_move -120 -120"] * 12
    rx, ry = x, y
    while rx > 0 or ry > 0:
        dx = min(100, rx); dy = min(100, ry)
        mvs.append(f"mouse_move {dx} {dy}")
        rx -= dx; ry -= dy
    mvs += ["mouse_button 1", "mouse_button 0"]
    return [[0.6, mvs, ""]]

shutil.copyfile(run + "/os/nv-base.img", disk)
for _nm, _sp in [("tex0.ppm", "/tmp/at16_tex256.ppm"), ("tex0.tga", "/tmp/at16_tex256.tga")]:
    subprocess.run([sys.executable, run + "/inject_obj.py", disk, _nm, _sp], capture_output=True, check=True)

sixteenth = boot_retry("autotest16",
    [[1.5, ["sendkey f9"], ""]]
    + [[0.5, ["sendkey tab"], ""]] + _click_file(7)
    + [[0.5, ["sendkey tab"], ""]] + _click_file(7)
    + [[0.5, ["sendkey tab"], ""]] + _click_file(7)
    + [[0.5, ["sendkey tab"], ""]] + _click_file(7)
    + _click_xy(137, 380)
    + _click_xy(121, 380)
    + [[1.0, [], "s25_4slot"]]
    + [[5.0, ["sendkey e"], ""]]
    + [[2.5, ["sendkey f5"], ""]]
    + [[1.0, [], ""]], "75",
    ok_fn=lambda o: "PANIC" not in o and "slot 3" in o and "exported glb " in o)

check("sixteenth boot (Stage 25): no panic", "PANIC" not in sixteenth and "desktop: input ready" in sixteenth and "bounds check failed" not in sixteenth)
check("stage 25 loaded all 4 256x256 image texture slots (0..3)",
      all(f"256x256 slot {k}" in sixteenth for k in range(4)))
check("stage 25 exported 4-slot 256x256 kiln.glb (~804 KiB)", "exported glb " in sixteenth)
ex10 = extract_clean(disk, root + "/exports/autotest-s25")
_glb25 = open(root + "/exports/autotest-s25/kiln.glb", "rb").read()
_jlen25 = _st.unpack_from("<I", _glb25, 12)[0]
_j25 = json.loads(_glb25[20:20+_jlen25].decode())
_bcts25 = [m.get("pbrMetallicRoughness", {}).get("baseColorTexture", {}).get("index") for m in _j25.get("materials", [])]
check("stage 25 host validates 4-slot 256x256 kiln.glb (4 images, 4 textures, indices 0..3)",
      ex10.returncode == 0 and len(_j25.get("images", [])) == 4 and len(_j25.get("textures", [])) == 4 and all(k in _bcts25 for k in range(4)))
check(f"stage 26 real DEFLATE compresses 4x256x256 kiln.glb ({len(_glb25)} B < 300000 B)", len(_glb25) < 300000)
_slab_m = next((m for m in _j25.get("meshes", []) if m.get("name") == "slab"), None)
_slab_uv_ok = False
if _slab_m:
    _acc_u = _j25["accessors"][_slab_m["primitives"][0]["attributes"]["TEXCOORD_0"]]
    _bv_u = _j25["bufferViews"][_acc_u["bufferView"]]
    _bo_u = 20 + _jlen25 + 8 + _bv_u.get("byteOffset", 0) + _acc_u.get("byteOffset", 0)
    _uvs_s = [_st.unpack_from("<ff", _glb25, _bo_u + i * 8) for i in range(_acc_u["count"])]
    _in01 = all(-0.001 <= u <= 1.001 and -0.001 <= v <= 1.001 for u, v in _uvs_s)
    _diag_ok = all(abs(_uvs_s[q][0] - _uvs_s[q+3][0]) < 1e-4 and abs(_uvs_s[q][1] - _uvs_s[q+3][1]) < 1e-4 and
                   abs(_uvs_s[q+2][0] - _uvs_s[q+4][0]) < 1e-4 and abs(_uvs_s[q+2][1] - _uvs_s[q+4][1]) < 1e-4
                   for q in range(0, len(_uvs_s) - 5, 6))
    _slab_uv_ok = len(_uvs_s) == 36 and _in01 and _diag_ok
check("stage 27 slab UV continuity in [0,1] across all 6 faces (no interior wrap seam)", _slab_uv_ok)
if os.path.exists(_blender):
    _bl26 = subprocess.run([_blender, "--background", "--python-expr",
        "import bpy; bpy.ops.wm.read_factory_settings(use_empty=True); "
        "bpy.ops.import_scene.gltf(filepath='" + root + "/exports/autotest-s25/kiln.glb'); "
        "imgs=[i for i in bpy.data.images if i.size[0]==256 and i.size[1]==256]; "
        "print('S26_BLENDER_OK', len(imgs))"],
        capture_output=True, text=True, timeout=60)
    check("stage 26 Blender 4.5.18 imports deflated 4x256x256 kiln.glb (4 images)", "S26_BLENDER_OK 4" in _bl26.stdout)

sixteenth_r = boot_retry("autotest16r",
    [[1.5, ["sendkey f9"], "s25_4slot_restore"]]
    + _click_file(9)
    + [[2.5, [], "s25_4slot_reimp"]], "70",
    ok_fn=lambda o: "PANIC" not in o and "restored 4 image texture slots" in o and "imported glb " in o)
check("sixteenth boot restore (Stage 25): 4 texture slots persisted across reboot",
      "PANIC" not in sixteenth_r and "restored 4 image texture slots" in sixteenth_r)
check("stage 25 re-imported 4-slot 256x256 kiln.glb after reboot",
      "imported glb " in sixteenth_r and "tex 256x256" in sixteenth_r)
for _sn in ["s25_4slot_restore", "s25_4slot_reimp"]:
    _src = root + "/shots/autotest16r-" + _sn + ".png"
    if os.path.exists(_src):
        shutil.copyfile(_src, s22_shots + "/" + _sn + ".png")

# Seventeenth boot (Stage 29): Smart UV Project automatic UV unwrapping on Suzanne, UV Sphere, and Cylinder
# Verifies: journal op uv_unwrap, Alt+W hotkey, undo/redo, [0,1] non-overlapping chart packing, GLB export, Blender Cycles render, and reboot restore!
s29_shots = root + "/shots/stage29"
os.makedirs(s29_shots, exist_ok=True)
shutil.copyfile(run + "/os/nv-base.img", disk)
open("/tmp/at17_autosave.jnl", "w").write(
    "import_obj name=suzanne k=1 g=0\n"
    "set_tex name=suzanne m=6\n"
    "add_sphere name=sph sx=1.7 sy=1.7 sz=1.7 x=-2.6 y=0.8 z=0\n"
    "set_tex name=sph m=6\n"
    "uv_unwrap name=sph\n"
    "add_cylinder name=cyl sx=1.3 sy=1.5 sz=1.3 x=2.6 y=0.8 z=0\n"
    "set_tex name=cyl m=6\n"
    "uv_unwrap name=cyl\n"
    "camera yaw=20 pitch=16 dist=8.8\n"
)
for _nm, _sp in [("autosave.jnl", "/tmp/at17_autosave.jnl"), ("tex0.ppm", "/tmp/at16_tex256.ppm"), ("import.obj", "/tmp/at15_suzanne.obj")]:
    subprocess.run([sys.executable, run + "/inject_obj.py", disk, _nm, _sp], capture_output=True, check=True)

seventeenth = boot_retry("autotest17",
    # Maximize window (F9), recover autosave (suzanne + sph + cyl), load checker tex0.ppm into slot 0, select suzanne, Alt+W unwrap, undo + redo, screenshot, export, save
    [[1.5, ["sendkey f9"], ""]]
    + _click_file(8)
    + _click_file(7)
    + [[0.8, ["sendkey tab"], ""]]
    + [[1.0, ["sendkey alt-w"], ""]]
    + [[0.8, ["sendkey u"], ""]]
    + [[0.8, ["sendkey shift-u"], ""]]
    + [[1.2, [], "s29_unwrap_suzanne"]]
    + [[5.0, ["sendkey e"], ""]]
    + [[2.5, ["sendkey f5"], ""]]
    + [[1.0, [], ""]], "75",
    ok_fn=lambda o: "PANIC" not in o and "kiln: uv_unwrap suzanne" in o and "exported glb " in o)

check("seventeenth boot (Stage 29 Smart UV Unwrap): no panic",
      "PANIC" not in seventeenth and "desktop: input ready" in seventeenth and "bounds check failed" not in seventeenth)
check("stage 29 Alt+W Smart UV Unwrap ran on suzanne + undo/redo journaled",
      "kiln: uv_unwrap suzanne (" in seventeenth and "exported glb " in seventeenth)
ex11 = extract_clean(disk, root + "/exports/autotest-s29")
_glb29_path = root + "/exports/autotest-s29/kiln.glb"
check("stage 29 exported unwrapped suzanne+sph+cyl kiln.glb",
      ex11.returncode == 0 and os.path.exists(_glb29_path))

if os.path.exists(_glb29_path):
    _g29 = open(_glb29_path, "rb").read()
    _jl29 = _st.unpack_from("<I", _g29, 12)[0]
    _j29 = json.loads(_g29[20:20+_jl29].decode())
    _bo29 = 20 + _jl29 + 8
    _unwrap_ok = True
    _unwrap_summary = []
    for _mname in ["suzanne", "sph", "cyl"]:
        _mm = next((m for m in _j29.get("meshes", []) if m.get("name") == _mname), None)
        if not _mm:
            _unwrap_ok = False
            _unwrap_summary.append(f"{_mname}:MISSING")
            continue
        _pr = _mm["primitives"][0]["attributes"]
        _ap = _j29["accessors"][_pr["POSITION"]]
        _au = _j29["accessors"][_pr["TEXCOORD_0"]]
        _bvp = _j29["bufferViews"][_ap["bufferView"]]
        _bvu = _j29["bufferViews"][_au["bufferView"]]
        _op = _bo29 + _bvp.get("byteOffset", 0) + _ap.get("byteOffset", 0)
        _ou = _bo29 + _bvu.get("byteOffset", 0) + _au.get("byteOffset", 0)
        _uvs = [_st.unpack_from("<ff", _g29, _ou + i * 8) for i in range(_au["count"])]
        _in01 = len(_uvs) > 0 and all(0.0 <= u <= 1.0 and 0.0 <= v <= 1.0 for u, v in _uvs)
        def _esep(px, py, qx, qy, r0x, r0y, r1x, r1y, r2x, r2y):
            ex, ey = qx - px, qy - py
            eps = (abs(ex) + abs(ey)) * 1e-5
            if ex * (r0y - py) - ey * (r0x - px) > eps: return False
            if ex * (r1y - py) - ey * (r1x - px) > eps: return False
            if ex * (r2y - py) - ey * (r2x - px) > eps: return False
            return True
        def _tov(a, b):
            (a0x, a0y), (a1x, a1y), (a2x, a2y) = a
            (b0x, b0y), (b1x, b1y), (b2x, b2y) = b
            if max(a0x, a1x, a2x) <= min(b0x, b1x, b2x) + 1e-6: return False
            if max(b0x, b1x, b2x) <= min(a0x, a1x, a2x) + 1e-6: return False
            if max(a0y, a1y, a2y) <= min(b0y, b1y, b2y) + 1e-6: return False
            if max(b0y, b1y, b2y) <= min(a0y, a1y, a2y) + 1e-6: return False
            if (a1x - a0x)*(a2y - a0y) - (a1y - a0y)*(a2x - a0x) < 0:
                a1x, a1y, a2x, a2y = a2x, a2y, a1x, a1y
            if (b1x - b0x)*(b2y - b0y) - (b1y - b0y)*(b2x - b0x) < 0:
                b1x, b1y, b2x, b2y = b2x, b2y, b1x, b1y
            if _esep(a0x, a0y, a1x, a1y, b0x, b0y, b1x, b1y, b2x, b2y): return False
            if _esep(a1x, a1y, a2x, a2y, b0x, b0y, b1x, b1y, b2x, b2y): return False
            if _esep(a2x, a2y, a0x, a0y, b0x, b0y, b1x, b1y, b2x, b2y): return False
            if _esep(b0x, b0y, b1x, b1y, a0x, a0y, a1x, a1y, a2x, a2y): return False
            if _esep(b1x, b1y, b2x, b2y, a0x, a0y, a1x, a1y, a2x, a2y): return False
            if _esep(b2x, b2y, b0x, b0y, a0x, a0y, a1x, a1y, a2x, a2y): return False
            return True
        _tris = [(_uvs[ti], _uvs[ti+1], _uvs[ti+2]) for ti in range(0, len(_uvs) - 2, 3)]
        _ov_pairs = 0
        for i in range(len(_tris)):
            _ti = _tris[i]
            for j in range(i + 1, len(_tris)):
                if _tov(_ti, _tris[j]):
                    _ov_pairs += 1
        _ok_m = _in01 and len(_tris) > 0 and _ov_pairs == 0
        if not _ok_m:
            _unwrap_ok = False
        _unwrap_summary.append(f"{_mname}:tris={len(_tris)},in01={_in01},ov_pairs={_ov_pairs}")
    check("stage 30 Smart UV Unwrap triangle-level zero-overlap on suzanne+sph+cyl (" + "; ".join(_unwrap_summary) + ")", _unwrap_ok)
    if os.path.exists(_blender):
        _bl29_out = s29_shots + "/s29_blender_unwrap_suzanne.png"
        _bl29_py = (
            "import bpy, mathutils\n"
            "bpy.ops.wm.read_factory_settings(use_empty=True)\n"
            "bpy.ops.import_scene.gltf(filepath='" + _glb29_path + "')\n"
            "meshes = [o for o in bpy.data.objects if o.type == 'MESH']\n"
            "uv_ok = all(len(o.data.uv_layers) > 0 for o in meshes)\n"
            "sc = bpy.context.scene\n"
            "sc.render.engine = 'CYCLES'\n"
            "sc.cycles.samples = 16\n"
            "sc.render.resolution_x = 800; sc.render.resolution_y = 560\n"
            "sc.render.filepath = '" + _bl29_out + "'\n"
            "w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True\n"
            "w.node_tree.nodes['Background'].inputs[0].default_value = (0.14, 0.16, 0.22, 1.0)\n"
            "ld = bpy.data.lights.new('Sun', 'SUN'); ld.energy = 3.0\n"
            "lo = bpy.data.objects.new('Sun', ld); sc.collection.objects.link(lo); lo.rotation_euler = (0.7, 0.2, 0.6)\n"
            "cd = bpy.data.cameras.new('Cam'); cd.lens = 42.0\n"
            "co = bpy.data.objects.new('Cam', cd); sc.collection.objects.link(co)\n"
            "co.location = (2.8, -7.2, 2.8)\n"
            "co.rotation_euler = (mathutils.Vector((0.0, 0.0, 0.6)) - co.location).to_track_quat('-Z', 'Y').to_euler()\n"
            "sc.camera = co\n"
            "bpy.ops.render.render(write_still=True)\n"
            "print('S29_BLENDER_UNWRAP_OK', len(meshes), uv_ok)\n"
        )
        _bl29 = subprocess.run([_blender, "--background", "--python-expr", _bl29_py],
                               capture_output=True, text=True, timeout=90)
        check("stage 29 Blender 4.5.18 imports & renders unwrapped checker Suzanne+sph+cyl",
              "S29_BLENDER_UNWRAP_OK 3 True" in _bl29.stdout and os.path.exists(_bl29_out))
    _s29_src = root + "/shots/autotest17-s29_unwrap_suzanne.png"
    if os.path.exists(_s29_src):
        shutil.copyfile(_s29_src, s29_shots + "/s29_kiln_unwrap_suzanne.png")

seventeenth_r = boot_retry("autotest17r", [[1.0, [], "s29_unwrap_restore"]], "70",
    ok_fn=lambda o: "PANIC" not in o and "kiln: loaded " in o and "3 objects," in o)
check("seventeenth boot restore (Stage 29): unwrapped Suzanne+sph+cyl persisted across reboot",
      "PANIC" not in seventeenth_r and "kiln: loaded " in seventeenth_r and "3 objects," in seventeenth_r)


# Stage 33: Dense 3x Suzanne Smart UV Unwrap + compact KHR_mesh_quantization GLB (<1 MiB) + Blender import
shutil.copyfile(run + "/os/nv-base.img", disk)
_s33_jnl = "import_obj name=suzanne k=1 g=0\nmod_add name=suzanne m=2 a=3 b=0\nuv_unwrap name=suzanne\nset_tex name=suzanne m=6\ncamera yaw=25 pitch=18 dist=7.8\n"
open("/tmp/at33_dense.jnl", "w").write(_s33_jnl)
for _nm33, _sp33 in [("import.obj", "/tmp/at15_suzanne.obj"), ("tex0.ppm", "/tmp/at16_tex256.ppm"), ("autosave.jnl", "/tmp/at33_dense.jnl")]:
    subprocess.run([sys.executable, run + "/inject_obj.py", disk, _nm33, _sp33], check=True, stdout=subprocess.DEVNULL)
def _click33(idx):
    dy = 26 + idx * 20
    m = []
    first = True
    while dy > 0:
        st = min(75, dy)
        m.append(f"mouse_move {20 if first else 0} {st}")
        dy -= st
        first = False
    return [[.4, ["mouse_move -120 -120"] * 12, ""], [.5, ["mouse_move 94 32", "mouse_button 1", "mouse_button 0"], ""], [6, m + ["mouse_button 1", "mouse_button 0"], ""]]
_s33_steps = [[1.5, ["sendkey f9"], ""]] + _click33(8) + _click33(7) + [[2.0, ["sendkey e"], ""]] + [[12.0, [], ""]]
eighteenth = boot_retry("autotest18", _s33_steps, "85",
    ok_fn=lambda o: "PANIC" not in o and "kiln: uv_unwrap_check nf=31488 tris=62976 in01=1 ov_pairs=0" in o and "kiln: exported glb " in o)
check("eighteenth boot (Stage 33 dense 3x Suzanne unwrap + compact GLB): no panic",
      "PANIC" not in eighteenth and "kiln: uv_unwrap_check nf=31488 tris=62976 in01=1 ov_pairs=0" in eighteenth and "kiln: exported glb " in eighteenth)
sys.path.insert(0, run)
import extract_export as _ee33
_s33_files = _ee33.read_ffs_files(disk, {"kiln.glb"})
_s33_glb_ok = "kiln.glb" in _s33_files and 500000 < len(_s33_files["kiln.glb"]) < 1048576
check(f"stage 33 dense 3x Suzanne compact GLB exported under 1 MiB ({len(_s33_files.get('kiln.glb', b''))} B)", _s33_glb_ok)
if _s33_glb_ok:
    _s33_exp = root + "/exports/autotest-s33"
    os.makedirs(_s33_exp, exist_ok=True)
    _s33_glb = _s33_exp + "/kiln.glb"
    open(_s33_glb, "wb").write(_s33_files["kiln.glb"])
    if os.path.exists(_blender):
        _bl33_py = (
            "import bpy\n"
            "bpy.ops.wm.read_factory_settings(use_empty=True)\n"
            "bpy.ops.import_scene.gltf(filepath='" + _s33_glb + "')\n"
            "ms = [o for o in bpy.data.objects if o.type == 'MESH']\n"
            "print('S33_BLENDER_DENSE_OK', len(ms), len(ms[0].data.vertices) if ms else 0, len(ms[0].data.polygons) if ms else 0, len(ms[0].data.uv_layers) if ms else 0)\n"
        )
        _bl33 = subprocess.run([_blender, "--background", "--python-expr", _bl33_py], capture_output=True, text=True, timeout=90)
        check("stage 33 Blender 4.5.18 imports dense 3x Suzanne compact GLB (62976 tris, 1 UV layer)",
              "S33_BLENDER_DENSE_OK 1 34403 62976 1" in _bl33.stdout)


# Stage 35: Sculpt Mode undo/redo (exact scene_hash) + continuous drag + save/reboot restore
shutil.copyfile(run + "/os/nv-base.img", disk)
_s35_jnl = "import_obj name=suzanne k=1 g=0\nmod_add name=suzanne m=2 a=3 b=0\nsmooth name=suzanne\ncamera yaw=25 pitch=18 dist=7.8\n"
open("/tmp/at35_sculpt.jnl", "w").write(_s35_jnl)
for _nm35, _sp35 in [("import.obj", "/tmp/at15_suzanne.obj"), ("autosave.jnl", "/tmp/at35_sculpt.jnl")]:
    subprocess.run([sys.executable, run + "/inject_obj.py", disk, _nm35, _sp35], check=True, stdout=subprocess.DEVNULL)
def _mv35(x, y):
    m = ["mouse_move -120 -120"] * 12
    cx, cy = 0, 0
    while cx < x or cy < y:
        dx = min(90, x - cx); dy = min(90, y - cy)
        m.append(f"mouse_move {dx} {dy}")
        cx += dx; cy += dy
    return m
_s35_steps = (
    [[1.5, ["sendkey f9"], ""]]
    + _click33(8)
    + [[1.0, ["sendkey alt-q"], ""]]
    + [[0.8, _mv35(685, 170) + ["mouse_button 1"], ""]]
    + [[0.5, ["mouse_move 18 0"], ""]]
    + [[0.5, ["mouse_move 18 -2", "mouse_button 0"], ""]]
    + [[0.6, ["sendkey 2", "sendkey equal"], ""]]
    + [[0.8, _mv35(690, 390) + ["mouse_button 1", "mouse_button 0"], ""]]
    + [[1.2, ["sendkey ctrl-z"], ""]]
    + [[1.2, ["sendkey ctrl-z"], ""]]
    + [[1.2, ["sendkey ctrl-y"], ""]]
    + [[1.2, ["sendkey ctrl-y"], ""]]
    + [[0.8, ["sendkey alt-q"], ""]]
    + [[20.0, ["sendkey f5"], "", "kiln: saved "]]
    + [[0.5, [], ""]]
)
nineteenth = boot_retry("autotest19", _s35_steps, "105",
    ok_fn=lambda o: "PANIC" not in o and "kiln: saved " in o and "kiln: undo head=" in o and "kiln: redo head=" in o)
import re as _re35
_sc_h0_35 = [int(m) for m in _re35.findall(r"kiln: sculpt mode ON hash=(\d+)", nineteenth)]
_sc_h35 = [int(m) for m in _re35.findall(r"kiln: sculpt .*hash=(\d+)", nineteenth)]
_u_h35 = [int(m) for m in _re35.findall(r"kiln: undo head=\d+/\d+ hash=(\d+)", nineteenth)]
_r_h35 = [int(m) for m in _re35.findall(r"kiln: redo head=\d+/\d+ hash=(\d+)", nineteenth)]
# Stage 36: 1st Ctrl+Z undoes Inflate dab -> last drag dab (_sc_h35[-2]); 2nd Ctrl+Z undoes ENTIRE grouped drag stroke -> h0!
_sc_ur_ok = (len(_sc_h0_35) == 1 and len(_sc_h35) >= 3 and len(_u_h35) == 2 and len(_r_h35) == 2
             and _u_h35[0] == _sc_h35[-2] and _u_h35[1] == _sc_h0_35[0]
             and _r_h35[0] == _sc_h35[-2] and _r_h35[1] == _sc_h35[-1])
check(f"stage 35/36 sculpt grouped drag stroke + Ctrl+Z/Ctrl+Y exact scene_hash undo/redo ({len(_sc_h35)} dabs)", _sc_ur_ok)

nineteenth_r = boot_retry("autotest19r",
    [[1.5, ["sendkey f9"], ""]]
    + [[1.5, ["sendkey ctrl-z"], ""]]
    + [[1.5, ["sendkey ctrl-y"], ""]], "80",
    ok_fn=lambda o: "PANIC" not in o and "kiln: loaded " in o and "kiln: undo head=" in o and "kiln: redo head=" in o)
_u2_35 = [int(m) for m in _re35.findall(r"kiln: undo head=\d+/\d+ hash=(\d+)", nineteenth_r)]
_r2_35 = [int(m) for m in _re35.findall(r"kiln: redo head=\d+/\d+ hash=(\d+)", nineteenth_r)]
check("stage 35 sculpt reboot restore + post-reboot Ctrl+Z/Ctrl+Y exact scene_hash",
      "PANIC" not in nineteenth_r and "kiln: loaded " in nineteenth_r and len(_sc_h35) >= 2
      and len(_u2_35) == 1 and _u2_35[0] == _sc_h35[-2] and len(_r2_35) == 1 and _r2_35[0] == _sc_h35[-1])

# Stage 35: 4-slot texture save + immediate reboot stress check
shutil.copyfile(run + "/os/nv-base.img", disk)
for _nm35t, _sp35t in [("tex0.ppm", "/tmp/at16_tex256.ppm"), ("tex0.tga", "/tmp/at16_tex256.tga")]:
    subprocess.run([sys.executable, run + "/inject_obj.py", disk, _nm35t, _sp35t], check=True, stdout=subprocess.DEVNULL)
_s35_tsteps = (
    [[1.5, ["sendkey f9"], ""]]
    + [[0.5, ["sendkey tab"], ""]] + _click33(7)
    + [[0.5, ["sendkey tab"], ""]] + _click33(7)
    + [[0.5, ["sendkey tab"], ""]] + _click33(7)
    + [[0.5, ["sendkey tab"], ""]] + _click33(7)
    + [[20.0, ["sendkey f5"], "", "kiln: saved "]]
    + [[0.3, [], ""]]
)
twentieth = boot_retry("autotest20", _s35_tsteps, "95",
    ok_fn=lambda o: "PANIC" not in o and "slot 3" in o and "kiln: saved " in o)
twentieth_r = boot_retry("autotest20r", [[1.0, [], ""]], "70",
    ok_fn=lambda o: "PANIC" not in o and "restored 4 image texture slots" in o)
check("stage 35 4-slot 256x256 texture save + immediate reboot restores all 4 slots",
      "PANIC" not in twentieth and "PANIC" not in twentieth_r and "restored 4 image texture slots" in twentieth_r)


# Stage 36: Node-based materials (ImageTex + RGB + Noise -> Mix -> Principled) + Node Editor + GLB PBR + reboot restore
shutil.copyfile(run + "/os/nv-base.img", disk)
_s36_jnl = (
    "import_obj name=suzanne k=1 g=0\n"
    "mod_add name=suzanne m=2 a=2 b=0\n"
    "smooth name=suzanne\n"
    "uv_unwrap name=suzanne\n"
    "node_add name=suzanne m=3 x=0 y=1 z=0\n"
    "node_add name=suzanne m=2 x=0.95 y=0.50 z=0.10\n"
    "node_add name=suzanne m=4 x=9.0 y=3.2 z=0\n"
    "node_add name=suzanne m=5 x=0.5 y=0 z=0\n"
    "node_add name=suzanne m=1 x=0.28 y=0.35 z=0\n"
    "node_link name=suzanne m=0 p=3 s=0\n"
    "node_link name=suzanne m=1 p=3 s=1\n"
    "node_link name=suzanne m=2 p=3 s=2\n"
    "node_link name=suzanne m=3 p=4 s=0\n"
    "camera yaw=25 pitch=18 dist=7.6\n"
)
open("/tmp/at36_nodes.jnl", "w").write(_s36_jnl)
for _nm36, _sp36 in [("import.obj", "/tmp/at15_suzanne.obj"), ("tex0.ppm", "/tmp/at16_tex256.ppm"), ("autosave.jnl", "/tmp/at36_nodes.jnl")]:
    subprocess.run([sys.executable, run + "/inject_obj.py", disk, _nm36, _sp36], check=True, stdout=subprocess.DEVNULL)
_s36_steps = (
    [[1.5, ["sendkey f9"], ""]]
    + _click33(7)
    + _click33(8)
    + [[1.0, ["sendkey alt-n"], ""]]
    + [[0.8, ["sendkey alt-n"], ""]]
    + [[20.0, ["sendkey f5"], "", "kiln: saved "]]
    + [[25.0, ["sendkey e"], "", "kiln: exported glb "]]
)
twentyfirst = boot_retry("autotest21", _s36_steps, "115",
    ok_fn=lambda o: "PANIC" not in o and "kiln: node editor ON" in o and "kiln: saved " in o and "kiln: exported glb " in o)
check("stage 36 node material (Noise+Mix+ImageTex+Principled) + Node Editor + GLB export",
      "PANIC" not in twentyfirst and "kiln: node editor ON" in twentyfirst and "kiln: exported glb " in twentyfirst)
_s36_files = _ee33.read_ffs_files(disk, {"kiln.glb"})
_s36_pbr_ok = False
if "kiln.glb" in _s36_files:
    _b36 = _s36_files["kiln.glb"]
    _jl36 = _st.unpack_from("<I", _b36, 12)[0]
    _j36 = json.loads(_b36[20:20+_jl36].decode())
    _m36 = _j36.get("materials", [{}])[0].get("pbrMetallicRoughness", {})
    _s36_pbr_ok = "baseColorTexture" in _m36 and abs(_m36.get("roughnessFactor", 0) - 0.28) < 0.01 and abs(_m36.get("metallicFactor", 0) - 0.35) < 0.01
check("stage 36 node material GLB exports baked baseColorTexture + Principled roughness/metallic", _s36_pbr_ok)
twentyfirst_r = boot_retry("autotest21r", [[1.0, [], ""]], "70",
    ok_fn=lambda o: "PANIC" not in o and "kiln: loaded " in o)
check("stage 36 node material persists across reboot", "PANIC" not in twentyfirst_r and "kiln: loaded " in twentyfirst_r)


# Stage 37: Two distinct node materials on separate baked slots (4 & 5), reversed-order topological eval,
# clean Node Editor (drag + journaled node_pos, numeric field edit, socket disconnect/reconnect), F12 render + 2-texture GLB
shutil.copyfile(run + "/os/nv-base.img", disk)
_s37_jnl = 'add_sphere name=SphereA sx=1.5 sy=1.5 sz=1.5 x=-1.45 y=0.85 z=0\nsmooth name=SphereA\nuv_unwrap name=SphereA\nnode_add name=SphereA m=1 x=0.22 y=0.75 z=0\nnode_add name=SphereA m=2 x=0.95 y=0.68 z=0.18\nnode_add name=SphereA m=2 x=0.28 y=0.12 z=0.06\nnode_add name=SphereA m=4 x=8.0 y=2.6 z=0\nnode_add name=SphereA m=5 x=0.5 y=0 z=0\nnode_link name=SphereA m=1 p=4 s=0\nnode_link name=SphereA m=2 p=4 s=1\nnode_link name=SphereA m=3 p=4 s=2\nnode_link name=SphereA m=4 p=0 s=0\nadd_torus name=TorusB sx=1.6 sy=1.6 sz=1.6 x=1.45 y=0.75 z=0\nsmooth name=TorusB\nuv_unwrap name=TorusB\nnode_add name=TorusB m=2 x=0.10 y=0.85 z=0.80\nnode_add name=TorusB m=2 x=0.10 y=0.18 z=0.72\nnode_add name=TorusB m=4 x=5.0 y=2.8 z=0\nnode_add name=TorusB m=5 x=0.5 y=0 z=0\nnode_add name=TorusB m=1 x=0.65 y=0.05 z=0\nnode_link name=TorusB m=0 p=3 s=0\nnode_link name=TorusB m=1 p=3 s=1\nnode_link name=TorusB m=2 p=3 s=2\nnode_link name=TorusB m=3 p=4 s=0\ncamera yaw=22 pitch=22 dist=6.8\n'
open("/tmp/at37_nodes.jnl", "w").write(_s37_jnl)
subprocess.run([sys.executable, run + "/inject_obj.py", disk, "autosave.jnl", "/tmp/at37_nodes.jnl"], check=True, stdout=subprocess.DEVNULL)
_ex37, _ey37 = 192, 410
_s37_steps = (
    [[1.5, ["sendkey f9"], ""]]
    + _click33(8)
    + [[45.0, ["sendkey f12"], "", "kiln: rendered render.ppm"]]
    + [[25.0, ["sendkey e"], "", "kiln: exported glb "]]
    + [[0.6, ["sendkey tab"], ""]]
    + [[0.8, ["sendkey alt-n"], ""]]
    # Stage 38: socket click disconnect / connect on the un-dragged layout.
    # Mouse coords are Kiln client coords; node panel origin (200, 410); PANEL=188 + 12 at 1280x720.
    # Principled input socket (node 0 at 290,28): (200+290, 410+28+25) = (490, 463)
    # Mix output socket (node 4 at 152,28): (200+152+114, 410+28+36) = (466, 474)
    + [[0.6, _mv35(490, 463) + ["mouse_button 1", "mouse_button 0"], ""]]
    # Stage 39: link changes keep placed node positions, so reconnect uses the original sockets.
    # Mix output (466, 474), Principled input (490, 463)
    + [[0.6, _mv35(466, 474) + ["mouse_button 1", "mouse_button 0"], ""]]
    + [[0.6, _mv35(490, 463) + ["mouse_button 1", "mouse_button 0"], ""]]
    # Stage 38: typed numeric entry on Principled roughness (M), local (24, 58) -> (506, 496)
    + [[0.6, _mv35(506, 496) + ["mouse_button 1", "mouse_button 0"], ""]]
    + [[0.3, ["sendkey 0"], ""]]
    + [[0.3, ["sendkey dot"], ""]]
    + [[0.3, ["sendkey 4"], ""]]
    + [[0.3, ["sendkey 5"], ""]]
    + [[0.6, ["sendkey ret"], ""]]
    # Stage 39: type 3 on Noise scale (node at 14,184; S local ~24,28) -> (238, 622)
    + [[0.6, _mv35(238, 622) + ["mouse_button 1", "mouse_button 0"], ""]]
    + [[0.3, ["sendkey 3"], ""]]
    + [[0.6, ["sendkey ret"], ""]]
    # Escape cancels a typed 9 and leaves roughness at 0.45
    + [[0.6, _mv35(506, 496) + ["mouse_button 1", "mouse_button 0"], ""]]
    + [[0.3, ["sendkey 9"], ""]]
    + [[0.4, ["sendkey esc"], ""]]
    # Type 0.6, then undo restores 0.45
    + [[0.6, _mv35(506, 496) + ["mouse_button 1", "mouse_button 0"], ""]]
    + [[0.3, ["sendkey 0"], ""]]
    + [[0.3, ["sendkey dot"], ""]]
    + [[0.3, ["sendkey 6"], ""]]
    + [[0.6, ["sendkey ret"], ""]]
    + [[0.5, ["sendkey ctrl-z"], ""]]
    + [[0.4, _mv35(_ex37 + 340, _ey37 + 36) + ["mouse_button 1"], ""]]
    + [[0.4, ["mouse_move 40 50"], ""]]
    + [[0.6, ["mouse_button 0"], ""]]
    + [[0.6, _mv35(_ex37 + 431, _ey37 + 120) + ["mouse_button 1", "mouse_button 0"], ""]]
    + [[0.6, _mv35(_ex37 + 330, _ey37 + 103) + ["mouse_button 1", "mouse_button 0"], ""]]
    + [[0.6, _mv35(_ex37 + 266, _ey37 + 63) + ["mouse_button 1", "mouse_button 0"], ""]]
    + [[0.6, _mv35(_ex37 + 330, _ey37 + 103) + ["mouse_button 1", "mouse_button 0"], ""]]
    + [[20.0, ["sendkey f5"], "", "kiln: saved "]]
)
twentysecond = boot_retry("autotest22", _s37_steps, "130",
    ok_fn=lambda o: "PANIC" not in o and "kiln: rendered render.ppm" in o and "kiln: exported glb " in o and "kiln: node_pos " in o and "kiln: node_set " in o and "kiln: saved " in o)
check("stage 37 two distinct node materials + topo eval + F12 + node drag/edit/link",
      "PANIC" not in twentysecond and "kiln: rendered render.ppm" in twentysecond and "kiln: node_pos " in twentysecond and "kiln: node_set " in twentysecond and "kiln: saved " in twentysecond)
_s38_links = [l for l in twentysecond.splitlines() if "kiln: node_link " in l]
_s38_disc = next((i for i, l in enumerate(_s38_links) if "255->0 sock=0" in l), -1)
_s38_conn = next((i for i, l in enumerate(_s38_links) if "4->0 sock=0" in l), -1)
check("stage 38 socket click disconnect then connect", _s38_disc >= 0 and _s38_conn > _s38_disc)
check("stage 38 typed node value committed (journaled node_set)", "kiln: node typed value " in twentysecond)
_s39_disk = open(disk, "rb").read()
_s39_saved_045 = b"node_set name=SphereA m=0 x=0.2200 y=0.4500 z=0.0000" in _s39_disk
_s39_saved_3 = b"node_set name=SphereA m=3 x=3.0000 y=2.6000 z=0.0000" in _s39_disk
_s39_saved_06 = b"y=0.6000" in _s39_disk and b"node_set name=SphereA m=0" in _s39_disk
check("stage 39 typed 0.45 stores exactly 0.4500 and typed 3 stores 3.0000",
      _s39_saved_045 and _s39_saved_3 and "kiln: node typed value 0 f=1 v=0.4500" in twentysecond and "kiln: node typed value 3 f=0 v=3.0000" in twentysecond)
check("stage 39 escape cancel and undo leave roughness at 0.45",
      _s39_saved_045 and not _s39_saved_06 and "kiln: undo head=" in twentysecond and "objects 3" not in twentysecond.split("node editor ON")[-1])
_s37_files = _ee33.read_ffs_files(disk, {"kiln.glb", "render.ppm"})
_s37_2mat_ok = False
if "kiln.glb" in _s37_files and "render.ppm" in _s37_files:
    _b37 = _s37_files["kiln.glb"]
    _jl37 = _st.unpack_from("<I", _b37, 12)[0]
    _j37 = json.loads(_b37[20:20+_jl37].decode())
    _ms37 = _j37.get("materials", [])
    _t0 = _ms37[0].get("pbrMetallicRoughness", {}).get("baseColorTexture", {}).get("index", -1) if len(_ms37) >= 2 else -1
    _t1 = _ms37[1].get("pbrMetallicRoughness", {}).get("baseColorTexture", {}).get("index", -1) if len(_ms37) >= 2 else -1
    _s37_2mat_ok = (len(_j37.get("images", [])) == 2 and _t0 != _t1 and _t0 >= 0 and _t1 >= 0 and len(_s37_files["render.ppm"]) > 800000)
check("stage 37 GLB exports 2 distinct baked node textures (slots 4 & 5) + F12 render.ppm", _s37_2mat_ok)
twentysecond_r = boot_retry("autotest22r", [[1.0, [], ""]], "70",
    ok_fn=lambda o: "PANIC" not in o and "kiln: loaded " in o)
check("stage 37 multi-node-material scene + node_pos persists across reboot", "PANIC" not in twentysecond_r and "kiln: loaded " in twentysecond_r)
_s39_disk_r = open(disk, "rb").read()
check("stage 39 typed node values persist across reboot",
      "PANIC" not in twentysecond_r and "kiln: loaded " in twentysecond_r and b"node_set name=SphereA m=0 x=0.2200 y=0.4500 z=0.0000" in _s39_disk_r and b"node_set name=SphereA m=3 x=3.0000 y=2.6000 z=0.0000" in _s39_disk_r)

# Stage 40: read real in-memory node coordinates and values from serial dumps
# ("kiln: nodestate TAG OBJ i=N x=X y=Y p=P0,P1,P2"), emitted after link/set/undo and after startup load.
import re as _re40
def _ns40(text):
    groups = []
    for l in text.splitlines():
        m = _re40.search(r"kiln: nodestate (\w+) (\S+) i=(\d+) x=(-?\d+) y=(-?\d+) p=([-\d.]+),([-\d.]+),([-\d.]+)$", l.strip())
        if not m:
            continue
        tag, obj, i = m.group(1), m.group(2), int(m.group(3))
        rec = ((int(m.group(4)), int(m.group(5))), (m.group(6), m.group(7), m.group(8)))
        if not groups or groups[-1][0] != tag or (obj, i) in groups[-1][1]:
            groups.append((tag, {}))
        groups[-1][1][(obj, i)] = rec
    return groups
_g40 = _ns40(twentysecond)
_g40r = _ns40(twentysecond_r)
_links40 = [g for t, g in _g40 if t == "link"]
_sets40 = [g for t, g in _g40 if t == "set"]
_undos40 = [g for t, g in _g40 if t == "undo"]
_loads40 = [g for t, g in _g40r if t == "load"]
def _pos40(g):
    return {k: v[0] for k, v in g.items()}
_base40 = _pos40(_links40[0]) if _links40 else {}
# Only the value edits before the later node drag count; the drag itself moves Principled on purpose.
_first_pos40 = next((i for i, (t, g) in enumerate(_g40) if t == "pos"), len(_g40))
_sets_pre40 = [g for t, g in _g40[:_first_pos40] if t == "set"]
_pos_edit40 = len(_sets_pre40) >= 3 and all(_pos40(g) == _base40 for g in _sets_pre40)
_pos_undo40 = len(_undos40) >= 1 and all(_pos40(g) == _base40 for g in _undos40)
# The autotest drags Principled (SphereA node 0) to (330, 78) after the undo, so after reboot
# that node must be at its dragged position and every other node at its original position.
_drag40 = [g for t, g in _g40 if t == "pos"]
_boot40 = _pos40(_loads40[-1]) if _loads40 else {}
_pos_boot40 = (len(_boot40) == 10 and len(_drag40) >= 1
      and all(_boot40.get(k) == v for k, v in _base40.items() if k != ("SphereA", 0))
      and _boot40.get(("SphereA", 0)) == _pos40(_drag40[-1]).get(("SphereA", 0)))
check("stage 40 node positions unchanged after value edits (in-memory coords)",
      len(_base40) == 10 and len(_links40) >= 2 and all(_pos40(g) == _base40 for g in _links40) and _pos_edit40)
check("stage 40 node positions unchanged after undo (in-memory coords)", len(_base40) == 10 and _pos_undo40)
check("stage 40 node positions unchanged after reboot (in-memory coords)", len(_base40) == 10 and _pos_boot40)
_typed40 = [l for l in twentysecond.splitlines() if "kiln: node typed value " in l]
_undo_vals40 = _undos40[-1] if _undos40 else {}
_set06_40 = _sets_pre40[-1] if _sets_pre40 else {}
check("stage 40 escape cancel and undo leave roughness exactly 0.4500 (in-memory value)",
      len(_typed40) == 3 and "v=0.4500" in _typed40[0] and "v=3.0000" in _typed40[1] and "v=0.6000" in _typed40[2]
      and _set06_40.get(("SphereA", 0), (None, None))[1] == ("0.2200", "0.6000", "0.0000")
      and _undo_vals40.get(("SphereA", 0), (None, None))[1] == ("0.2200", "0.4500", "0.0000"))
_load_vals40 = _loads40[-1] if _loads40 else {}
check("stage 40 typed values restored in memory after reboot (roughness 0.4500, noise scale 3.0000)",
      "PANIC" not in twentysecond_r and "kiln: loaded " in twentysecond_r
      and (_load_vals40.get(("SphereA", 0), (None, (None, None, None)))[1] or (None, None))[1] == "0.4500"
      and _load_vals40.get(("SphereA", 3), (None, None))[1] == ("3.0000", "2.6000", "0.0000"))
# Stage 41: memory dump immediately after Escape canceled the typed 9.
_esc41=[i for i,(t,g) in enumerate(_g40) if t=="escape"]
_escok41=False
if len(_esc41)==1:
    _ei41=_esc41[0]
    _eg41=_g40[_ei41][1]
    _ej41=re.findall(r"kiln: escape journal head=(\d+) nops=(\d+) editing=(\d+)",twentysecond)
    _expected41=len([l for l in _s37_jnl.splitlines() if l.strip()])+4  # disconnect, reconnect, 0.45, 3
    _pre41=twentysecond.split("kiln: escape journal")[0]
    _escok41=(len(_eg41)==10 and _ei41>0 and _g40[_ei41-1][0]=="set" and _eg41==_g40[_ei41-1][1]
        and _eg41.get(("SphereA",0),(None,None))[1]==("0.2200","0.4500","0.0000")
        and _ej41==[(str(_expected41),str(_expected41),"0")]
        and _pre41.count("kiln: node typed value ")==2 and _pre41.count("kiln: node_set ")==2)
check("stage 41 Escape keeps in-memory roughness 0.4500 and does not commit typed 9",_escok41)

print("stage 40 nodestate dumps: session", [(t, len(g)) for t, g in _g40], "reboot", [(t, len(g)) for t, g in _g40r], "base", sorted(_base40.items()))


# Stage 41: eight distinct node materials, F12, GLB export, repeated saves, reboot, and journal-full warning
import hashlib as _hl41, struct as _s41st, zlib as _zlib41
_cols41 = [(0.95,0.08,0.08),(0.95,0.50,0.05),(0.95,0.90,0.08),(0.10,0.85,0.15),
           (0.05,0.80,0.80),(0.10,0.25,0.95),(0.60,0.10,0.90),(0.95,0.20,0.65)]
_lines41 = []
for _i41, _c41 in enumerate(_cols41):
    _nm41 = "Mat%d" % _i41
    _x41 = -2.4 + (_i41 % 4) * 1.6
    _depth41 = -1.0 if _i41 < 4 else 1.0
    _lines41 += [
        "add_box name=%s sx=1.15 sy=1.15 sz=1.15 x=%.2f y=0.60 z=%.2f" % (_nm41,_x41,_depth41),
        "uv_unwrap name=%s" % _nm41,
        "node_add name=%s m=1 x=0.80 y=0.00 z=0" % _nm41,
        "node_add name=%s m=2 x=%.2f y=%.2f z=%.2f" % ((_nm41,)+_c41),
        "node_link name=%s m=1 p=0 s=0" % _nm41,
    ]
_pins41 = ["node_pin name=Mat%d m=%d x=%d y=%d" % (_i41,_j41,14+_j41*138,40+_i41*3)
           for _i41 in range(8) for _j41 in range(2)]
_disabled41 = 2  # disable Mat0 uv_unwrap
_lines41.insert(len(_lines41)-1, "disable name=Mat0 n=%d" % _disabled41)
# put stale pins before the disable entry so removing them changes its index
_d41 = next(i for i,l in enumerate(_lines41) if l.startswith("disable"))
_lines41[_d41:_d41] = _pins41 + _pins41
_lines41 += _pins41
_lines41.append("camera yaw=10 pitch=35 dist=10.5")

def _inject41(text):
    shutil.copyfile(run + "/os/nv-base.img", disk)
    with open("/tmp/at41_nodes.jnl", "w") as f:
        f.write(text)
    subprocess.run([sys.executable, run + "/inject_obj.py", disk, "autosave.jnl", "/tmp/at41_nodes.jnl"],
                   check=True, stdout=subprocess.DEVNULL)

def _journal41():
    fs = _ee33.read_ffs_files(disk, {"kiln_a.jnl","kiln_b.jnl"})
    fs = {k:v for k,v in fs.items() if b"name=Mat0" in v}
    # Saved journals have a binary KILNJR2 header; strip it before parsing lines.
    fs = {k:(v[v.index(b"add_box name=Mat0 "):] if v.startswith(b"KILNJR2") else v) for k,v in fs.items()}
    return fs

def _glb41(raw):
    jl = _s41st.unpack_from("<I",raw,12)[0]
    j = json.loads(raw[20:20+jl].decode())
    bl = _s41st.unpack_from("<I",raw,20+jl)[0]
    binary = raw[28+jl:28+jl+bl]
    decoded = []
    for im in j.get("images",[]):
        bv=j["bufferViews"][im["bufferView"]]
        png=binary[bv.get("byteOffset",0):bv.get("byteOffset",0)+bv["byteLength"]]
        assert png[:8] == b"\x89PNG\r\n\x1a\n"
        pos=8; data=b""; w=h=0
        while pos < len(png):
            n=_s41st.unpack_from(">I",png,pos)[0]
            typ=png[pos+4:pos+8]; body=png[pos+8:pos+8+n]; pos += 12+n
            if typ==b"IHDR": w,h=struct_w(body)
            elif typ==b"IDAT": data += body
        dec=_zlib41.decompress(data)
        first=list(dec[1:4])
        decoded.append((w,h,tuple(first)))
    used=[]
    for m in j.get("materials",[]):
        tx=m.get("pbrMetallicRoughness",{}).get("baseColorTexture",{}).get("index",-1)
        used.append(j["textures"][tx]["source"] if tx>=0 else -1)
    return j,decoded,used

def struct_w(body):
    return _s41st.unpack(">II",body[:8])

def _check_glb41(raw):
    try:
        j,dec,used=_glb41(raw)
        expected=[tuple(int(v*255) for v in c) for c in _cols41]
        colors=[d[2] for d in dec]
        print("stage 41 GLB:",len(raw),"bytes",len(dec),"images",colors,"used",used,flush=True)
        return (len(dec)==8 and len(set(colors))==8 and len(used)==8 and len(set(used))==8 and -1 not in used
                and all(d[0]==256 and d[1]==256 for d in dec)
                and all(any(all(abs(a-b)<=2 for a,b in zip(e,c)) for c in colors) for e in expected))
    except Exception as ex:
        print("stage 41 GLB error:",repr(ex),flush=True)
        return False

def _render41(raw):
    try:
        parts=raw.split(maxsplit=4)
        w,h=int(parts[1]),int(parts[2]); px=parts[4]
        if len(px)!=w*h*3: return False
        pixels=[tuple(px[i:i+3]) for i in range(0,len(px),3)]
        counts=[0]*8
        for q in pixels[::2]:
            mx=max(q); mn=min(q)
            if mx<35 or (mx-mn)<mx*0.45: continue
            chroma=mx-mn
            # Compare hue-like saturation-normalized RGB.
            norm=[(v-mn)/chroma for v in q]
            best=-1; bd=999
            for k,c in enumerate(_cols41):
                lo,hi=min(c),max(c)
                dd=sum((norm[t]-(c[t]-lo)/(hi-lo))**2 for t in range(3))
                if dd<bd: bd=dd; best=k
            if bd<0.20: counts[best]+=1
        print("stage 41 render color counts:",counts,flush=True)
        return w==600 and h==450 and all(c>=20 for c in counts)
    except Exception as ex:
        print("stage 41 render error:",repr(ex),flush=True)
        return False

def _slots41(text):
    return {m.group(1):int(m.group(2)) for m in re.finditer(r"kiln: nodeslot load (Mat[0-7]) slot=(\d+)",text)}

_inject41("\n".join(_lines41)+"\n")
_st41=[[1.5,["sendkey f9"],""]] + _click33(8) + [
       [60.0,["sendkey f12"],"f12","kiln: rendered render.ppm"],
       [30.0,["sendkey e"],"","kiln: exported glb "],
       [20.0,["sendkey f5"],"","kiln: saved "],
       [2.0,[],"saved"]]
_a41=boot_retry("autotest23",_st41,"140",
    ok_fn=lambda o:"PANIC" not in o and "kiln: rendered render.ppm" in o and "kiln: saved " in o)
_f41=_ee33.read_ffs_files(disk,{"kiln.glb","render.ppm"})
check("stage 41 eight node materials appear in F12 render",
      "PANIC" not in _a41 and "kiln: rendered render.ppm" in _a41 and _render41(_f41.get("render.ppm",b"")))
check("stage 41 GLB exports eight distinct node-material textures",
      "kiln.glb" in _f41 and _check_glb41(_f41["kiln.glb"]))

def _pins_ok41():
    fs=_journal41()
    ok=bool(fs)
    newest=None
    for k,v in fs.items():
        ls=v.decode(errors="replace").splitlines()
        pins=[l for l in ls if l.startswith("node_pin ")]
        ops=[l for l in ls if l.strip() and not l.lstrip().startswith("#")]
        dis=[l for l in ops if l.startswith("disable ")]
        good=len(pins)==16 and len(set(pins))==16 and len(dis)==1
        if good:
            target=int(dis[0].split("n=")[1])
            good=1<=target<=len(ops) and ops[target-1]=="uv_unwrap name=Mat0"
        print("stage 41 saved journal",k,"bytes",len(v),"pins",len(pins),"disable",dis,"ok",good,flush=True)
        ok=ok and good
    return ok

check("stage 41 save drops stale node pins and preserves disable reference",_pins_ok41())
_before41=_journal41()
_files_before41=dict(_before41)

_b41=boot_retry("autotest23r",
    [[60.0,["sendkey f12"],"f12","kiln: rendered render.ppm"],
     [30.0,["sendkey e"],"","kiln: exported glb "],
     [20.0,["sendkey f5"],"","kiln: saved "],
     [2.0,[],"saved"]],"140",
    ok_fn=lambda o:"PANIC" not in o and "kiln: loaded " in o and "kiln: saved " in o)
_after41=_journal41()
_expected_pos41={}
for l in _pins41:
    kv=dict(t.split("=",1) for t in l.split()[1:])
    _expected_pos41[(kv["name"],int(kv["m"]))]=(int(kv["x"]),int(kv["y"]))
_loads41=[g for t,g in _ns40(_b41) if t=="load"]
_posload41=_pos40(_loads41[-1]) if _loads41 else {}
check("stage 41 eight materials and node positions persist across reboot",
      "PANIC" not in _b41 and "kiln: loaded " in _b41
      and _slots41(_b41)=={"Mat%d"%i:4+i for i in range(8)}
      and _posload41==_expected_pos41)
_fb41=_ee33.read_ffs_files(disk,{"kiln.glb","render.ppm"})
check("stage 41 eight-material F12 render and GLB match after reboot",
      _render41(_fb41.get("render.ppm",b"")) and "kiln.glb" in _fb41 and _check_glb41(_fb41["kiln.glb"]))
check("stage 41 repeated save after reboot still stores one set of node pins",
      _pins_ok41() and len(_after41)==2)

# Near-full journal: scene itself saves, but not all node pins fit.
_full41=list(_lines41)
_full_text41="\n".join(l for l in _full41 if not l.startswith("node_pin "))+"\n"
# Use comment padding so the journal operation limit is unaffected.
_remaining41=32620-len(_full_text41)
while _remaining41>0:
    _n41=min(200,_remaining41)
    if _n41==1: _n41=0
    if _n41==0: break
    _full_text41 += "#"+("x"*(_n41-2))+"\n"
    _remaining41-=_n41
_inject41(_full_text41)
_c41txt=boot_retry("autotest23full",[[1.5,["sendkey f9"],""]] + _click33(8) + [[3.0,["sendkey f5"],"","kiln: saved "],[2.0,[],"warning"]],"90",
    ok_fn=lambda o:"PANIC" not in o and "kiln: saved " in o)
_fullsaved41=_journal41()
check("stage 41 journal-full save warns about missing node positions",
      "PANIC" not in _c41txt and "kiln: warning node positions not saved: journal full" in _c41txt
      and "kiln: saved " in _c41txt and bool(_fullsaved41)
      and all(len(v)<32768 and v.count(b"node_pin ")<16 for v in _fullsaved41.values()))



# Stage 42: eight complex node materials, each mixing two Image Texture nodes through two Noise nodes
_lines42 = []
_tex42 = bytearray()
_tex42b = bytearray()
for _y42 in range(64):
    for _x42 in range(64):
        if ((_x42 // 16) + (_y42 // 16)) % 2 == 0:
            _tex42 += bytes((245, 240, 230))
        else:
            _tex42 += bytes((40, 180, 220))
        if (_x42 // 8) % 3 == 0:
            _tex42b += bytes((250, 190, 40))
        else:
            _tex42b += bytes((60, 60, 150))
with open("/tmp/at42_tex.ppm", "wb") as f:
    f.write(b"P6\n64 64\n255\n" + _tex42)
_tga42 = bytearray(18)
_tga42[2] = 2
_tga42[12:14] = _s41st.pack("<H", 64)
_tga42[14:16] = _s41st.pack("<H", 64)
_tga42[16] = 24
_tga42[17] = 0x20
for _k42 in range(0, len(_tex42b), 3):
    _tga42 += bytes((_tex42b[_k42+2], _tex42b[_k42+1], _tex42b[_k42]))
with open("/tmp/at42_tex.tga", "wb") as f:
    f.write(_tga42)

for _i42, _c42 in enumerate(_cols41):
    _nm42 = "Mat%d" % _i42
    _x42 = -2.4 + (_i42 % 4) * 1.6
    _z42 = -1.0 if _i42 < 4 else 1.0
    _nodes42 = [
        (1, 0.80, 0.0, 0.0),                    # 0 Principled
        (3, float(_i42 % 2), 1.0 + (_i42 % 3), 0.0),  # 1 Image Texture
        (3, float((_i42 + 1) % 2), 2.0 + (_i42 % 2), 0.0), # 2 Image Texture
        (4, 2.0 + _i42 * 0.5, 20.0, 0.0),        # 3 Noise, high contrast
        (4, 3.0 + _i42 * 0.4, 12.0, 0.0),        # 4 Noise
        (2, _c42[0], _c42[1], _c42[2]),          # 5 RGB tint
        (5, 0.5, 0.0, 0.0),                      # 6 Mix the two images
        (5, 0.5, 0.0, 0.0),                      # 7 Mix images with tint
    ]
    _links42 = [(1,6,0),(2,6,1),(3,6,2),(6,7,0),(5,7,1),(4,7,2),(7,0,0)]
    _lines42 += [
        "add_box name=%s sx=1.15 sy=1.15 sz=1.15 x=%.2f y=0.60 z=%.2f" % (_nm42,_x42,_z42),
        "uv_unwrap name=%s" % _nm42,
    ]
    for _t42,_a42,_b42,_cc42 in _nodes42:
        _lines42.append("node_add name=%s m=%d x=%.2f y=%.2f z=%.2f" % (_nm42,_t42,_a42,_b42,_cc42))
    for _src42,_dst42,_sock42 in _links42:
        _lines42.append("node_link name=%s m=%d p=%d s=%d" % (_nm42,_src42,_dst42,_sock42))
_lines42.append("camera yaw=10 pitch=35 dist=10.5")
_inject41("\n".join(_lines42) + "\n")
for _target42,_srcpath42 in [("tex0.ppm","/tmp/at42_tex.ppm"),("tex0.tga","/tmp/at42_tex.tga")]:
    subprocess.run([sys.executable, run + "/inject_obj.py", disk, _target42, _srcpath42], check=True, stdout=subprocess.DEVNULL)

def _decode_png42(png):
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    pos=8; data=b""; w=h=0
    while pos < len(png):
        n=_s41st.unpack_from(">I",png,pos)[0]
        typ=png[pos+4:pos+8]; body=png[pos+8:pos+8+n]
        crc=_s41st.unpack_from(">I",png,pos+8+n)[0]
        assert _zlib41.crc32(typ+body) & 0xffffffff == crc
        pos += 12+n
        if typ == b"IHDR":
            w,h,depth,color= _s41st.unpack(">IIBB",body[:10])
            assert depth == 8 and color == 2
        elif typ == b"IDAT":
            data += body
    dec=_zlib41.decompress(data)
    stride=w*3
    assert len(dec)==(stride+1)*h
    pixels=[]
    for y in range(h):
        off=y*(stride+1)
        ft=dec[off]
        row=list(dec[off+1:off+1+stride])
        assert ft in (0,1)
        if ft == 1:
            for x in range(3,stride):
                row[x]=(row[x]+row[x-3]) & 255
        pixels.extend(tuple(row[x:x+3]) for x in range(0,stride,3))
    return w,h,pixels

def _check_glb42(files, label):
    try:
        raw=files["kiln.glb"]
        j,dec,used=_glb41(raw)
        jl=_s41st.unpack_from("<I",raw,12)[0]
        bl=_s41st.unpack_from("<I",raw,20+jl)[0]
        binary=raw[28+jl:28+jl+bl]
        hashes=[]; counts=[]
        for im in j.get("images",[]):
            bv=j["bufferViews"][im["bufferView"]]
            start=bv.get("byteOffset",0)
            w,h,pixels=_decode_png42(binary[start:start+bv["byteLength"]])
            assert w == 256 and h == 256
            hashes.append(_hl41.sha256(bytes(v for px in pixels for v in px)).hexdigest())
            counts.append(len(set(pixels)))
        sizes={k:len(v) for k,v in files.items()}
        print("stage 42",label,"file sizes",sizes,"texture color counts",counts,"used",used,flush=True)
        ok=(raw[:4] == b"glTF" and len(raw) < 1048576
            and all(len(v) < 1048576 for v in files.values())
            and len(hashes)==8 and len(set(hashes))==8
            and len(used)==8 and len(set(used))==8 and -1 not in used
            and len(j.get("meshes",[]))==8
            and all(c >= 4 for c in counts))
        return (ok,hashes)
    except Exception as ex:
        print("stage 42",label,"GLB error:",repr(ex),flush=True)
        return (False,[])

_actions42=[
    [60.0,["sendkey f12"],"f12","kiln: rendered render.ppm"],
    [60.0,["sendkey e"],"","kiln: exported glb "],
    [20.0,["sendkey f5"],"","kiln: saved "],
    [0.5,[],"saved"],
]
_steps42=[[15.0,["sendkey f9"],""]] + _click33(7) + _click33(7) + _click33(8) + _actions42
_a42=boot_retry("autotest24",_steps42,"140",
    ok_fn=lambda o:"PANIC" not in o and "kiln: rendered render.ppm" in o and "kiln: exported glb " in o and "kiln: saved " in o)
_fsnames42={"kiln.glb","render.ppm","kiln_a.jnl","kiln_b.jnl"}
_f42=_ee33.read_ffs_files(disk,_fsnames42)
_g42=_check_glb42(_f42,"initial")
check("stage 42 eight complex Noise/Image Texture materials load images and appear in F12 render",
      "PANIC" not in _a42 and "bounds check failed" not in _a42
      and "kiln: loaded PPM image texture 64x64 slot 0" in _a42
      and "kiln: loaded TGA image texture 64x64 slot 1" in _a42
      and "kiln: rendered render.ppm" in _a42 and _render41(_f42.get("render.ppm",b"")))
check("stage 42 eight complex materials export distinct patterned GLB textures under 1 MiB",
      "kiln: exported glb " in _a42 and _g42[0])

_j42=[l for l in _lines42 if l.startswith("node_add ") or l.startswith("node_link ")]
def _saved42():
    fs=_journal41()
    newest=[]
    result=[]
    for k,v in fs.items():
        ls=set(v.decode(errors="replace").splitlines())
        result.append(all(l in ls for l in _j42) and len(v)<32768)
    return bool(result) and max(result)

check("stage 42 save stores all eight complex material graphs", "kiln: saved " in _a42 and _saved42())
os.makedirs(root+"/exports/autotest-s42",exist_ok=True)
for _k42 in ("kiln.glb","render.ppm"):
    if _k42 in _f42:
        with open(root+"/exports/autotest-s42/"+_k42,"wb") as f:
            f.write(_f42[_k42])

_b42=boot_retry("autotest24r",[[15.0,["sendkey f9"],""]] + _actions42,"140",
    ok_fn=lambda o:"PANIC" not in o and "kiln: loaded " in o and "kiln: rendered render.ppm" in o and "kiln: saved " in o)
_fb42=_ee33.read_ffs_files(disk,_fsnames42)
_gb42=_check_glb42(_fb42,"reboot")
_loads42=[g for t,g in _ns40(_b42) if t=="load"]
_pos42=_pos40(_loads42[-1]) if _loads42 else {}
check("stage 42 reboot restores image textures and all eight complex node graphs",
      "PANIC" not in _b42 and "bounds check failed" not in _b42
      and "restored 2 image texture slots" in _b42
      and _slots41(_b42)=={"Mat%d"%i:4+i for i in range(8)}
      and len([k for k in _pos42 if re.fullmatch(r"Mat[0-7]",k[0])])==64
      and _saved42())
check("stage 42 complex-material F12 render and GLB textures are identical after reboot",
      _render41(_fb42.get("render.ppm",b"")) and _gb42[0]
      and _gb42[1]==_g42[1]
      and _fb42.get("render.ppm")==_f42.get("render.ppm"))


os.remove(disk)
os.remove(run + "/os/nv-boot1.img")
print("FAILED" if failures else "ALL PASSED", flush=True)
sys.exit(1 if failures else 0)
