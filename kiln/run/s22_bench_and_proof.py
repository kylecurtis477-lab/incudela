#!/usr/bin/env python3
"""Stage 22 standalone Boot 15 proof + Blender 4.5.18 textured render."""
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
import os, sys, json, struct, subprocess, shutil

run = (_KILN_HOME + '/run')
root = (_KILN_HOME)
shots = root + "/shots/stage22"
os.makedirs(shots, exist_ok=True)
blender = (_kiln_blender())

# 1. Generate vivid 64x64 tex0.ppm (P6) and 64x64 tex0.tga (24-bit uncompressed BGR)
w, h = 64, 64
ppm_px = bytearray()
for y in range(h):
    for x in range(w):
        chk = ((x // 8) + (y // 8)) & 1
        if chk:
            r = 240
            g = 50 + (x * 170) // w
            b = 30 + (y * 190) // h
        else:
            r = 25 + (y * 150) // h
            g = 195
            b = 240 - (x * 150) // w
        ppm_px.extend((r, g, b))
ppm_path = "/tmp/s22_tex0.ppm"
open(ppm_path, "wb").write(f"P6\n{w} {h}\n255\n".encode("ascii") + bytes(ppm_px))

tga_hdr = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w, h, 24, 0x20)
tga_px = bytearray()
for y in range(h):
    for x in range(w):
        band = ((x + y) // 8) & 1
        if band:
            b, g, r = 240, 190, 40
        else:
            b, g, r = 50, 70, 230
        tga_px.extend((b, g, r))
tga_path = "/tmp/s22_tex0.tga"
open(tga_path, "wb").write(tga_hdr + bytes(tga_px))

# 2. Export real Suzanne OBJ from Blender 4.5.18 (507 verts, 500 faces -> 3x subsurf = ~31.5k verts!)
suz_obj = "/tmp/s22_suzanne.obj"
suz_py = "/tmp/s22_mk_suz.py"
open(suz_py, "w").write(f"""
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_monkey_add(size=2.8, location=(0, 0, 1.1))
ob = bpy.context.active_object
me = ob.data
with open({suz_obj!r}, "w") as f:
    f.write("o suzanne\\n")
    for v in me.vertices:
        co = ob.matrix_world @ v.co
        f.write(f"v {{co.x:.4f}} {{co.z:.4f}} {{-co.y:.4f}}\\n")
    for p in me.polygons:
        idxs = " ".join(str(vi + 1) for vi in p.vertices)
        f.write(f"f {{idxs}}\\n")
print("SUZANNE_OBJ:", len(me.vertices), len(me.polygons))
""")
sr = subprocess.run([blender, "--background", "--python", suz_py], capture_output=True, text=True)
assert sr.returncode == 0, f"Blender suzanne export failed: {sr.stderr}"

# 3. Create autosave.jnl containing 3x subsurf Suzanne framed nicely
auto_jnl = "/tmp/s22_autosave.jnl"
open(auto_jnl, "w").write("import_obj name=suzanne k=1 g=0\nmod_add name=suzanne m=2 a=3 b=0\ncamera yaw=25 pitch=18 dist=7.8\n")

# 4. Prepare clean NVMe disk image (nv-base.img) and inject tex0.ppm, tex0.tga, import.obj, autosave.jnl
disk = run + "/os/nv-s22proof.img"
shutil.copyfile(run + "/os/nv-base.img", disk)
for nm, srcp in [("tex0.ppm", ppm_path), ("tex0.tga", tga_path), ("import.obj", suz_obj), ("autosave.jnl", auto_jnl)]:
    ir = subprocess.run([sys.executable, run + "/inject_obj.py", disk, nm, srcp], capture_output=True, text=True)
    assert ir.returncode == 0, f"inject {nm} failed: {ir.stderr}"

# Exact File dropdown click when Kiln is at (0,0) (after F9 -> 1280x720)
def click_file_item(idx):
    dy = 26 + idx * 20
    moves = []
    rem = dy
    first = True
    while rem > 0:
        step = min(75, rem)
        dx = 20 if first else 0
        moves.append(f"mouse_move {dx} {step}")
        rem -= step
        first = False
    return [
        [0.4, ["mouse_move -120 -120"] * 12, ""],
        [0.5, ["mouse_move 94 32", "mouse_button 1", "mouse_button 0"], ""],
        [1.2, moves + ["mouse_button 1", "mouse_button 0"], ""],
    ]

# Boot 15 sequence:
# 1. Press F9 once -> Kiln snaps to (0,0) at 1280x720 (no About dialog, clean full viewport!).
# 2. Press Tab twice -> selects 'cube' (the large central blue cube!), parent it to 'base' (alt-p) so GLB has hierarchy!
# 3. Click File > Load Image Tex (idx 7) -> loads tex0.ppm onto 'cube' (otex=6) -> take s22-imgtex.png!
# 4. Export OBJ/STL/GLB (e) -> kiln.glb now has embedded 64x64 PNG + parented hierarchy + PBR materials!
# 5. Click File > Load Image Tex (idx 7) again -> loads tex0.tga!
# 6. Click File > Import GLB (idx 9) -> round-trips kiln.glb (meshes, transforms, hierarchy, colors, embedded PNG)!
# 7. Click File > Recover Autosave (idx 8) -> recovers autosave.jnl (3x subsurf Suzanne ~31.5k verts, framed!) -> take s22-dense.png!
# 8. Press F9 twice -> logs dense-mesh timed frames at 1600x900 and 800x560!
script = (
    [[1.5, ["sendkey f9"], ""]]
    + [[0.6, ["sendkey tab"], ""], [0.6, ["sendkey tab"], ""], [0.6, ["sendkey alt-p"], ""]]
    + click_file_item(7)  # Load tex0.ppm onto central 'cube'
    + [[1.5, [], "imgtex"]]
    + [[3.5, ["sendkey e"], ""]]  # Export OBJ/STL/GLB (with embedded PNG + parented hierarchy!)
    + click_file_item(7)  # Load tex0.tga!
    + [[1.2, [], ""]]
    + click_file_item(9)  # Import GLB round-trip!
    + [[2.0, [], ""]]
    + click_file_item(8)  # Recover Autosave -> 3x subsurf Suzanne (~31.5k verts)!
    + [[4.0, [], "dense"]]
    + [[4.0, ["sendkey f9"], ""]]  # timed 1600x900 dense Suzanne
    + [[4.0, ["sendkey f9"], ""]]  # timed 800x560 dense Suzanne
    + [[1.0, [], ""]]
)

env = os.environ.copy()
env["NVME"] = disk
env["ISO"] = "iso/desktop.iso"
r = _qc42.run_driver([sys.executable, run + "/drive.py", "s22proof", json.dumps(script), "65"], env=env, capture_output=True, text=True)
ser = open(run + "/s22proof.serial", errors="replace").read()
print("=== SERIAL HIGHLIGHTS ===")
for ln in ser.splitlines():
    if any(k in ln for k in ("kiln:", "PANIC", "bounds")):
        print(" ", ln)

shutil.copyfile(root + "/shots/s22proof-imgtex.png", shots + "/s22-imgtex.png")
shutil.copyfile(root + "/shots/s22proof-dense.png", shots + "/s22-dense.png")

ex = subprocess.run([sys.executable, run + "/extract_export.py", disk, root + "/exports/s22proof"], capture_output=True, text=True)
print("=== EXTRACT_EXPORT ===", ex.returncode)
print(ex.stdout)
if ex.stderr:
    print("EXT STDERR:", ex.stderr)

# Render kiln.glb in Blender 4.5.18 (Cycles CPU) -> shots/stage22/s22-blender-textured.png
glb_path = root + "/exports/s22proof/kiln.glb"
out_png = shots + "/s22-blender-textured.png"
brend_py = "/tmp/s22_render_glb.py"
open(brend_py, "w").write(f"""
import bpy, math
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath={glb_path!r})
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 32
scene.render.resolution_x = 800
scene.render.resolution_y = 600
scene.render.filepath = {out_png!r}

# Verify embedded PNG image and linked baseColorTexture
imgs = [(im.name, im.size[0], im.size[1]) for im in bpy.data.images]
tex_links = []
for mat in bpy.data.materials:
    if mat.use_nodes:
        for node in mat.node_tree.nodes:
            if node.type == 'TEX_IMAGE' and node.image is not None:
                tex_links.append((mat.name, node.image.name, node.image.size[0], node.image.size[1]))
print("BLENDER_GLB_IMAGES:", imgs)
print("BLENDER_TEX_LINKS:", tex_links)
assert len(imgs) > 0 and imgs[0][1] == 64 and imgs[0][2] == 64, f"Missing embedded image: {{imgs}}"
assert len(tex_links) > 0, "No material has baseColorTexture linked!"

# Compute scene bounding box and frame camera cleanly on the whole scene
mins = Vector((1e9, 1e9, 1e9))
maxs = Vector((-1e9, -1e9, -1e9))
for ob in scene.objects:
    if ob.type == 'MESH':
        for corner in ob.bound_box:
            wc = ob.matrix_world @ Vector(corner)
            mins.x = min(mins.x, wc.x); mins.y = min(mins.y, wc.y); mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x); maxs.y = max(maxs.y, wc.y); maxs.z = max(maxs.z, wc.z)
center = (mins + maxs) * 0.5
radius = max((maxs - mins).length * 0.5, 1.0)
cam_d = bpy.data.cameras.new('Cam')
cam_d.lens = 38.0
cam_o = bpy.data.objects.new('Cam', cam_d)
scene.collection.objects.link(cam_o)
cam_o.location = center + Vector((radius * 2.4, -radius * 2.6, radius * 1.65))
direction = center - cam_o.location
cam_o.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
scene.camera = cam_o

lit_d = bpy.data.lights.new('Sun', type='SUN')
lit_d.energy = 3.5
lit_o = bpy.data.objects.new('Sun', lit_d)
scene.collection.objects.link(lit_o)
lit_o.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))
if not scene.world:
    scene.world = bpy.data.worlds.new('World')
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes.get('Background')
if bg:
    bg.inputs[0].default_value = (0.12, 0.14, 0.20, 1.0)
    bg.inputs[1].default_value = 0.9
bpy.ops.render.render(write_still=True)
print("BLENDER_RENDER_OK:", {out_png!r})
""")
br = subprocess.run([blender, "--background", "--python-exit-code", "1", "--python", brend_py], capture_output=True, text=True)
print("=== BLENDER 4.5.18 RENDER ===", br.returncode)
for ln in br.stdout.splitlines():
    if "BLENDER_" in ln:
        print(" ", ln)
if br.returncode != 0:
    print("BLENDER STDERR:", br.stderr[-1000:])
os.remove(disk)
