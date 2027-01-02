import bpy, math, sys
from mathutils import Vector

obj_path = sys.argv[-2]
out_path = sys.argv[-1]

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Import Kiln OBJ (Blender 4.5 built-in C++ importer automatically loads kiln.mtl via mtllib!)
bpy.ops.wm.obj_import(filepath=obj_path)

# Inspect imported objects & materials
objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
print("BLENDER IMPORTED OBJECTS:", len(objs))
for o in objs:
    mats = [m.name for m in o.data.materials if m]
    print(f"  {o.name}: {len(o.data.vertices)} verts, {len(o.data.polygons)} faces, mats={mats}")
    # Enable smooth shading on high-poly meshes (Catmull-Clark sculpt, UV sphere, Torus)
    if len(o.data.polygons) > 12:
        for poly in o.data.polygons:
            poly.use_smooth = True

# Compute scene bounding box for framing
min_v = Vector((1e9, 1e9, 1e9))
max_v = Vector((-1e9, -1e9, -1e9))
for o in objs:
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        min_v.x = min(min_v.x, w.x); min_v.y = min(min_v.y, w.y); min_v.z = min(min_v.z, w.z)
        max_v.x = max(max_v.x, w.x); max_v.y = max(max_v.y, w.y); max_v.z = max(max_v.z, w.z)
center = (min_v + max_v) * 0.5
extent = (max_v - min_v).length
print(f"BLENDER BBOX center={tuple(round(x,2) for x in center)} extent={extent:.2f}")

# Add subtle studio floor plane below min_v.z
bpy.ops.mesh.primitive_plane_add(size=30.0, location=(center.x, center.y, min_v.z - 0.01))
floor = bpy.context.active_object
fmat = bpy.data.materials.new("StudioFloor")
fmat.use_nodes = True
bsdf = fmat.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.09, 0.11, 0.16, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.55
floor.data.materials.append(fmat)

# World background (cool dark studio)
world = bpy.data.worlds.new("StudioWorld")
bpy.context.scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.06, 0.08, 0.12, 1.0)
    bg.inputs["Strength"].default_value = 0.8

# Warm key light + cool rim/fill light
key_data = bpy.data.lights.new("KeyLight", type='AREA')
key_data.energy = 280.0
key_data.size = 3.5
key_data.color = (1.0, 0.95, 0.86)
key_obj = bpy.data.objects.new("KeyLight", key_data)
bpy.context.collection.objects.link(key_obj)
key_obj.location = (center.x + 5.0, center.y - 4.5, center.z + 6.5)
key_obj.rotation_euler = (center - key_obj.location).to_track_quat('-Z', 'Y').to_euler()

fill_data = bpy.data.lights.new("FillLight", type='AREA')
fill_data.energy = 110.0
fill_data.size = 5.0
fill_data.color = (0.78, 0.88, 1.0)
fill_obj = bpy.data.objects.new("FillLight", fill_data)
bpy.context.collection.objects.link(fill_obj)
fill_obj.location = (center.x - 5.5, center.y - 3.0, center.z + 4.0)
fill_obj.rotation_euler = (center - fill_obj.location).to_track_quat('-Z', 'Y').to_euler()

# Camera aimed cleanly at scene center
cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 45.0
cam_obj = bpy.data.objects.new("Camera", cam_data)
bpy.context.collection.objects.link(cam_obj)
bpy.context.scene.camera = cam_obj
dist = max(extent * 1.35, 5.5)
cam_obj.location = (center.x + dist * 0.58, center.y - dist * 0.78, center.z + dist * 0.44)
cam_obj.rotation_euler = (center - cam_obj.location).to_track_quat('-Z', 'Y').to_euler()

# Render with Cycles CPU (deterministic, works headless without GPU/OpenGL!)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 48
scene.cycles.use_denoising = False
scene.render.resolution_x = 960
scene.render.resolution_y = 640
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = out_path

bpy.ops.render.render(write_still=True)
print("BLENDER RENDER COMPLETE:", out_path)
