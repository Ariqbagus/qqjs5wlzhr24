import bpy as b,sys,os,json
from pathlib import Path
root=Path(__file__).resolve().parents[1];ward=root/'Wardrobe';folder=root/'Masters/Female';sys.path.insert(0,str(ward));import Damia
out=Path(os.getenv('OUT','/tmp/wardresult'));dest=Path('/tmp/DamiaTests');dest.mkdir(exist_ok=True)
def integrate(path):
    b.ops.wm.open_mainfile(filepath=str(path));b.context.preferences.filepaths.save_version=0;txt=b.data.texts.get('Wardrobe.py') or b.data.texts.new('Wardrobe.py');txt.clear();txt.write((ward/'Wardrobe.py').read_text());exec(txt.as_string(),globals());a,body=rig();prev=b.data.objects.get('Library | Damia')
    if prev:b.data.objects.remove(prev,do_unlink=True)
    template=Damia.build(a);template.name='Library | Damia';template.use_fake_user=True;template['source']='Damia_bluewhite.glb / Handle2Mtl';template['master_body']='Female';b.context.scene.collection.objects.unlink(template);return a
for combo in os.getenv('PAIRS','Midnight-Walk,Midnight-Wave,Cherry-Walk,Cherry-Wave').split(','):
    path=out/(combo+'.blend');a=integrate(path);outer_toggle();o=item('outer');print('mesh',len(o.data.vertices),len(o.data.polygons),max(abs(sum(g.weight for g in v.groups)-1) for v in o.data.vertices),flush=True)
    r=check_outer();print(combo,len(r['failures_frame_body_skirt_self']),r['failures_frame_body_skirt_self'][:10],flush=True);(dest/(combo+'.json')).write_text(json.dumps(r,indent=2))
    if r['failures_frame_body_skirt_self']:continue
    s=b.context.scene;s.frame_set(1);b.ops.wm.save_as_mainfile(filepath=str(dest/('Damia-'+combo+'.blend')),compress=True)
    if os.getenv('VERIFY'):
        b.ops.wm.open_mainfile(filepath=str(dest/('Damia-'+combo+'.blend')));assert not check_outer()['failures_frame_body_skirt_self'];assert item('outer').data.materials[0].node_tree.nodes.get('Image Texture').image.packed_file;outer_toggle();assert not item('outer');outer_toggle();assert item('outer');print('REOPEN OK',combo,flush=True)
if os.getenv('EMBED'):
    for file in ['Female','Walk']:
        path=folder/(file+'.blend');a=integrate(path);b.ops.wm.save_as_mainfile(filepath=str(path),compress=True);b.ops.wm.open_mainfile(filepath=str(path));mode_object();assert 'Library | Damia' in b.data.objects;assert b.ops.wardrobe.run(op='outer')=={'FINISHED'};assert item('outer');clean();print('MASTER OK',file)
