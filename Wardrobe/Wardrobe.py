"""Female Wardrobe | Blender 5.2. Text Editor > Run Script, then 3D View > N > Outfit.
Profiles are JSON data. No network access or automatic script execution required.
"""
import bpy as b, numpy as np, math, json, os, re
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path
from math import pi, sin, cos
PREFIX='Outfit • '

def rig():
    a=next((o for o in b.context.scene.objects if o.type=='ARMATURE' and o.get('master_body')=='Female'),None)
    if not a:raise ValueError('Butuh rig Female')
    body=next((o for o in a.children if o.type=='MESH' and o.name.startswith('Wira07 x Rip09')),None)
    if not body or len(body.data.vertices)!=24469:raise ValueError('Topologi Female tidak cocok')
    return a,body

def read_profile(text):
    p=json.loads(text);a,_=rig()
    if p['master_body']!=a['master_body']:raise ValueError('master_body tidak sesuai')
    if not re.fullmatch('[A-Za-z0-9 _-]{1,36}',p['name']):raise ValueError('Nama profil tidak valid')
    for section,fields in [('surface','top panel trim skin leggings shoes sole'),('skirt','color accent hem')]:
        for key in fields.split():
            if not re.fullmatch('[a-fA-F0-9]{6}',p[section][key]):raise ValueError('Warna harus 6 digit hex')
    for sec,fields in [('surface',[('sleeve',3,4.5)]),('skirt',[('length',1.4,2.15),('flare',.14,.33),('pleats',6,16),('clearance',.055,.14)]),('physics',[('quality',3,14),('mass',.04,.6),('bending',.05,5),('collision_distance',.01,.06),('damping',0,8)])]:
        for key,lo,hi in fields:
            if not lo<=p[sec][key]<=hi:raise ValueError(f'{key} harus {lo}..{hi}')
    if type(p['physics']['self_collision'])!=bool or not all(type(v)==int for v in [p['skirt']['pleats'],p['physics']['quality']]):raise ValueError('Periksa tipe data profil')
    return p

def profile(name):return read_profile(b.data.texts['Item.'+name+'.json'].as_string())
def item(tag):return next((o for o in b.context.scene.objects if o.get('_outfit')==tag),None)
def clean():
    if item('outer'):outer_toggle()
    for ob in list(b.context.scene.objects):
        if ob.get('_outfit') not in ('shell','proxy','skirt'):continue
        me=ob.data;b.data.objects.remove(ob,do_unlink=True)
        if not me.users:b.data.meshes.remove(me)
    for m in list(b.data.materials):
        if not m.users and m.name.startswith(PREFIX):b.data.materials.remove(m)
    a,body=rig()
    if '_outfit_hidden' in body:
        body.hide_render=body['_outfit_hidden'];body.hide_set(body['_outfit_eye']);del body['_outfit_hidden'];del body['_outfit_eye']
    sc=b.context.scene
    for k in ['outfit_name','outfit_report','outfit_state','outfit_profile','outfit_action','outfit_slots']:
        if k in sc:del sc[k]

def link(o,tag):
    o['_outfit']=tag;o.name=PREFIX+tag.title();sc=b.context.scene;c=sc.collection.children.get('Wardrobe')
    if not c:c=b.data.collections.new('Wardrobe');sc.collection.children.link(c)
    c.objects.link(o);return o

def rgb(h):return tuple(((x/255+.055)/1.055)**2.4 for x in bytes.fromhex(h))+(1.,)
def material(name,h):
    m=b.data.materials.new(PREFIX+name);m.diffuse_color=rgb(h);m.use_nodes=True;bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=rgb(h);bs.inputs['Roughness'].default_value=.68;bs.inputs['Sheen Weight'].default_value=.085;return m

def style(sh,p):
    me=sh.data;previous=list(me.materials);me.materials.clear()
    for m in previous:
        if m and m.users==0 and m.name.startswith(PREFIX):b.data.materials.remove(m)
    stops=[(0,'sole'),(.105,'shoes'),(.38,'shoe_trim'),(.44,'shoes'),(.63,'sole'),(.68,'leggings'),(2.28,'leg_trim'),(2.33,'leggings'),(3.39,'panel'),(3.53,'top'),(4.56,'trim'),(4.605,'panel'),(4.78,'trim'),(4.84,'top'),(4.985,'skin')]
    p=dict(p);p.setdefault('shoe_trim',p['panel']);p.setdefault('leg_trim',p['trim'])
    cuff=p['sleeve'];sleeve=[(0,'skin'),(cuff,'trim'),(cuff+.065,'top'),(cuff+.105,'trim'),(cuff+.13,'top'),(4.56,'trim'),(4.605,'panel')]
    for n,colors in [('Body',stops),('Sleeves',sleeve)]:
        m=material(n,p['top'] if n=='Sleeves' else p['leggings']);nt=m.node_tree;bs=nt.nodes.get('Principled BSDF');attr=nt.nodes.new('ShaderNodeAttribute');attr.attribute_name='OutfitHeight';sep=nt.nodes.new('ShaderNodeValToRGB');cr=sep.color_ramp;cr.interpolation='CONSTANT';cr.elements.remove(cr.elements[1]);cr.elements[0].color=rgb(p[colors[0][1]])
        for z,key in colors[1:]:cr.elements.new(z/6).color=rgb(p[key])
        attr.location=(-650,120);sep.location=(-425,120);nt.links.new(attr.outputs['Fac'],sep.inputs['Fac']);nt.links.new(sep.outputs[0],bs.inputs['Base Color']);me.materials.append(m)

def surface(body,p):
    # Fitted second skin: clone every skin weight and use rest-height bands. No hidden cuts in the master.
    sh=link(body.copy(),'shell');sh.data=body.data.copy();sh.hide_render=False;sh.hide_set(False);me=sh.data;style(sh,p)
    attr=me.attributes.new('OutfitHeight','FLOAT','POINT');armset={g.index for g in sh.vertex_groups if g.name.startswith(('UpperArm','Forearm','Hand','Clavicle'))};weights=np.array([sum(g.weight for g in v.groups if g.group in armset) for v in me.vertices]);z=np.array([v.co.z for v in me.vertices]);x=np.array([abs(v.co.x) for v in me.vertices]);height=z.copy();height+=.105*np.maximum(0,1-x/.51)*np.clip((z-4.22)/.19,0,1)*np.clip((4.84-z)/.14,0,1);attr.data.foreach_set('value',(height/6).astype('f'))
    for face in me.polygons:face.material_index=int(sum(weights[j] for j in face.vertices)>1.5)
    body['_outfit_hidden']=bool(body.hide_render);body['_outfit_eye']=body.hide_get();body.hide_render=True;body.hide_set(True);return sh

def collider(body):
    o=link(body.copy(),'proxy');o.data=body.data.copy();o.hide_render=True;o.hide_set(False);o.display_type='WIRE';o.hide_select=True
    d=o.modifiers.new('Low poly','DECIMATE');d.ratio=.105;o.modifiers.move(len(o.modifiers)-1,0)
    # Apply reduction in bind space once. Avoid recomputing a decimator every frame.
    arm=o.modifiers[-1];arm.show_viewport=False;b.context.view_layer.update();mesh=b.data.meshes.new_from_object(o.evaluated_get(b.context.evaluated_depsgraph_get()),preserve_all_data_layers=True,depsgraph=b.context.evaluated_depsgraph_get());o.modifiers.remove(d);old=o.data;o.data=mesh;b.data.meshes.remove(old);arm=o.modifiers[0];arm.show_viewport=True
    o.modifiers.new('Contact','COLLISION');o.collision.thickness_outer=.014;o.collision.damping=.45;return o

def skirt(a,body,p):
    spec=p['skirt'];phy=p['physics'];N=spec['pleats']*4;rows=17;V=[];F=[]
    coords=np.array([v.co[:] for v in body.data.vertices]);x,y,z=coords.T;mid=(abs(z-3.82)<.04)&(abs(x)<.62);rx=max(abs(x[mid]));ry=(y[mid].max()-y[mid].min())*.5;offset=.5*(y[mid].max()+y[mid].min());clear=spec['clearance']
    # Measured waist and hip envelope, rounded rectangle section for the two legs
    for r in range(rows):
        u=r/(rows-1);h=3.82-spec['length']*u;slab=(abs(z-h)<.055)&(abs(x)<np.interp(h,[2.1,3.,3.5,3.82],[1.07,1.04,.777,.62]));front=y[slab].min();back=y[slab].max();center=(front+back)/2
        ease=math.exp(-((h-2.94)/.52)**2)
        ax=max(abs(x[slab]))+clear+spec['flare']*u**2+.023*ease;ay=(back-front)/2+clear+(.36+spec['flare']*.55)*u**1.6+.103*ease
        for j in range(N):
            theta=j*2*pi/N;fold=.046*math.cos(theta*spec['pleats'])*u;exp=1-.40*min(1,2*u)
            def power(v):return math.copysign(abs(v)**exp,v)
            V.append(((ax+fold)*power(sin(theta)),center-(ay+fold)*power(cos(theta)),h))
            if r:
                i=r*N+j;k=r*N+(j+1)%N;F.append((i,k,k-N,i-N))
    me=b.data.meshes.new('Pleated shell');me.from_pydata(V,[],F);me.update();o=link(b.data.objects.new('Skirt',me),'skirt');o.parent=a;o['columns']=N;o['rows']=rows
    for k in ['color','accent','hem']:me.materials.append(material(k,spec[k]))
    for f in me.polygons:
        r=f.index//N;f.use_smooth=True;f.material_index=2 if r in (1,14) else 1 if r in (0,13,15) else 0
    pin=o.vertex_groups.new(name='Waist');vg=[o.vertex_groups.new(name=n) for n in ['Pelvis','Spine']]
    for r in range(rows):
        ids=list(range(r*N,(r+1)*N));w=min(1,max(0,(V[r*N][2]-3.28)/.59));w=w*w*(3-2*w);vg[0].add(ids,1-w,'REPLACE');vg[1].add(ids,w,'REPLACE');pin.add(ids,[1,1,1,.95,.80,.55,.32,.15,.045][r] if r<9 else 0.,'REPLACE')
    mod=o.modifiers.new('AutoSkin','ARMATURE');mod.object=a;mod.use_deform_preserve_volume=True
    md=o.modifiers.new('ClothSim','CLOTH');q=md.settings;q.quality=phy['quality'];q.mass=phy['mass'];q.bending_stiffness=phy['bending'];q.air_damping=phy['damping'];q.vertex_group_mass=pin.name;q.tension_stiffness=40;q.compression_stiffness=35;q.shear_stiffness=16;q.use_dynamic_mesh=False
    c=md.collision_settings;c.use_collision=True;c.use_self_collision=phy['self_collision'];c.self_distance_min=.009;c.distance_min=phy['collision_distance'];c.collision_quality=4;md.point_cache.frame_start=b.context.scene.frame_start;md.point_cache.frame_end=b.context.scene.frame_end
    return o

def install(p):
    a,body=rig();sc=b.context.scene;sc.frame_set(sc.frame_start);clean()
    try:
        surface(body,p['surface']);collider(body);o=skirt(a,body,p);sc['outfit_name']=p['name'];sc['outfit_slots']=json.dumps(p.get('slots',dict.fromkeys(['Top','Leg','Shoe'],p['name'])));sc['outfit_profile']=json.dumps(p);sc['outfit_state']='Live';b.context.view_layer.update();return o
    except Exception:
        clean();raise

def points(o):
    ev=o.evaluated_get(b.context.evaluated_depsgraph_get());v=np.empty(3*len(ev.data.vertices),'f');ev.data.vertices.foreach_get('co',v);return v.reshape(-1,3)
def capture():
    o=item('skirt');sc=b.context.scene;verts=[];poses=[];surf=item('shell');a,_=rig()
    if not o or sc.get('outfit_state')!='Live':raise ValueError('Pasang ulang untuk simulasi baru')
    if sc.frame_end-sc.frame_start>=300:raise ValueError('Maksimal 300 frame per bake')
    for f in range(sc.frame_start,sc.frame_end+1):
        sc.frame_set(f);b.context.view_layer.update();v=points(o);base=points(surf)
        if not np.isfinite(v).all() or np.ptp(v,axis=0).max()>7:raise ValueError('Simulasi tidak stabil pada frame '+str(f))
        verts.append(v);poses.append(base)
    return np.array(verts),np.array(poses)

def checks(v,base,faces,tris):
    bt=BVHTree.FromPolygons(base.tolist(),tris,all_triangles=True);st=BVHTree.FromPolygons(v.tolist(),faces,all_triangles=True)
    hits=st.overlap(bt);cross=[(i,j) for i,j in st.overlap(st) if i<j and not set(faces[i]).intersection(faces[j])]
    return len(hits),len(cross)

def triangles(o):
    me=o.data;me.calc_loop_triangles();return [tuple(f.vertices) for f in me.loop_triangles]

def validate(V,B,start):
    faces=triangles(item('skirt'));tris=triangles(item('shell'));failed=[]
    for i,(v,body) in enumerate(zip(V,B)):
        h,c=checks(v,body,faces,tris)
        if h or c:failed.append([start+i,h,c])
    sc=b.context.scene;sc['outfit_report']=f'{len(V)} frame | {len(failed)} gagal'
    report=dict(profile=sc.get('outfit_name'),start=start,frames=len(V),test='skirt-body and nonadjacent skirt triangle intersections',failures_frame_body_self=failed)
    txt=b.data.texts.get('CollisionGuard.json') or b.data.texts.new('CollisionGuard.json');txt.clear();txt.write(json.dumps(report,indent=2));print('CollisionGuard',report,flush=True);return report

def bake():
    sc=b.context.scene;o=item('skirt');a,_=rig();start=sc.frame_start;V,B=capture();report=validate(V,B,start)
    if report['failures_frame_body_self']:raise ValueError('Kontak gagal. Lihat CollisionGuard.json. Bake dibatalkan.')
    if item('outer') and check_outer()['failures_frame_body_skirt_self']:raise ValueError('Kontak Damia gagal; lihat DamiaGuard.json')
    # Store solved local positions, not double-deformed vertices. Live modifiers can be regenerated from embedded profile.
    for mod in list(o.modifiers):o.modifiers.remove(mod)
    o.data.vertices.foreach_set('co',V[0].ravel());o.shape_key_add(name='Basis');keys=o.data.shape_keys
    for i,v in enumerate(V):
        q=o.shape_key_add(name='Sim %04d'%(start+i),from_mix=False);q.data.foreach_set('co',v.ravel())
        for d in (-1,0,1):q.value=float(d==0);q.keyframe_insert('value',frame=start+i+d)
    action=keys.animation_data.action;action.name='Cloth • '+sc['outfit_name']
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for k in curve.keyframe_points:k.interpolation='LINEAR'
    proxy=item('proxy');m=proxy.data;b.data.objects.remove(proxy,do_unlink=True);b.data.meshes.remove(m);sc['outfit_state']='Baked';sc['outfit_action']=a.animation_data.action.name if a.animation_data and a.animation_data.action else 'Rest';sc.frame_set(start);return report

def check_range():
    sc=b.context.scene;start=sc.frame_start;f=sc.frame_current
    if not item('skirt'):raise ValueError('Tidak ada rok')
    if sc.frame_end-start>=300:raise ValueError('Maksimal 300 frame')
    V=[];B=[]
    for j in range(start,sc.frame_end+1):
        sc.frame_set(j);V.append(points(item('skirt')));B.append(points(item('shell')))
    report=validate(V,B,start);sc.frame_set(f);return report

def transfer(o):
    # Optional, separate path for users' own prealigned garment, with interpolated body skin weights.
    from mathutils.geometry import barycentric_transform
    a,body=rig()
    if not o or o.type!='MESH' or o.parent or o.get('_outfit') or o.modifiers or o.vertex_groups or o.data.shape_keys:raise ValueError('Pilih mesh pakaian baru tanpa parent, modifier, shape key, atau bobot.')
    if not a.matrix_world.is_identity:raise ValueError('Gunakan master pada transform identitas.')
    m=body.data;tree=BVHTree.FromPolygons([v.co[:] for v in m.vertices],[tuple(f.vertices) for f in m.polygons],all_triangles=True);moves=[];skin=[]
    for pt in o.data.vertices:
        v=o.matrix_world@pt.co;near,n,j,d=tree.find_nearest(v)
        if d>.8:raise ValueError('Sejajarkan baju ke rest pose Female lebih dulu.')
        if (v-near).dot(n)<.018:v=near+n*.018
        moves.append(v);verts=[m.vertices[k] for k in m.polygons[j].vertices];basis=barycentric_transform(near,*[p.co for p in verts],Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1)));weights={}
        for p,w in zip(verts,basis):
            for g in p.groups:weights[g.group]=weights.get(g.group,0)+max(0,w)*g.weight
        skin.append(weights)
    o.data=o.data.copy();o.matrix_world.identity();o.parent=a;groups=[o.vertex_groups.new(name=g.name) for g in body.vertex_groups]
    for v,xyz,weights in zip(o.data.vertices,moves,skin):
        v.co=xyz
        for k,w in weights.items():groups[k].add([v.index],w/sum(weights.values()),'REPLACE')
    mod=o.modifiers.new('AutoSkin','ARMATURE');mod.object=a;mod.use_deform_preserve_volume=True;o.data.update()

def swap(slot,name):
    sc=b.context.scene;cfg=json.loads(sc['outfit_profile']);p=cfg['surface'];other=profile(name)['surface']
    p.setdefault('shoe_trim',p['panel']);p.setdefault('leg_trim',p['trim'])
    for k in {'Top':['top','panel','trim','sleeve'],'Leg':['leggings'],'Shoe':['sole','shoes']}[slot]:p[k]=other[k]
    if slot=='Shoe':p['shoe_trim']=other.get('shoe_trim',other['panel'])
    if slot=='Leg':p['leg_trim']=other.get('leg_trim',other['trim'])
    model=item('shell');ids=np.empty(len(model.data.polygons),dtype='i');model.data.polygons.foreach_get('material_index',ids);style(model,p);model.data.polygons.foreach_set('material_index',ids);model.data.update();slots=json.loads(sc['outfit_slots']);slots[slot]=name;cfg['slots']=slots;sc['outfit_profile']=json.dumps(cfg);sc['outfit_slots']=json.dumps(slots)


def outer_toggle():
    top=item('outer');s=b.context.scene
    if top:
        mesh=top.data;b.data.objects.remove(top,do_unlink=True)
        if not mesh.users:b.data.meshes.remove(mesh)
        if 'outer_report' in s:del s['outer_report']
        return
    a,_=rig();template=b.data.objects.get('Library | Damia')
    if template is None:raise ValueError('Template Damia tidak ditemukan')
    if item('skirt') is None:install(profile('Midnight'))
    top=template.copy();top.use_fake_user=False;top.data=template.data.copy();link(top,'outer');top.parent=a;top.modifiers[0].object=a;top.name='Damia | Balloon';b.context.view_layer.update()

def check_outer():
    s=b.context.scene;f0=s.frame_current;top=item('outer');shell=item('shell');sk=item('skirt')
    if top is None or shell is None or sk is None:raise ValueError('Pasang set dan Damia dahulu')
    if s.frame_end-s.frame_start>=300:raise ValueError('Maksimal 300 frame')
    t,u,k=[triangles(ob) for ob in [top,shell,sk]];fail=[]
    try:
        for f in range(s.frame_start,s.frame_end+1):
            s.frame_set(f);b.context.view_layer.update()
            A,B,C=[BVHTree.FromPolygons(points(ob).tolist(),faces,all_triangles=True) for ob,faces in [(top,t),(shell,u),(sk,k)]]
            body=len(A.overlap(B));skirt_count=len(A.overlap(C));folds=sum(1 for i,j in A.overlap(A) if i<j and not set(t[i]).intersection(t[j]))
            if body or folds or skirt_count:fail.append([f,body,skirt_count,folds])
    finally:s.frame_set(f0)
    count=s.frame_end-s.frame_start+1;s['outer_report']=f'Damia: {count} frame | {len(fail)} gagal'
    report={'outer':'Damia','profile':s.get('outfit_name'),'action':s.get('outfit_action'),'frames':count,'failures_frame_body_skirt_self':fail}
    txt=b.data.texts.get('DamiaGuard.json') or b.data.texts.new('DamiaGuard.json');txt.clear();txt.write(json.dumps(report,indent=2));return report

def mode_object():
    if b.context.mode!='OBJECT':b.ops.object.mode_set(mode='OBJECT')
class WARDROBE_OT_run(b.types.Operator):
    bl_idname='wardrobe.run';bl_label='Wardrobe';bl_options={'REGISTER','UNDO'}
    op:b.props.StringProperty()
    def execute(self,context):
        sc=context.scene
        try:
            mode_object();cmd=self.op
            if cmd.startswith('slot:'):
                _,slot,name=cmd.split(':');swap(slot,name)
            elif cmd=='skirt':
                o=item('skirt');o.hide_render=not o.hide_render;o.hide_set(o.hide_render)
            elif cmd=='outer':outer_toggle()
            elif cmd=='outer_check':
                if check_outer()['failures_frame_body_skirt_self']:raise ValueError('Lihat DamiaGuard.json')
            elif cmd=='remove':clean()
            elif cmd=='bake':bake()
            elif cmd=='check':
                if check_range()['failures_frame_body_self']:raise ValueError('Periksa CollisionGuard.json')
            elif cmd=='skin':transfer(context.active_object)
            elif cmd=='live':
                had_top=bool(item('outer'));install(read_profile(sc['outfit_profile']))
                if had_top:outer_toggle()
            elif cmd.startswith('set:'):install(profile(cmd[4:]))
            else:raise ValueError('Perintah tidak dikenal')
            self.report({'INFO'},sc.get('outfit_report',cmd+' OK'));return {'FINISHED'}
        except Exception as e:self.report({'ERROR'},str(e));return {'CANCELLED'}
class WARDROBE_OT_load(b.types.Operator):
    bl_idname='wardrobe.load';bl_label='Tambah profil JSON';bl_options={'UNDO'}
    filepath:b.props.StringProperty(subtype='FILE_PATH')
    filter_glob:b.props.StringProperty(default='*.json',options={'HIDDEN'})
    def invoke(self,ctx,event):ctx.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
    def execute(self,context):
        try:
            data=Path(self.filepath).read_text(encoding='utf8');p=read_profile(data);name='Item.'+p['name']+'.json';txt=b.data.texts.get(name) or b.data.texts.new(name);txt.clear();txt.write(data);return {'FINISHED'}
        except Exception as e:self.report({'ERROR'},str(e));return {'CANCELLED'}
class WARDROBE_PT_panel(b.types.Panel):
    bl_label='Female  /  Wardrobe';bl_idname='WARDROBE_PT_panel';bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='Outfit'
    def draw(self,ctx):
        l=self.layout;sc=ctx.scene;l.label(text='Pilih profil • mengganti set aktif')
        for txt in b.data.texts:
            if txt.name.startswith('Item.') and txt.name.endswith('.json'):
                name=txt.name[5:-5];l.operator('wardrobe.run',text=name,icon='MATERIAL').op='set:'+name
        l.operator('wardrobe.load',icon='FILE_FOLDER');l.separator()
        if b.data.objects.get('Library | Damia'):
            outer=l.box();outer.label(text='Lapisan 3D • Damia')
            outer.operator('wardrobe.run',text='Lepas Damia' if item('outer') else 'Pasang Damia').op='outer'
            if item('outer'):
                outer.operator('wardrobe.run',text='Uji kontak Damia').op='outer_check'
                if sc.get('outer_report'):outer.label(text=sc['outer_report'])
        if item('skirt'):
            slots=json.loads(sc['outfit_slots']);mix=l.box();mix.label(text='Padu padan • tanpa bake ulang')
            for slot,label in [('Top','Atasan'),('Leg','Legging'),('Shoe','Sepatu')]:
                mix.label(text=label+'  /  '+slots[slot]);row=mix.row(align=True)
                for txt in b.data.texts:
                    if txt.name.startswith('Item.') and txt.name.endswith('.json'):
                        name=txt.name[5:-5];row.operator('wardrobe.run',text=name,depress=slots[slot]==name).op='slot:'+slot+':'+name
            mix.operator('wardrobe.run',text='Tampilkan rok' if item('skirt').hide_render else 'Sembunyikan rok').op='skirt'
            box=l.box();box.label(text='Rok '+sc.get('outfit_name','')+'  /  '+sc.get('outfit_state',''))
            if sc.get('outfit_state')=='Baked':
                a,_=rig();act=a.animation_data.action.name if a.animation_data and a.animation_data.action else 'Rest'
                if act!=sc.get('outfit_action'):box.label(text='Gerak berubah! Simulasi ulang.',icon='ERROR')
            box.operator('wardrobe.run',text='Reset ke Live').op='live';box.operator('wardrobe.run',text='Periksa semua frame').op='check'
            if sc.get('outfit_state')=='Live':box.operator('wardrobe.run',text='Periksa + Bake').op='bake'
            if 'outfit_report' in sc:box.label(text=sc['outfit_report'])
            box.operator('wardrobe.run',text='Lepas outfit').op='remove'
        l.separator();l.label(text='Mesh eksternal • rest pose');l.operator('wardrobe.run',text='Fit ringan + transfer bobot').op='skin'

def register():
    for cls in (WARDROBE_OT_run,WARDROBE_OT_load,WARDROBE_PT_panel):
        old=getattr(b.types,cls.__name__,None)
        if old:b.utils.unregister_class(old)
        b.utils.register_class(cls)
if __name__=='__main__':register()
