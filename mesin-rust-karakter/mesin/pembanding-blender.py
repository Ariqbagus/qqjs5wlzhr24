# Pembanding tahap 0 jalur Blender Python, pekerjaan sama dengan mesin Rust:
# buka GLB, hitung mesh vertex segitiga tulang, ekspor GLB, lembar 4 sudut.
# Pakai: blender -b --factory-startup --python pembanding-blender.py -- <masukan.glb> <folder-keluaran>
import bpy
import json
import math
import os
import sys
import time

t0 = time.time()
argv = sys.argv[sys.argv.index("--") + 1:]
inp, outdir = argv[0], argv[1]
os.makedirs(outdir, exist_ok=True)
stem = os.path.splitext(os.path.basename(inp))[0]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=inp)
t_import = (time.time() - t0) * 1000

meshes = [o for o in bpy.data.objects if o.type == "MESH"]
verts = 0
tris = 0
for o in meshes:
    verts += len(o.data.vertices)
    o.data.calc_loop_triangles()
    tris += len(o.data.loop_triangles)
bones = sum(len(o.data.bones) for o in bpy.data.objects if o.type == "ARMATURE")
counts = {
    "objek_mesh": len(meshes),
    "vertex": verts,
    "segitiga": tris,
    "tulang": bones,
    "objek_total": len(bpy.data.objects),
    "material": len(bpy.data.materials),
    "gambar_tekstur": len(bpy.data.images),
}

out_glb = os.path.join(outdir, stem + "-tulis-ulang.glb")
bpy.ops.export_scene.gltf(filepath=out_glb, export_format="GLB")
t_export = (time.time() - t0) * 1000

# lembar 4 sudut, render Workbench 512 per panel lalu gabung
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "MATERIAL"
scene.render.resolution_x = 512
scene.render.resolution_y = 512
scene.render.resolution_percentage = 100
scene.render.film_transparent = False
scene.world = bpy.data.worlds.new("World")
scene.world.color = (0.15, 0.16, 0.20)

# batas dunia semua mesh
import mathutils
mn = [1e9] * 3
mx = [-1e9] * 3
for o in meshes:
    for c in o.bound_box:
        w = o.matrix_world @ mathutils.Vector(c)
        for k in range(3):
            mn[k] = min(mn[k], w[k])
            mx[k] = max(mx[k], w[k])
center = [(mn[k] + mx[k]) / 2 for k in range(3)]
extent = max(mx[k] - mn[k] for k in range(3))

cam_data = bpy.data.cameras.new("Cam")
cam_data.type = "ORTHO"
cam_data.ortho_scale = extent * 1.15
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam

panels = []
for i, deg in enumerate([0, 45, 90, 180]):
    a = math.radians(deg)
    dist = extent * 3
    cam.location = (center[0] + dist * math.sin(a), center[1] - dist * math.cos(a), center[2])
    direction = mathutils.Vector(center) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    path = os.path.join(outdir, f"{stem}-panel-{i}.png")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    panels.append(path)

# gabung 4 panel jadi satu lembar 2048x512 pakai numpy bawaan Blender
import numpy as np
imgs = []
for p in panels:
    im = bpy.data.images.load(p)
    px = np.array(im.pixels[:], dtype=np.float32).reshape(512, 512, 4)
    imgs.append(px)
    bpy.data.images.remove(im)
sheet = np.concatenate(imgs, axis=1)
out_img = bpy.data.images.new("lembar", 2048, 512, alpha=False)
out_img.pixels = sheet.reshape(-1).tolist()
sheet_path = os.path.join(outdir, stem + "-lembar-4-sudut.png")
out_img.filepath_raw = sheet_path
out_img.file_format = "PNG"
out_img.save()
for p in panels:
    os.remove(p)

total = (time.time() - t0) * 1000
report = {
    "mesin": "blender-python",
    "masukan": inp,
    "keluaran_glb": out_glb,
    "byte_keluaran": os.path.getsize(out_glb),
    "lembar_4_sudut": sheet_path,
    "byte_lembar": os.path.getsize(sheet_path),
    "hitungan": counts,
    "waktu_ms": {"impor": t_import, "sampai_ekspor": t_export, "total_dalam_blender": total},
}
with open(os.path.join(outdir, stem + "-laporan-blender.json"), "w") as f:
    json.dump(report, f, indent=2)
print(json.dumps(report, indent=2))
