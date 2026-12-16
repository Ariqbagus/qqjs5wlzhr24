# Specific calibration for Damia_bluewhite / Handle2Mtl on the Female rest mesh.
import bpy as b,numpy as np, os,math,glob,sys,json,struct,bmesh
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[1]
def extract():
    path=root/'Roblox Animation/avatar/cewek/Damia_bluewhite.glb'
    with path.open('rb') as f:
        f.seek(12);size,_=struct.unpack('II',f.read(8));g=json.loads(f.read(size));f.read(8);binary=f.read()
    def data(i):
        a=g['accessors'][i];view=g['bufferViews'][a['bufferView']];dt=np.dtype({5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']]);dim={'VEC2':2,'VEC3':3,'SCALAR':1}[a['type']];return np.ndarray((a['count'],dim),dt,binary,view.get('byteOffset',0)+a.get('byteOffset',0),strides=(view.get('byteStride',dim*dt.itemsize),dt.itemsize))
    part=next(p for p in g['meshes'][0]['primitives'] if g['materials'][p['material']]['name']=='Handle2Mtl');q=g['materials'][part['material']]['pbrMetallicRoughness']['baseColorTexture']['index'];bv=g['bufferViews'][g['images'][g['textures'][q]['source']]['bufferView']];start=bv.get('byteOffset',0)
    return data(part['attributes']['POSITION'])[:,[0,2,1]]*[-1,1,1],data(part['indices']).reshape(-1,3),data(part['attributes']['TEXCOORD_0']),binary[start:start+bv['byteLength']]

def ease(t):t=np.clip(t,0,1);return t*t*(3-2*t)
def fit(v):
    x,y,z=v.T;u=abs(x);k=np.sign(x)
    # Piecewise cross-sections: source and target centre line / width / depth.
    def interp(zs,vals):return np.interp(z,zs,vals)
    heights=[-1.15,-.93,-.63,-.4,-.1,.13,.32,.55,.67];fn=lambda a:interp(heights,a)
    srcx=fn([1.088,1.016,.923,.875,.788,.724,.65,.52,.46]);srcy=fn([-.27,-.236,-.158,-.111,-.054,-.02,-.022,-.02,-.02]);tx=fn([1.308,1.249,1.135,1.036,.888,.753,.638,.522,.47]);ty=fn([-.168,-.116,-.045,.003,.038,.021,.0,.0,.0]);tz=fn([2.955,3.204,3.56,3.84,4.16,4.46,4.68,4.89,5.02])
    arm=ease((u-.42)/.19);arm=np.maximum(arm,ease((-.45-z)/.13));arm*=1-ease((z-.32)/.32)*.37
    ax=tx+(u-srcx)*.90+.065*ease((-.2-z)/.38);ay=ty+(y-srcy)*.96
    bx=u*fn([1,1,1,1.02,1.04,1.08,1.13,1.08,1.04]);by=y*fn([1,1,1,1.02,1.22,1.31,1.19,.85,.76])+fn([0,0,0,-.07,-.093,-.071,-.054,0,0]);bz=4.356+z*1.054
    out=np.stack([k*(ax*arm+bx*(1-arm)),ay*arm+by*(1-arm),tz*arm+bz*(1-arm)],axis=1)
    # Preserve elbow room under maximum flexion.
    out[:,0]-=k*.035*np.exp(-((out[:,2]-3.923)/.205)**2)*ease((abs(out[:,0])-.93)/.17)
    w={};spine=ease((4.39-bz)/.64);neck=ease((bz-4.78)/.4)*ease((.37-u)/.22);w['Spine']=(1-arm)*spine;w['Chest']=(1-arm)*(1-spine-neck);w['Neck']=(1-arm)*neck
    for s,sign in [('.L',1),('.R',-1)]:
        A=arm*(sign*x>0);shoulder=ease((tz-4.38)/.52)*ease((.82-u)/.46);elbow=ease((4.11-tz)/.47);w['UpperArm'+s]=A*(1-shoulder-elbow);w['Clavicle'+s]=A*shoulder;w['Forearm'+s]=A*elbow
    return out,w

def build(a):
    import tempfile
    v,t,uv,tex=extract();xyz,w=fit(v);me=b.data.meshes.new('Damia • knit');me.from_pydata(xyz.tolist(),[],t.tolist());me.update();o=b.data.objects.new('Damia • balloon sleeves',me);b.context.scene.collection.objects.link(o);o.parent=a
    for n,weights in w.items():
        group=o.vertex_groups.new(name=n)
        for i in np.where(weights>0)[0]:group.add([int(i)],float(weights[i]),'REPLACE')
    layer=me.uv_layers.new(name='UV');layer.data.foreach_set('uv',(uv[t.ravel()]*[1,-1]+[0,1]).astype('f').ravel());bm=bmesh.new();bm.from_mesh(me);bmesh.ops.remove_doubles(bm,verts=bm.verts[:],dist=.000005);# Remove the disconnected narrow strap crossing the other surface. Open the solid export at its intersections with the rest-body envelope.
    bm.verts.ensure_lookup_table();seed=min(bm.verts,key=lambda p:p.co.z);keep={seed};todo=[seed]
    while todo:
        src=todo.pop()
        for e in src.link_edges:
            dst=e.other_vert(src)
            if dst not in keep:keep.add(dst);todo.append(dst)
    bmesh.ops.delete(bm,geom=[p for p in bm.verts if p not in keep],context='VERTS')
    body=next(o for o in a.children if o.name.startswith('Wira07'));tree=BVHTree.FromPolygons([p.co[:] for p in body.data.vertices],[tuple(f.vertices) for f in body.data.polygons],all_triangles=True)
    def clearance(v):
        near,n,_,dist=tree.find_nearest(v.co);return dist*(1 if n.dot(v.co-near)>0 else -1)
    for _ in range(2):
        D={p:clearance(p) for p in bm.verts};edges=[e for e in bm.edges if min(D[p] for p in e.verts)<.09 and e.calc_length()>.058]
        bmesh.ops.subdivide_edges(bm,edges=edges,cuts=1,use_grid_fill=True);bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bmesh.ops.delete(bm,geom=[p for p in bm.verts if clearance(p)<(.085 if 3.92<p.co.z<4.39 and .47<abs(p.co.x)<.745 and abs(p.co.y)<.29 else .026)],context='VERTS');bmesh.ops.delete(bm,geom=[p for p in bm.verts if not p.link_faces],context='VERTS')
    bm.to_mesh(me);bm.free();me.update()
    for f in me.polygons:f.use_smooth=True
    m=b.data.materials.new('Damia | charcoal knit');m.use_nodes=True;m.diffuse_color=(.04,.04,.06,1);nt=m.node_tree;bs=nt.nodes['Principled BSDF'];bs.inputs['Roughness'].default_value=.77;bs.inputs['Sheen Weight'].default_value=.095;tx=nt.nodes.new('ShaderNodeTexImage')
    with tempfile.TemporaryDirectory() as folder:
        p=Path(folder)/'Damia.png';p.write_bytes(tex);tx.image=b.data.images.load(str(p));tx.image.pack();tx.image.filepath='//Damia.png'
    tx.location=(-650,190);mix=nt.nodes.new('ShaderNodeHueSaturation');mix.inputs['Value'].default_value=1.9;mix.location=(-320,150);nt.links.new(tx.outputs[0],mix.inputs['Color']);nt.links.new(mix.outputs[0],bs.inputs['Base Color']);me.materials.append(m)
    arm=o.modifiers.new('Female | sleeve skin','ARMATURE');arm.object=a;arm.use_deform_preserve_volume=True
    return o
