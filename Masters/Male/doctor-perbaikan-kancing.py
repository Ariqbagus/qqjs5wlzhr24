"""Perbaiki plaket + kancing Adam: mengikuti permukaan dada, menyatu, rapi.

Sebab lama: plaket kubus lurus kaku (belakang y=-0.598) di atas dada
bergelombang (y -0.576..-0.627), jadi atasnya melayang, kancing atas
melayang 0.049 dari dada, bahan lis lebih terang dari kemeja, ujung bawah
menggantung di atas ban pinggang, saku kotak tempelan.

Baru: plaket grid mengikuti permukaan dada hasil raycast (offset 0.008,
tepi feather ke permukaan), bahan sama persis kemeja, jahitan putus-putus
di dua tepi, kancing cakram mutiara rata menempel (belakang tertanam di
plaket), jarak sama 0.25, lubang kancing empat titik, saku dibuang.
Bobot tiap vertex disalin dari vertex kemeja terdekat supaya plaket dan
kancing bergerak persis mengikuti kain di bawahnya.
"""
import bpy, math, os
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.expanduser("~/workspace/roblox-avatar-yt/Masters/Male")
scene = bpy.context.scene
arm = bpy.data.objects['MASTER • Male']
saved_action = arm.animation_data.action if arm.animation_data else None
if arm.animation_data:
    arm.animation_data.action = None
for pb in arm.pose.bones:
    pb.matrix_basis.identity()
scene.frame_set(1)
bpy.context.view_layer.update()

shirt = bpy.data.objects['Kemeja badan lapisan']
dg = bpy.context.evaluated_depsgraph_get()
eo = shirt.evaluated_get(dg)
sme = eo.to_mesh()
sverts = [eo.matrix_world @ v.co for v in sme.vertices]
spolys = [tuple(p.vertices) for p in sme.polygons]
eo.to_mesh_clear()
tree = BVHTree.FromPolygons(sverts, spolys)

def surf_y(x, z):
    loc, norm, idx, dist = tree.ray_cast(Vector((x, -2.0, z)), Vector((0, 1, 0)))
    if loc is None:
        # fallback: nearest front vertex
        cand = [v for v in sverts if abs(v.x - x) < 0.2 and abs(v.z - z) < 0.2]
        return min(v.y for v in cand)
    return loc.y

# bobot dari vertex kemeja terdekat (urutan vertex evaluated = asli)
shirt_groups = {g.index: g.name for g in shirt.vertex_groups}
def nearest_weights(co):
    best, bd = None, 1e9
    for i, v in enumerate(sverts):
        d = (v - co).length_squared
        if d < bd:
            bd, best = d, i
    return [(shirt_groups[ge.group], ge.weight)
            for ge in shirt.data.vertices[best].groups if ge.weight > 0.001]

def mat(name, color, rough=0.85):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Roughness'].default_value = rough
    return m

M_SHIRT = bpy.data.materials['Kemeja putih kain']
M_STITCH = mat('Jahitan plaket', (0.36, 0.36, 0.38), 0.9)
M_BTN = mat('Kancing mutiara', (0.60, 0.60, 0.58), 0.32)
M_HOLE = mat('Lubang kancing', (0.16, 0.16, 0.17), 0.6)

# buang plaket, kancing, saku lama
for name in (['Kemeja plaket kancing', 'Kemeja saku dada', 'Kemeja jahitan plaket']
             + [f'Kancing {i}' for i in range(1, 7)]
             + [f'Kancing {i} lubang' for i in range(1, 7)]):
    ob = bpy.data.objects.get(name)
    if ob:
        bpy.data.objects.remove(ob, do_unlink=True)

def finish(ob, material, smooth=True):
    ob.data.materials.append(material)
    for p in ob.data.polygons:
        p.use_smooth = smooth
    # bobot dari kemeja terdekat
    groups = {}
    for v in ob.data.vertices:
        for gname, w in nearest_weights(v.co):
            if gname not in groups:
                groups[gname] = ob.vertex_groups.new(name=gname)
            groups[gname].add([v.index], w, 'REPLACE')
    mod = ob.modifiers.new('Armature', 'ARMATURE')
    mod.object = arm
    ob.parent = arm
    wn = ob.modifiers.new('WeightedNormal', 'WEIGHTED_NORMAL')
    wn.keep_sharp = True
    return ob

def mesh_obj(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    return ob

# --- plaket mengikuti permukaan dada ---
Z_TOP, Z_BOT = 3.92, 2.48
xs = [-0.085, -0.072, -0.04, 0.0, 0.04, 0.072, 0.085]
# offset proud per kolom: tengah 0.008, tepi feather 0.001
offs = [0.001, 0.006, 0.008, 0.008, 0.008, 0.006, 0.001]
zs = [Z_BOT + i * 0.04 for i in range(int((Z_TOP - Z_BOT) / 0.04) + 1)]
verts, faces = [], []
for zi, z in enumerate(zs):
    # feather ujung atas/bawah plaket ke permukaan
    end_f = min(1.0, min(zi, len(zs) - 1 - zi) / 2.0)
    for x, off in zip(xs, offs):
        verts.append((x, surf_y(x, z) - off * end_f - 0.0005, z))
nx = len(xs)
for zi in range(len(zs) - 1):
    for xi in range(nx - 1):
        a = zi * nx + xi
        faces.append((a, a + 1, a + 1 + nx, a + nx))
placket = mesh_obj('Kemeja plaket kancing', verts, faces)
# ketebalan ke dalam (ke arah dada) supaya tepi tidak tembus pandang
sol = placket.modifiers.new('Solidify', 'SOLIDIFY')
sol.thickness = 0.006
sol.offset = 1.0  # tumbuh ke +normal; normal muka depan -Y, jadi ke luar... dibalik di bawah
# normal grid: urutan wajah membuat normal ke -Y (depan). offset -1 = ke dalam dada
sol.offset = -1.0
dg = bpy.context.evaluated_depsgraph_get()
eo = placket.evaluated_get(dg)
new_me = bpy.data.meshes.new_from_object(eo)
old = placket.data
placket.data = new_me
placket.modifiers.remove(sol)
bpy.data.meshes.remove(old)
finish(placket, M_SHIRT)
print('plaket verts', len(placket.data.vertices))

# --- jahitan putus-putus dua tepi plaket ---
sverts_out, sfaces = [], []
for sx in (-0.062, 0.062):
    z = Z_BOT + 0.05
    while z < Z_TOP - 0.07:
        z2 = z + 0.034
        base = len(sverts_out)
        for (x, zz) in [(sx - 0.0035, z), (sx + 0.0035, z), (sx + 0.0035, z2), (sx - 0.0035, z2)]:
            sverts_out.append((x, surf_y(x, zz) - 0.0095, zz))
        sfaces.append((base, base + 1, base + 2, base + 3))
        z += 0.058
stitch = mesh_obj('Kemeja jahitan plaket', sverts_out, sfaces)
finish(stitch, M_STITCH, smooth=False)
print('jahitan verts', len(stitch.data.vertices))

# --- kancing cakram mutiara, jarak sama, rata menempel ---
# profil lathe: (radius, y relatif dari belakang kancing, -Y keluar)
profile = [(0.0, 0.0), (0.030, 0.0), (0.038, -0.004), (0.040, -0.008),
           (0.037, -0.013), (0.030, -0.0155), (0.0, -0.0165)]
SEG = 28
button_zs = [3.80, 3.55, 3.30, 3.05, 2.80, 2.55]
for bi, z in enumerate(button_zs):
    y_back = surf_y(0.0, z) - 0.004  # tertanam di plaket (permukaan plaket -0.008)
    verts, faces = [], []
    ring_start = []
    for r, dy in profile:
        ring_start.append(len(verts))
        if r == 0.0:
            verts.append((0.0, y_back + dy, z))
        else:
            for i in range(SEG):
                t = 2 * math.pi * i / SEG
                verts.append((r * math.cos(t), y_back + dy, z + r * math.sin(t)))
    for pi in range(len(profile) - 1):
        r0, r1 = profile[pi][0], profile[pi + 1][0]
        s0, s1 = ring_start[pi], ring_start[pi + 1]
        if r0 == 0.0:
            for i in range(SEG):
                faces.append((s0, s1 + (i + 1) % SEG, s1 + i))
        elif r1 == 0.0:
            for i in range(SEG):
                faces.append((s0 + i, s0 + (i + 1) % SEG, s1))
        else:
            for i in range(SEG):
                j = (i + 1) % SEG
                faces.append((s0 + i, s0 + j, s1 + j, s1 + i))
    btn = mesh_obj(f'Kancing {bi + 1}', verts, faces)
    finish(btn, M_BTN)
    # empat lubang titik di muka kancing
    hv, hf = [], []
    y_front = y_back - 0.0168
    for dx, dz in [(-0.011, -0.011), (0.011, -0.011), (-0.011, 0.011), (0.011, 0.011)]:
        base = len(hv)
        for i in range(10):
            t = 2 * math.pi * i / 10
            hv.append((dx + 0.0042 * math.cos(t), y_front, z + dz + 0.0042 * math.sin(t)))
        hf.append(tuple(base + i for i in range(10)))
    holes = mesh_obj(f'Kancing {bi + 1} lubang', hv, hf)
    finish(holes, M_HOLE, smooth=False)
    print(f'kancing {bi + 1} z={z} surf_y={surf_y(0.0, z):.4f} y_back={y_back:.4f} y_front={y_front:.4f}')

# pulihkan aksi Walk
if saved_action:
    arm.animation_data.action = saved_action
scene.frame_start = 1
scene.frame_end = 96
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'doctor.blend'))
print('SAVED perbaikan kancing v12, saku dibuang')
