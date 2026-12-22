# Pembanding Blender Python tahap 1: pekerjaan sama, lapisan pisah bagian
# tanpa fisika di Male, ukur tepi dan bobot silang, ekspor GLB, lembar 4 sudut.
# Pakai: blender -b --factory-startup -noaudio --python berkas ini -- <Male.glb> <folder>
import bpy, bmesh, sys, os, json, math, time
from mathutils import Vector

t0 = time.time()
argv = sys.argv[sys.argv.index("--") + 1:]
src, outdir = argv[0], argv[1]
os.makedirs(outdir, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)

def mat(name, color):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1)
    m.diffuse_color = (*color, 1)
    return m

M_SHIRT = mat("Kemeja putih kain", (0.92, 0.91, 0.88))
M_PANTS = mat("Celana hitam kain", (0.035, 0.035, 0.04))
M_SHOE = mat("Sepatu hitam", (0.02, 0.02, 0.022))
M_BTN = mat("Kancing gelap", (0.08, 0.08, 0.09))

PARTS = [
    ("Kemeja badan lapisan", ["TorsoUpper"], M_SHIRT, 0.08, {"Pelvis", "Spine", "Chest", "Neck"}),
    ("Kemeja lengan L lapisan", ["UpperArm.L", "Forearm.L"], M_SHIRT, 0.08,
     {"Clavicle.L", "UpperArm.L", "Forearm.L", "Hand.L"}),
    ("Kemeja lengan R lapisan", ["UpperArm.R", "Forearm.R"], M_SHIRT, 0.08,
     {"Clavicle.R", "UpperArm.R", "Forearm.R", "Hand.R"}),
    ("Celana kaki L lapisan", ["PelvisL", "Thigh.L", "Shin.L"], M_PANTS, 0.08,
     {"Pelvis", "Spine", "Thigh.L", "Shin.L", "Boot.L"}),
    ("Celana kaki R lapisan", ["PelvisR", "Thigh.R", "Shin.R"], M_PANTS, 0.08,
     {"Pelvis", "Spine", "Thigh.R", "Shin.R", "Boot.R"}),
    ("Sepatu L lapisan", ["Boot.L"], M_SHOE, 0.055, {"Boot.L", "Shin.L"}),
    ("Sepatu R lapisan", ["Boot.R"], M_SHOE, 0.055, {"Boot.R", "Shin.R"}),
]

def find(token):
    for ob in bpy.context.scene.objects:
        if ob.type == "MESH" and token in ob.name and "lapisan" not in ob.name:
            return ob
    raise RuntimeError("tidak ketemu " + token)

def clone_layer(token, material, offset, side=None):
    src_ob = find(token.replace("PelvisL", "Pelvis").replace("PelvisR", "Pelvis"))
    ob = src_ob.copy()
    ob.data = src_ob.data.copy()
    bpy.context.scene.collection.objects.link(ob)
    # terapkan transformasi dunia ke mesh supaya koordinat sama dengan GLB
    ob.data.transform(src_ob.matrix_world)
    ob.matrix_world.identity()
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    if side is not None:
        # belah pelvis di x=0, L sisi x>=0 di koordinat Blender hasil impor
        keep_positive = (side == "L")
        res = bmesh.ops.bisect_plane(
            bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
            plane_co=(0, 0, 0), plane_no=(1, 0, 0),
            clear_outer=keep_positive, clear_inner=not keep_positive)
    bm.normal_update()
    for v in bm.verts:
        v.co = v.co + v.normal * offset
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.materials.clear()
    ob.data.materials.append(material)
    return ob

report_parts = []
layer_objects = []
for name, tokens, material, offset, allowed in PARTS:
    obs = []
    for token in tokens:
        side = None
        if token == "PelvisL":
            side = "L"
        elif token == "PelvisR":
            side = "R"
        obs.append(clone_layer(token, material, offset, side))
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    # bersihkan bobot silang
    gname = {g.index: g.name for g in ob.vertex_groups}
    cross_before = 0
    for v in ob.data.vertices:
        entries = [(gname[g.group], g.weight) for g in v.groups if g.weight > 1e-4]
        if any(n not in allowed for n, w in entries):
            cross_before += 1
        kept = [(n, w) for n, w in entries if n in allowed]
        if not kept:
            kept = [(sorted(allowed)[0], 1.0)]
        tot = sum(w for n, w in kept)
        for g in list(v.groups):
            ob.vertex_groups[g.group].remove([v.index])
        for n, w in kept:
            grp = ob.vertex_groups.get(n) or ob.vertex_groups.new(name=n)
            grp.add([v.index], w / tot, "REPLACE")
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    boundary = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    bm.free()
    report_parts.append({
        "bagian": name, "vertex": len(ob.data.vertices),
        "poligon": len(ob.data.polygons), "tepi_batas": boundary,
        "bobot_silang_sebelum": cross_before,
    })
    layer_objects.append(ob)

# plaket dan enam kancing, mengikuti dada depan
torso = layer_objects[0]
xs = [v.co.x for v in torso.data.vertices]
ys = [v.co.y for v in torso.data.vertices]
zs = [v.co.z for v in torso.data.vertices]
# depan hasil impor glTF adalah +Y, tinggi Z
front_y = max(ys)
z0, z1 = min(zs) + 0.04, max(zs) - 0.04
bpy.ops.mesh.primitive_cube_add(location=(0, front_y + 0.002, (z0 + z1) / 2))
pl = bpy.context.object
pl.name = "Kemeja plaket lapisan"
pl.dimensions = (0.16, 0.025, z1 - z0)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
pl.data.materials.append(M_SHIRT)
for i in range(6):
    z = z0 + (z1 - z0) * (i + 0.5) / 6
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=12, radius=0.045, depth=0.02,
        location=(0, front_y + 0.02, z), rotation=(math.radians(90), 0, 0))
    bt = bpy.context.object
    bt.name = f"Kancing {i+1}"
    bt.data.materials.append(M_BTN)

# ekspor GLB
glb_path = os.path.join(outdir, "Male-lapisan-blender.glb")
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=glb_path, export_format="GLB")

# lembar 4 sudut workbench
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "MATERIAL"
scene.render.resolution_x = 512
scene.render.resolution_y = 512
scene.render.film_transparent = False
cam_data = bpy.data.cameras.new("cam")
cam_data.type = "ORTHO"
cam_data.ortho_scale = 5.6
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
center = Vector((0, 0, 2.0))
for i, deg in enumerate([0, 45, 90, 180]):
    a = math.radians(deg)
    # depan Blender -Y
    pos = center + Vector((math.sin(a) * 10, math.cos(a) * 10, 0))
    cam.location = pos
    direction = center - pos
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(outdir, f"Male-blender-sudut-{i}.png")
    bpy.ops.render.render(write_still=True)

report = {
    "mesin": "blender-python",
    "bagian": report_parts,
    "keluaran_glb": glb_path,
    "waktu_total_ms": (time.time() - t0) * 1000,
}
with open(os.path.join(outdir, "Male-lapisan-laporan-blender.json"), "w") as f:
    json.dump(report, f, indent=2)
print("LAPORAN_BLENDER:" + json.dumps(report))
