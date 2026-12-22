import bpy, math, os
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.expanduser("~/workspace/roblox-avatar-yt/Masters/Male")
scene = bpy.context.scene
scene.frame_set(1)
arm = bpy.data.objects['MASTER • Male']
if arm.animation_data:
    arm.animation_data.action = None
body = {o.name:o for o in bpy.data.objects if o.type=='MESH' and o.name.startswith('Male |')}

def mat(name, color, rough=0.85):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*color,1)
    bsdf.inputs['Roughness'].default_value = rough
    return m
M_SHIRT=mat('Kemeja putih kain',(0.92,0.91,0.88),0.9)
M_PANTS=mat('Celana hitam kain',(0.035,0.035,0.04),0.92)
M_SHOE=mat('Sepatu hitam',(0.02,0.02,0.022),0.35)
M_BTN=mat('Kancing gelap',(0.08,0.08,0.09),0.4)
M_TRIM=mat('Kemeja lis polos',(0.95,0.94,0.91),0.9)

def add_collider(ob, outer=0.02):
    m=ob.modifiers.new('Collision badan','COLLISION')
    m.settings.thickness_outer=outer; m.settings.thickness_inner=0.01
    m.settings.cloth_friction=8; m.settings.damping=0.4

proxies={}
def proxy(name,loc,dim):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o=bpy.context.object; o.name='Proxy collider '+name; o.dimensions=dim
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.display_type='WIRE'; o.hide_render=True
    proxies[name]=o
proxy('torso',(0,0,3.21),(2.0,1.0,1.6))
proxy('pelvis',(0,0,2.21),(2.0,1.0,0.42))
for sd,cx in (('L',1.5),('R',-1.5)):
    proxy('lengan'+sd,(cx,0,3.0),(1.0,1.0,1.95))
    proxy('kaki'+sd,(cx/3,0,1.1),(1.0,1.0,2.2))

OFFSET=0.08
def clone_layer(name, part_names, material, offset=OFFSET, zmin=None, xmin=None, xmax=None):
    objs=[]
    for pn in part_names:
        src=body[pn]
        me=src.data.copy()
        # weld split duplicate verts first, else corner copies offset in
        # different directions and stretch triangles back through the skin
        import bmesh
        bm=bmesh.new(); bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
        bm.to_mesh(me); bm.free()
        me.update()
        ob=bpy.data.objects.new(name+' bagian', me)
        scene.collection.objects.link(ob)
        ob.matrix_world = src.matrix_world.copy()
        for v in me.vertices:
            v.co = v.co + v.normal*offset
            if zmin is not None and v.co.z < zmin:
                v.co.z = zmin
            if xmin is not None and v.co.x < xmin: v.co.x = xmin
            if xmax is not None and v.co.x > xmax: v.co.x = xmax
        me.materials.clear(); me.materials.append(material)
        for p in me.polygons: p.use_smooth=True
        objs.append(ob)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active=objs[0]
    bpy.ops.object.join()
    ob=bpy.context.object; ob.name=name
    return ob

def add_cloth(ob, dist=0.02):
    mod=ob.modifiers.new('Cloth fisika kain','CLOTH')
    s=mod.settings
    s.quality=12; s.mass=0.08
    s.tension_stiffness=500; s.compression_stiffness=500
    s.shear_stiffness=220; s.bending_stiffness=90
    s.tension_damping=12; s.compression_damping=12; s.shear_damping=12; s.bending_damping=6
    s.air_damping=10.0
    s.vertex_group_mass='Pin'; s.pin_stiffness=1.0
    c=mod.collision_settings
    c.use_collision=True; c.collision_quality=8; c.distance_min=dist
    c.use_self_collision=False
    mod.point_cache.frame_start=1; mod.point_cache.frame_end=40
    return mod

def simulate(frames=5):
    for f in range(1,frames+1):
        scene.frame_set(f)
    bpy.context.view_layer.update()

def apply_cloth(ob):
    dg=bpy.context.evaluated_depsgraph_get()
    eo=ob.evaluated_get(dg)
    me=bpy.data.meshes.new_from_object(eo)
    old=ob.data; ob.data=me
    for m in list(ob.modifiers):
        if m.type in ('CLOTH','COLLISION'): ob.modifiers.remove(m)
    bpy.data.meshes.remove(old)
    for p in me.polygons: p.use_smooth=True

# Pin predicates per part: seam faces that touch a neighbour part stay put,
# so cloth shrink cannot open a skin gap at the junction.
def pin_pred(kind):
    if kind=='torso':   return lambda co: abs(co.x)>0.80 or co.z>3.82 or co.z<2.62
    if kind=='pelvis':  return lambda co: co.z<2.18 or co.z>2.36 or abs(co.x)>0.82
    if kind=='armL':    return lambda co: co.x<1.22
    if kind=='armR':    return lambda co: co.x>-1.22
    if kind=='legL':    return lambda co: co.x<0.22
    if kind=='legR':    return lambda co: co.x>-0.22
    return lambda co: False

def sim_part(ob, proxy_name, kind, src_name=None):
    add_collider(proxies[proxy_name],0.03)
    zs=[(ob.matrix_world@v.co).z for v in ob.data.vertices]
    z0,z1=min(zs),max(zs); band=(z1-z0)*0.22
    xs=[(ob.matrix_world@v.co).x for v in ob.data.vertices]
    x0,x1=min(xs),max(xs)
    g=ob.vertex_groups.new(name='Pin')
    idx=[]
    for v in ob.data.vertices:
        co=ob.matrix_world@v.co
        # free only flat front/back panel centres, well away from every edge;
        # all seam/edge/corner verts pinned so cloth cannot shrink open a gap
        free = (abs(v.normal.y)>0.85 and co.x>x0+0.28 and co.x<x1-0.28
                and co.z>z0+band and co.z<z1-band)
        if not free:
            idx.append(v.index)
    g.add(idx,1.0,'REPLACE')
    print(ob.name,'pinned',len(idx),'of',len(ob.data.vertices))
    add_cloth(ob, dist=0.04)
    scene.frame_set(1); simulate(5); apply_cloth(ob)
    # repair: cloth panel must never dent below the skin of its own part.
    # Push any vertex closer than 0.05 to the source part surface out to 0.065.
    if False and src_name:  # repair pulled corners back, removed
        src=body[src_name]
        dg=bpy.context.evaluated_depsgraph_get()
        eo=src.evaluated_get(dg); me=eo.to_mesh()
        sverts=[eo.matrix_world@v.co for v in me.vertices]
        spolys=[tuple(p.vertices) for p in me.polygons]
        eo.to_mesh_clear()
        # source evaluated WITH armature at frame1 action removed = rest;
        # garment clone is undeformed local, same space as source local verts:
        local_verts=[v.co.copy() for v in src.data.vertices]
        local_polys=[tuple(p.vertices) for p in src.data.polygons]
        tree=BVHTree.FromPolygons(local_verts,local_polys)
        mw=ob.matrix_world; inv=mw.inverted()
        for _ in range(3):
            moved=0
            for v in ob.data.vertices:
                co=mw@v.co
                loc,norm,idx,d=tree.find_nearest(co)
                if loc is not None and (co-loc).dot(norm)<0.05:
                    v.co=inv@(loc+norm*0.065); moved+=1
            print(ob.name,'repair push-out moved',moved)
            if not moved: break
        ob.data.update()
    for m in list(proxies[proxy_name].modifiers):
        if m.type=='COLLISION': proxies[proxy_name].modifiers.remove(m)
    return ob

def join_parts(name, objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active=objs[0]
    bpy.ops.object.join()
    ob=bpy.context.object; ob.name=name
    return ob

# Celana dua kaki terpisah: pinggul dibelah dua menyentuh di tengah
# (bentuk diam sama, tanpa celah), tiap kaki objek kain sendiri.
pants_L=join_parts('Celana kaki L lapisan',[
    sim_part(clone_layer('Celana pinggul L bagian',['Male | Player8 Pelvis'],M_PANTS,xmin=0.0),'pelvis','pelvis','Male | Player8 Pelvis'),
    sim_part(clone_layer('Celana paha L bagian',['Male | Player12 Thigh.L'],M_PANTS),'kakiL','legL','Male | Player12 Thigh.L'),
    sim_part(clone_layer('Celana betis L bagian',['Male | Player11 Shin.L'],M_PANTS),'kakiL','legL','Male | Player11 Shin.L'),
])
pants_R=join_parts('Celana kaki R lapisan',[
    sim_part(clone_layer('Celana pinggul R bagian',['Male | Player8 Pelvis'],M_PANTS,xmax=0.0),'pelvis','pelvis','Male | Player8 Pelvis'),
    sim_part(clone_layer('Celana paha R bagian',['Male | Player15 Thigh.R'],M_PANTS),'kakiR','legR','Male | Player15 Thigh.R'),
    sim_part(clone_layer('Celana betis R bagian',['Male | Player14 Shin.R'],M_PANTS),'kakiR','legR','Male | Player14 Shin.R'),
])

# Kemeja: torso sendiri, lengan kanan kiri objek kain sendiri,
# menyentuh torso di jahitan bahu (bentuk diam sama, tanpa celah).
shirt_torso=sim_part(clone_layer('Kemeja badan lapisan',['Male | Player9 TorsoUpper'],M_SHIRT),'torso','torso','Male | Player9 TorsoUpper')
shirt_L=join_parts('Kemeja lengan L lapisan',[
    sim_part(clone_layer('Kemeja lengan atas L bagian',['Male | Player6 UpperArm.L'],M_SHIRT),'lenganL','armL','Male | Player6 UpperArm.L'),
    sim_part(clone_layer('Kemeja lengan bawah L bagian',['Male | Player5 Forearm.L'],M_SHIRT),'lenganL','armL','Male | Player5 Forearm.L'),
])
shirt_R=join_parts('Kemeja lengan R lapisan',[
    sim_part(clone_layer('Kemeja lengan atas R bagian',['Male | Player4 UpperArm.R'],M_SHIRT),'lenganR','armR','Male | Player4 UpperArm.R'),
    sim_part(clone_layer('Kemeja lengan bawah R bagian',['Male | Player3 Forearm.R'],M_SHIRT),'lenganR','armR','Male | Player3 Forearm.R'),
])

shoes_L=clone_layer('Sepatu L lapisan',['Male | Player10 Boot.L'], M_SHOE, 0.055, zmin=0.005, xmin=0.0)
shoes_R=clone_layer('Sepatu R lapisan',['Male | Player13 Boot.R'], M_SHOE, 0.055, zmin=0.005, xmax=0.0)

# Anti-bolong repair: push any garment vertex closer than MIN_D to the body
# surface out along the body normal to TARGET_D. Two passes.
scene.frame_set(1)
dg=bpy.context.evaluated_depsgraph_get()
trees=[]
for o in body.values():
    eo=o.evaluated_get(dg); me=eo.to_mesh()
    verts=[eo.matrix_world@v.co for v in me.vertices]
    polys=[tuple(p.vertices) for p in me.polygons]
    eo.to_mesh_clear()
    trees.append(BVHTree.FromPolygons(verts,polys))
MIN_D, TARGET_D = 0.0, 0.035
for ob in ():
    mw=ob.matrix_world; inv=mw.inverted()
    for _ in range(2):
        moved=0
        for v in ob.data.vertices:
            co=mw@v.co
            best=None
            for t in trees:
                loc,norm,idx,d=t.find_nearest(co)
                if loc is not None and (best is None or d<best[0]):
                    best=(d,(co-loc).dot(norm),loc,norm)
            if best and best[1]<MIN_D:
                new=best[2]+best[3]*TARGET_D
                v.co=inv@new; moved+=1
        print(ob.name,'push-out pass moved',moved)
    ob.data.update()

# Seam bridge panels, tucked just inside the layer offset so they only
# show where a junction gap would otherwise expose skin.
def bridge(name, loc, dim, material, weights):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o=bpy.context.object; o.name=name; o.dimensions=dim
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    # bevel the slab so it does not read as a sharp board
    bev=o.modifiers.new('Bevel','BEVEL'); bev.width=0.05; bev.segments=2
    dg=bpy.context.evaluated_depsgraph_get()
    eo=o.evaluated_get(dg); me=bpy.data.meshes.new_from_object(eo)
    old=o.data; o.data=me; o.modifiers.remove(bev); bpy.data.meshes.remove(old)
    me.materials.append(material)
    for p in me.polygons: p.use_smooth=True
    for gname,w in weights:
        g=o.vertex_groups.new(name=gname)
        g.add(list(range(len(me.vertices))),w,'REPLACE')
    return o

details=[]
# Jembatan ketiak/selangkangan/pinggul dibuang: selaput itu yang
# menyatukan kain antar bagian saat lengan diangkat / kaki melangkah.

def ring_pts(cx,cy,a,b,z,n=48,exp=9.0):
    pts=[]
    for i in range(n):
        t=2*math.pi*i/n; c,s=math.cos(t),math.sin(t)
        pts.append((cx+a*math.copysign(abs(c)**(2/exp),c), cy+b*math.copysign(abs(s)**(2/exp),s), z))
    return pts
def tube(name,rings,material):
    verts=[];faces=[];starts=[];n=rings[0][5]
    for cx,cy,a,b,z,nn in rings:
        starts.append(len(verts)); verts+=ring_pts(cx,cy,a,b,z,n)
    for r in range(len(rings)-1):
        for i in range(n):
            j=(i+1)%n; faces.append((starts[r]+i,starts[r]+j,starts[r+1]+j,starts[r+1]+i))
    me=bpy.data.meshes.new(name); me.from_pydata(verts,[],faces); me.update()
    ob=bpy.data.objects.new(name,me); scene.collection.objects.link(ob)
    me.materials.append(material)
    for p in me.polygons: p.use_smooth=True
    return ob

# NO collar. Plain neckline: shirt layer top face only.
wb=tube('Celana ban pinggang',[(0,0,1.09,0.59,2.36,56),(0,0,1.10,0.60,2.52,56)],M_PANTS)
details.append(wb)
for side,cx in (('L',1.5),('R',-1.5)):
    details.append(tube(f'Kemeja manset {side}',[(cx,0,0.585,0.585,2.26,40),(cx,0,0.59,0.59,2.42,40)],M_TRIM))
bpy.ops.mesh.primitive_cube_add(location=(0,-0.615,3.18))
pl=bpy.context.object; pl.name='Kemeja plaket kancing'; pl.dimensions=(0.16,0.035,1.50)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
pl.data.materials.append(M_TRIM); details.append(pl)
for i,z in enumerate([3.84,3.58,3.32,3.06,2.80,2.56]):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=0.045,location=(0,-0.645,z))
    bt=bpy.context.object; bt.name=f'Kancing {i+1}'; bt.scale=(1,0.45,1)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    bt.data.materials.append(M_BTN); details.append(bt)
bpy.ops.mesh.primitive_cube_add(location=(0.48,-0.605,3.52))
pk=bpy.context.object; pk.name='Kemeja saku dada'; pk.dimensions=(0.34,0.03,0.38)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
pk.data.materials.append(M_TRIM); details.append(pk)

garments=[pants_L,pants_R,shirt_torso,shirt_L,shirt_R,shoes_L,shoes_R]+details

def region_weights(ob,co):
    x,z=co.x,co.z; name=ob.name
    def blend(z,z0,z1,g0,g1):
        t=max(0.0,min(1.0,(z-z0)/(z1-z0)))
        return [(g0,1-t),(g1,t)] if 0<t<1 else [(g0 if t==0 else g1,1.0)]
    if 'manset' in name: return [(f"Forearm.{'L' if x>0 else 'R'}",1.0)]
    if 'ban pinggang' in name: return blend(z,2.35,2.55,'Pelvis','Spine')
    return blend(z,2.95,3.25,'Spine','Chest')


# Bersihkan bobot silang: kain tiap bagian hanya ikut tulang bagiannya,
# jadi lengan terangkat tidak menarik kain torso, kaki melangkah
# tidak menarik kain kaki sebelah. Bentuk diam tidak berubah.
ALLOWED={
 'Celana kaki L lapisan':{'Pelvis','Spine','Thigh.L','Shin.L','Boot.L'},
 'Celana kaki R lapisan':{'Pelvis','Spine','Thigh.R','Shin.R','Boot.R'},
 'Kemeja badan lapisan':{'Pelvis','Spine','Chest','Neck'},
 'Kemeja lengan L lapisan':{'Clavicle.L','UpperArm.L','Forearm.L','Hand.L'},
 'Kemeja lengan R lapisan':{'Clavicle.R','UpperArm.R','Forearm.R','Hand.R'},
 'Sepatu L lapisan':{'Boot.L','Shin.L'},
 'Sepatu R lapisan':{'Boot.R','Shin.R'},
}
for ob in garments:
    allowed=ALLOWED.get(ob.name)
    if not allowed: continue
    for g in list(ob.vertex_groups):
        if g.name not in allowed:
            ob.vertex_groups.remove(g)
    gidx={g.index:g.name for g in ob.vertex_groups}
    for v in ob.data.vertices:
        tot=sum(ge.weight for ge in v.groups)
        if tot>0.0001 and abs(tot-1.0)>0.001:
            for ge in v.groups:
                ob.vertex_groups[gidx[ge.group]].add([v.index],ge.weight/tot,'REPLACE')
    print(ob.name,'bobot bersih',[g.name for g in ob.vertex_groups])

bone_names={b.name for b in arm.data.bones}
for ob in garments:
    for g in list(ob.vertex_groups):
        if g.name not in bone_names:
            ob.vertex_groups.remove(g)
    has_weights = any(len(v.groups)>0 for v in ob.data.vertices)
    if not has_weights:
        groups={}
        for v in ob.data.vertices:
            co=ob.matrix_world@v.co
            for gname,w in region_weights(ob,co):
                if w<=0.001: continue
                if gname not in groups: groups[gname]=ob.vertex_groups.new(name=gname)
                groups[gname].add([v.index],w,'REPLACE')
    mod=ob.modifiers.new('Armature','ARMATURE'); mod.object=arm
    ob.parent=arm
    wn=ob.modifiers.new('WeightedNormal','WEIGHTED_NORMAL'); wn.keep_sharp=True

for o in proxies.values():
    o.hide_render=True

act=bpy.data.actions.get('01 | Walk')
if not arm.animation_data: arm.animation_data_create()
arm.animation_data.action=act
scene.frame_start=1; scene.frame_end=96
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,'doctor.blend'))
print("SAVED lapisan v11 kain terpisah per bagian tanpa kerah", [o.name for o in garments])
