# Run headlessly with Blender -b --python-exit-code 1 -P Wardrobe/smoke.py
from pathlib import Path
import bpy as b, json, hashlib
root=Path(__file__).resolve().parents[1]
b.ops.wm.open_mainfile(filepath=str(root/'Masters/Female/Female.blend'));sc=b.context.scene
exec(b.data.texts['Wardrobe.py'].as_string(),globals());register()
a,body=rig();old=points(body).copy();op=b.ops.wardrobe.run
assert op(op='set:Midnight')=={'FINISHED'};assert item('shell') and body.hide_render
sh=item('shell');ids=[f.material_index for f in sh.data.polygons];assert max(ids)==1
for part in ['Top','Shoe','Leg']:
 assert op(op='slot:'+part+':Cherry')=={'FINISHED'};assert ids==[f.material_index for f in sh.data.polygons]
assert op(op='skirt')=={'FINISHED'} and item('skirt').hide_render;op(op='skirt');assert not item('skirt').hide_render
assert op(op='remove')=={'FINISHED'};assert not body.hide_render and not body.hide_get() and not item('proxy')
assert np.allclose(old,points(body),atol=.00001)
assert op(op='set:Cherry')=={'FINISHED'};op(op='remove')
p=profile('Cherry');p['master_body']='Male'
try:read_profile(json.dumps(p))
except ValueError:pass
else:raise RuntimeError('Incompatible profile accepted')
b.ops.mesh.primitive_cylinder_add(vertices=24,radius=.55,depth=.3,location=(0,-.15,3.94),end_fill_type='NOTHING');o=b.context.object;transfer(o);assert o.parent==a and o.modifiers['AutoSkin'].object==a and max(abs(sum(g.weight for g in v.groups)-1) for v in o.data.vertices)<1e-5
print('OK: profile, slots, skirt visibility, undo outfit, unchanged body, master rejection, skin weights')
