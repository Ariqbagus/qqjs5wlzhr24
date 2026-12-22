"""Male Wardrobe R4 | Blender 5.2. Badan R15 - Skinned bundle 256716248935341.
Text Editor > Run Script, lalu 3D View > N > Outfit.
Plug terkalibrasi: kepala contoh Dual Winged Samurai di HEAD_SOCKET.
Belum ada baju donor terkalibrasi untuk Male, panel ini tidak membuat shell baju.
Outfit donor masuk lewat Fit ringan + transfer bobot, lapisan opsional,
bukan perubahan permanen pada badan.
"""
import bpy as b, json, re
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path

def rig():
    a = next((o for o in b.context.scene.objects
              if o.type == 'ARMATURE' and o.get('master_body') == 'Male'), None)
    if not a:
        raise ValueError('Butuh rig Male')
    parts = {o['_r3_part']: o for o in a.children
             if o.type == 'MESH' and o.get('_r3_part')}
    if len(parts) != 14:
        raise ValueError('Badan Male R4 tidak cocok: %d grup' % len(parts))
    return a, parts

def read_profile(text):
    p = json.loads(text)
    a, _ = rig()
    if p['master_body'] != a['master_body']:
        raise ValueError('master_body tidak sesuai')
    if not re.fullmatch('[A-Za-z0-9 _-]{1,36}', p['name']):
        raise ValueError('Nama profil tidak valid')
    return p

def head_empty():
    return b.data.objects.get('HEAD • Adam samurai')

def set_head(show):
    h = head_empty()
    if not h:
        raise ValueError('Plug kepala contoh tidak ada di berkas ini')
    for o in [h] + list(h.children_recursive):
        o.hide_render = not show
        o.hide_set(not show)
    return h

def clean_outfit():
    for ob in list(b.context.scene.objects):
        if not ob.get('_outfit_male'):
            continue
        me = ob.data if ob.type == 'MESH' else None
        b.data.objects.remove(ob, do_unlink=True)
        if me and not me.users:
            b.data.meshes.remove(me)

def transfer(o):
    """Fit ringan + transfer bobot mesh baju donor ke badan Male R4.
    Mesh harus statis, sejajar rest pose, tanpa parent/modifier/bobot/shape key.
    Bobot disalin barycentric dari segitiga badan terdekat. Bukan auto-fit:
    baju donor tetap kalibrasi satu per satu, panel tidak dipotong."""
    from mathutils.geometry import barycentric_transform
    a, parts = rig()
    if not o or o.type != 'MESH' or o.parent or o.modifiers or o.vertex_groups or o.data.shape_keys:
        raise ValueError('Pilih mesh pakaian donor tanpa parent, modifier, shape key, atau bobot.')
    verts, faces, weights = [], [], []
    for part, body in parts.items():
        base = len(verts)
        verts += [v.co[:] for v in body.data.vertices]
        faces += [tuple(base + i for i in f.vertices) for f in body.data.polygons]
        for v in body.data.vertices:
            w = {}
            for g in v.groups:
                w[body.vertex_groups[g.group].name] = g.weight
            weights.append(w)
    tree = BVHTree.FromPolygons(verts, faces, all_triangles=True)
    moves, skin = [], []
    for pt in o.data.vertices:
        v = o.matrix_world @ pt.co
        near, n, j, d = tree.find_nearest(v)
        if d > .8:
            raise ValueError('Sejajarkan baju donor ke rest pose Male lebih dulu.')
        if (v - near).dot(n) < .035:
            v = near + n * .035
        tri = [Vector(verts[i]) for i in faces[j]]
        bc = barycentric_transform(near, tri[0], tri[1], tri[2],
                                   Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)))
        w = {}
        for k, i in enumerate(faces[j]):
            for bone, val in weights[i].items():
                w[bone] = w.get(bone, 0) + val * bc[k]
        moves.append(v)
        skin.append(w)
    o.data = o.data.copy()
    o.matrix_world.identity()
    o.parent = a
    o.matrix_parent_inverse.identity()
    o['_outfit_male'] = 'donor'
    groups = {}
    for v, xyz, w in zip(o.data.vertices, moves, skin):
        v.co = xyz
        for bone, val in w.items():
            if val <= 0.001:
                continue
            g = groups.get(bone) or o.vertex_groups.new(name=bone)
            groups[bone] = g
            g.add([v.index], val, 'REPLACE')
    mod = o.modifiers.new('Armature', 'ARMATURE')
    mod.object = a
    mod.use_deform_preserve_volume = True
    o.data.update()

def mode_object():
    if b.context.mode != 'OBJECT':
        b.ops.object.mode_set(mode='OBJECT')

class WARDROBEMALE_OT_run(b.types.Operator):
    bl_idname = 'wardrobe_male.run'
    bl_label = 'Wardrobe Male'
    bl_options = {'REGISTER', 'UNDO'}
    op: b.props.StringProperty()
    def execute(self, context):
        try:
            mode_object()
            cmd = self.op
            if cmd == 'head_on':
                set_head(True)
            elif cmd == 'head_off':
                set_head(False)
            elif cmd == 'remove':
                clean_outfit()
            elif cmd == 'skin':
                transfer(context.active_object)
            else:
                raise ValueError('Perintah tidak dikenal')
            self.report({'INFO'}, cmd + ' OK')
            return {'FINISHED'}
        except Exception as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}

class WARDROBEMALE_OT_load(b.types.Operator):
    bl_idname = 'wardrobe_male.load'
    bl_label = 'Tambah profil JSON'
    bl_options = {'UNDO'}
    filepath: b.props.StringProperty(subtype='FILE_PATH')
    filter_glob: b.props.StringProperty(default='*.json', options={'HIDDEN'})
    def invoke(self, ctx, event):
        ctx.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self, context):
        try:
            data = Path(self.filepath).read_text(encoding='utf8')
            p = read_profile(data)
            name = 'Item.' + p['name'] + '.json'
            txt = b.data.texts.get(name) or b.data.texts.new(name)
            txt.clear()
            txt.write(data)
            return {'FINISHED'}
        except Exception as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}

class WARDROBEMALE_PT_panel(b.types.Panel):
    bl_idname = 'WARDROBEMALE_PT_panel'
    bl_label = 'Male  /  Wardrobe'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Outfit'
    def draw(self, ctx):
        l = self.layout
        l.label(text='Plug kepala terkalibrasi')
        l.operator('wardrobe_male.run', text='Pasang kepala contoh').op = 'head_on'
        l.operator('wardrobe_male.run', text='Lepas kepala contoh').op = 'head_off'
        l.separator()
        l.label(text='Profil Items')
        for txt in b.data.texts:
            if txt.name.startswith('Item.') and txt.name.endswith('.json'):
                l.label(text=txt.name[5:-5], icon='MATERIAL')
        l.operator('wardrobe_male.load', icon='FILE_FOLDER')
        l.separator()
        l.label(text='Belum ada baju donor terkalibrasi')
        l.label(text='Mesh donor eksternal, rest pose')
        l.operator('wardrobe_male.run', text='Fit ringan + transfer bobot').op = 'skin'
        l.operator('wardrobe_male.run', text='Lepas outfit').op = 'remove'

def register():
    for cls in (WARDROBEMALE_OT_run, WARDROBEMALE_OT_load, WARDROBEMALE_PT_panel):
        try:
            b.utils.unregister_class(cls)
        except Exception:
            pass
        b.utils.register_class(cls)

if __name__ == '__main__':
    register()
