import bpy, os, math, json
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.expanduser("~/workspace/roblox-avatar-yt/Masters/Male")
scene = bpy.context.scene
body = [o for o in bpy.data.objects if o.type=='MESH' and o.name.startswith('Male |')]
garments = [o for o in bpy.data.objects if o.type=='MESH' and any(k in o.name for k in
    ('Kemeja','Celana','Sepatu','Kancing'))]
print("GARMENTS", [o.name for o in garments])

def eval_mesh(o, dg):
    eo = o.evaluated_get(dg)
    me = eo.to_mesh()
    verts = [eo.matrix_world @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    eo.to_mesh_clear()
    return verts, polys

# BVH all Walk frames
report = {}
total = 0; worst = (0,0)
per_frame = []
for f in range(1, 97):
    scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    body_trees = []
    for o in body:
        v,p = eval_mesh(o, dg)
        body_trees.append((o.name, BVHTree.FromPolygons(v,p)))
    frame_total = 0
    for g in garments:
        v,p = eval_mesh(g, dg)
        if not p: continue
        gt = BVHTree.FromPolygons(v,p)
        for bname, bt in body_trees:
            pairs = gt.overlap(bt)
            if pairs:
                frame_total += len(pairs)
                key = f"{g.name} vs {bname}"
                report[key] = report.get(key,0)+len(pairs)
    per_frame.append(frame_total)
    total += frame_total
    if frame_total > worst[1]: worst = (f, frame_total)
print("BVH total pairs 1-96:", total, "worst frame:", worst)
print("BVH per frame min/med/max:", min(per_frame), sorted(per_frame)[48], max(per_frame))
for k,v in sorted(report.items(), key=lambda kv:-kv[1]):
    print("BVH", v, k)
json.dump({"total":total,"worst":worst,"per_frame":per_frame,"pairs":report},
          open(os.path.join(OUT,"doctor-bvh.json"),"w"), indent=1)

# signed distance sample at rest-ish frame 1: garment verts to nearest body surface
scene.frame_set(1)
dg = bpy.context.evaluated_depsgraph_get()
trees=[]
for o in body:
    v,p = eval_mesh(o,dg); trees.append(BVHTree.FromPolygons(v,p))
import statistics
for g in garments:
    v,p = eval_mesh(g,dg)
    ds=[]
    for co in v[::max(1,len(v)//300)]:
        best=None
        for t in trees:
            loc,norm,idx,d = t.find_nearest(co)
            if loc is not None and (best is None or d<best[0]):
                best=(d, (co-loc).dot(norm))
        if best: ds.append(best[1])
    if ds:
        neg=sum(1 for d in ds if d<0)
        print(f"DIST {g.name}: n={len(ds)} min={min(ds):.4f} median={statistics.median(ds):.4f} neg={neg}")

# renders
scene.render.engine = 'CYCLES'
scene.cycles.samples = 16
scene.cycles.device = 'CPU'
scene.render.resolution_x = 560
scene.render.resolution_y = 700
scene.render.resolution_percentage = 100
# world grey
w = bpy.data.worlds['World'] if 'World' in bpy.data.worlds else bpy.data.worlds.new('World')
scene.world = w; w.use_nodes=True
w.node_tree.nodes['Background'].inputs[0].default_value=(0.32,0.35,0.38,1)
w.node_tree.nodes['Background'].inputs[1].default_value=0.6

cam_data = bpy.data.cameras.new('CamBaju')
cam = bpy.data.objects.new('CamBaju', cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
cam_data.lens = 55

def look_at(cam, target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z','Y').to_euler()

def center_at(frame):
    scene.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    pts=[]
    for o in body:
        v,p = eval_mesh(o,dg); pts+=v
    cx=sum(v.x for v in pts)/len(pts); cy=sum(v.y for v in pts)/len(pts)
    return cx,cy

views = [
    ('depan', 1, (0,-11,2.7), (0,0,2.55)),
    ('45', 1, (-7.5,-7.5,3.1), (0,0,2.55)),
    ('samping', 1, (-11,0,2.7), (0,0,2.55)),
    ('belakang', 1, (0,11,2.9), (0,0,2.55)),
    ('wajah-dekat', 1, (0.7,-3.4,4.55), (0,0,4.35)),
    ('zoom-celana', 1, (0,-5.2,1.35), (0,0,1.25)),
    ('zoom-baju', 1, (0,-6.0,3.25), (0,0,3.1)),
]
arm=bpy.data.objects['MASTER • Male']
saved_action=arm.animation_data.action
arm.animation_data.action=None
for name, frame, loc, tgt in views:
    scene.frame_set(frame)
    cam.location = loc; look_at(cam, tgt)
    scene.render.filepath = os.path.join(OUT, f'doctor-{name}.png')
    bpy.ops.render.render(write_still=True)
    print("RENDER", name)

arm.animation_data.action=saved_action
# walk frame: find frame with legs split, use 30, camera follows body center
for frame in (24, 48):
    cx,cy = center_at(frame)
    scene.frame_set(frame)
    cam.location = (cx-6.5, cy-8.5, 3.2); look_at(cam,(cx,cy,2.4))
    scene.render.filepath = os.path.join(OUT, f'doctor-jalan-{frame}.png')
    bpy.ops.render.render(write_still=True)
    print("RENDER jalan", frame, cx, cy)
# pose lengan diangkat ke samping: kain lengan ikut lengan, torso tetap
import math
from mathutils import Quaternion, Matrix
arm.animation_data.action=None
scene.frame_set(1)
for bn,ang in (('UpperArm.L',-75),('UpperArm.R',75)):
    pb=arm.pose.bones[bn]
    bpy.context.view_layer.update()
    head=pb.head.copy()
    Rw=Quaternion((0,1,0), math.radians(ang)).to_matrix().to_4x4()
    pb.matrix = Matrix.Translation(head) @ Rw @ Matrix.Translation(-head) @ pb.matrix
    bpy.context.view_layer.update()
    print("POSE",bn,tuple(round(v,2) for v in pb.tail))
cam.location=(0,-13,3.0); look_at(cam,(0,0,2.7))
scene.render.filepath=os.path.join(OUT,'doctor-pose-angkat.png')
bpy.ops.render.render(write_still=True)
print("RENDER pose-angkat")
print("DONE")
