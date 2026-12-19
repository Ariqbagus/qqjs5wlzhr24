"""Turunkan kepala 0,10: besar leher sudah pas, tingginya ketinggian.
Kemarin kepala dinaikkan 0,20, leher terbuka ~0,32 bahu ke dagu.
Sekarang net naik 0,10, leher terbuka ~0,22. Lebar silinder tetap
0,36 x 0,28. Mode static merender, mode jalan cuma ukur overlap.
"""
import json, os, sys
import bpy
from mathutils import Vector

OUT = os.path.expanduser("~/workspace/Hasil-Arena/leher-turun")
DROP = 0.10
mode = sys.argv[sys.argv.index("--") + 1]

def bbox_z(o):
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return [round(min(v.z for v in bb), 3), round(max(v.z for v in bb), 3)]

report = {"drop": DROP, "mode": mode}
if mode == "static":
    head_mat = bpy.data.materials["kepala-rereee-mat"]
    tex = next(n for n in head_mat.node_tree.nodes if n.type == "TEX_IMAGE")
    img = bpy.data.images.load(os.path.join(OUT, "rereee-kepala-kulit-badan.png"))
    img.colorspace_settings.name = "sRGB"
    tex.image = img
    assert img.size[0] > 0
    for name in ("kepala-rereee", "rambut-rereee"):
        o = bpy.data.objects[name]
        report[name + "_z_sebelum"] = bbox_z(o)
        o.location.z -= DROP
    bpy.context.view_layer.update()
    for name in ("kepala-rereee", "rambut-rereee", "badan", "leher-silinder"):
        report[name + "_z_sesudah"] = bbox_z(bpy.data.objects[name])
    # leher terbuka: dagu (bawah kepala) dikurangi bahu ~4,85
    report["leher_terbuka_perkiraan"] = round(report["kepala-rereee_z_sesudah"][0] - 4.85, 3)
    print("REPORT", json.dumps(report))

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.cycles.device = "CPU"
    scene.view_settings.view_transform = "Standard"
    cam = bpy.data.objects["cam"]
    def look(loc, target):
        cam.location = loc
        cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    shots = [
        ("front", (0, -15.5, 3.6), (0, 0, 3.3), 800, 1000),
        ("leher-depan", (0.8, -4.4, 5.25), (0, 0, 5.05), 900, 900),
        ("leher-samping", (4.6, -2.6, 5.2), (0, 0, 4.95), 900, 900),
    ]
    for name, loc, tgt, rx, ry in shots:
        scene.render.resolution_x, scene.render.resolution_y = rx, ry
        look(loc, tgt)
        scene.render.filepath = os.path.join(OUT, name + ".png")
        bpy.ops.render.render(write_still=True)
        print("RENDERED", name, flush=True)
    for im in bpy.data.images:
        if "rereee-kepala-kulit-badan" in im.name:
            im.filepath = "//rereee-kepala-kulit-badan.png"
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "caustic-rereee-leher-turun.blend"))
    with open(os.path.join(OUT, "metrik.json"), "w") as fh:
        json.dump(report, fh, indent=1)
else:
    for name in ("head-rereee", "hair-rereee", "Viseme • Lip", "Viseme • Tongue"):
        o = bpy.data.objects[name]
        report[name + "_loc_z_sebelum"] = round(o.location.z, 3)
        o.location.z -= DROP
        report[name + "_loc_z_sesudah"] = round(o.location.z, 3)
    report["frame"] = {}
    for f in (1, 60, 120, 240):
        bpy.context.scene.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        out = {}
        for name in ("leher-silinder", "head-rereee"):
            eo = bpy.data.objects[name].evaluated_get(dg)
            vs = [eo.matrix_world @ v.co for v in eo.data.vertices]
            out[name] = [round(min(v.z for v in vs), 3), round(max(v.z for v in vs), 3)]
        out["tumpang_tindih_z"] = round(out["leher-silinder"][1] - out["head-rereee"][0], 3)
        report["frame"][str(f)] = out
    print("REPORT", json.dumps(report))
    bpy.context.scene.frame_set(60)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "caustic-rereee-jalan-leher-turun.blend"))
    with open(os.path.join(OUT, "metrik-jalan.json"), "w") as fh:
        json.dump(report, fh, indent=1)
print("DONE")
