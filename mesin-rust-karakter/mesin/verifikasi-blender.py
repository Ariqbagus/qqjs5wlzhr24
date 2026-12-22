import bpy, sys, json
argv = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=argv[0])
out = {"berkas": argv[0], "objek": []}
for ob in bpy.context.scene.objects:
    info = {"nama": ob.name, "tipe": ob.type}
    if ob.type == "MESH":
        info["vertex"] = len(ob.data.vertices)
        info["poligon"] = len(ob.data.polygons)
        info["grup_bobot"] = [g.name for g in ob.vertex_groups]
    if ob.type == "ARMATURE":
        info["tulang"] = [b.name for b in ob.data.bones]
    out["objek"].append(info)
print("VERIFIKASI_JSON:" + json.dumps(out))
