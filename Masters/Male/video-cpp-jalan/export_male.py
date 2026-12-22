import bpy,os
src="/home/hatch/workspace/roblox-avatar-yt/Masters/Male/Walk.blend"
out="/home/hatch/workspace/roblox-avatar-yt/Masters/Male/video-cpp-jalan/male-r4-walk.glb"
bpy.ops.wm.open_mainfile(filepath=src)
keep=[]
for o in bpy.data.objects:
    if o.type=='ARMATURE': keep.append(o)
    elif o.type=='MESH' and any(m.type=='ARMATURE' for m in o.modifiers): keep.append(o)
    elif o.name.startswith('HEAD'): keep.append(o)
print('KEEP',[(o.name,o.type) for o in keep])
for o in bpy.data.objects: o.select_set(o in keep)
bpy.context.view_layer.objects.active=[o for o in keep if o.type=='ARMATURE'][0]
bpy.ops.export_scene.gltf(filepath=out,export_format='GLB',use_selection=True,export_animations=True,export_animation_mode='ACTIONS',export_frame_range=True,export_frame_step=1,export_apply=False,export_skins=True,export_morph=True,export_morph_animation=True,export_image_format='AUTO',export_yup=True)
print('EXPORTED',out,os.path.getsize(out))
