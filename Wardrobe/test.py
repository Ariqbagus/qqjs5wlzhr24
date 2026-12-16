# Run with Blender background from chara repository root
import bpy as b,os,sys,time,json
from pathlib import Path
root=Path(__file__).resolve().parents[1];ward=root/'Wardrobe';folder=root/'Masters/Female';target=Path(os.environ.get('OUT','/tmp/wardresult'));target.mkdir(exist_ok=True)
def embed():
 for path in [ward/'Wardrobe.py',*sorted((ward/'Items').glob('*.json'))]:
  name=path.name if path.suffix=='.py' else 'Item.'+path.name
  txt=b.data.texts.get(name) or b.data.texts.new(name);txt.clear();txt.write(path.read_text());txt.use_module=False

def open_rig(name):
 b.ops.wm.open_mainfile(filepath=str(folder/(name+'.blend')));embed();exec(b.data.texts['Wardrobe.py'].as_string(),globals());mode_object();return b.context.scene
if os.environ.get('EMBED'):
 for file in ['Female','Walk']:
  b.ops.wm.open_mainfile(filepath=str(folder/(file+'.blend')));embed();b.context.preferences.filepaths.save_version=0;b.ops.wm.save_as_mainfile(filepath=str(folder/(file+'.blend')),compress=True)
for combo in os.environ.get('TESTS','Midnight:Walk,Cherry:Walk').split(','):
 name,action=combo.split(':');sc=open_rig('Walk');a,body=rig();a.animation_data.action=b.data.actions['01 | Walk' if action=='Walk' else '02 | Wave'];sc.frame_end=int(os.getenv('END','96'));t=time.time();o=install(profile(name));print('TEST',name,action,'proxy',len(item('proxy').data.vertices),flush=True)
 try:report=bake()
 except ValueError as e:raise RuntimeError(f'{name} / {action}: {e}') from e
 label=name+'-'+action;sc.frame_set(1);b.ops.wm.save_as_mainfile(filepath=str(target/(label+'.blend')),compress=True);(target/(label+'.json')).write_text(b.data.texts['CollisionGuard.json'].as_string());print('BAKED',label,round(time.time()-t,2),flush=True)
 b.ops.wm.open_mainfile(filepath=str(target/(label+'.blend')));sc=b.context.scene;assert item('skirt').data.shape_keys;assert item('proxy') is None;assert not check_range()['failures_frame_body_self'];print('REOPEN OK',label,flush=True)
 if os.getenv('STILL'):
  sc.render.resolution_x=400;sc.render.resolution_y=640;sc.render.resolution_percentage=100;sc.cycles.samples=6;sc.cycles.max_bounces=2;sc.frame_set(min(9,sc.frame_end));sc.render.filepath=str(target/(label+'.png'));b.ops.render.render(write_still=True)
 clean();assert not item('shell') and not rig()[1].hide_render
