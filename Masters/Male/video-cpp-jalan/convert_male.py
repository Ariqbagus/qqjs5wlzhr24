#!/usr/bin/env python3
"""GLB -> binary sederhana untuk renderer C++ (data statis + keyframe animasi)."""
import struct, json, io, sys
from PIL import Image

src = sys.argv[1]; dst = sys.argv[2]
d = open(src, 'rb').read()
ln = struct.unpack('<I', d[12:16])[0]
g = json.loads(d[20:20+ln])
off = 20 + ln
blen = struct.unpack('<I', d[off:off+4])[0]
binbuf = d[off+8:off+8+blen]

CT = {5120:'b',5121:'B',5122:'h',5123:'H',5125:'I',5126:'f'}
NC = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
def acc(i):
    a = g['accessors'][i]
    if 'bufferView' not in a:
        return [0]*(a['count']*NC[a['type']])
    bv = g['bufferViews'][a['bufferView']]
    fmt = CT[a['componentType']]; n = NC[a['type']]; cnt = a['count']
    stride = bv.get('byteStride', struct.calcsize(fmt)*n)
    base = bv.get('byteOffset',0) + a.get('byteOffset',0)
    out = []
    for k in range(cnt):
        out.extend(struct.unpack_from('<'+fmt*n, binbuf, base+k*stride))
    return out

out = io.BytesIO()
W = lambda fmt,*v: out.write(struct.pack('<'+fmt,*v))
out.write(b'CPPR1')
# textures
imgs = []
for im in g.get('images',[]):
    bv = g['bufferViews'][im['bufferView']]
    raw = binbuf[bv.get('byteOffset',0):bv.get('byteOffset',0)+bv['byteLength']]
    img = Image.open(io.BytesIO(raw)).convert('RGBA')
    imgs.append(img)
    alpha = img.getchannel('A').getextrema()
    print('texture', img.size, 'alpha', alpha)
W('i', len(imgs))
for img in imgs:
    W('ii', img.width, img.height); out.write(img.tobytes())
# materials
W('i', len(g['materials']))
for m in g['materials']:
    pbr = m.get('pbrMetallicRoughness',{})
    tex = pbr.get('baseColorTexture',{}).get('index',-1)
    col = pbr.get('baseColorFactor',[1,1,1,1])
    W('iffff', tex, *col)
# nodes
parent = [-1]*len(g['nodes'])
for i,n in enumerate(g['nodes']):
    for c in n.get('children',[]): parent[c]=i
W('i', len(g['nodes']))
for i,n in enumerate(g['nodes']):
    W('ii', parent[i], n.get('mesh',-1))
    W('fff', *n.get('translation',[0,0,0]))
    W('ffff', *n.get('rotation',[0,0,0,1]))
    W('fff', *n.get('scale',[1,1,1]))
    w = n.get('weights',[])
    # default weights from mesh extras if node has none
    if not w and n.get('mesh') is not None:
        w = g['meshes'][n['mesh']].get('weights',[])
    W('i', len(w))
    if w: W('%df'%len(w), *w)
# primitives (1 per mesh in this GLB)
prims = [(m,p) for m in g['meshes'] for p in m['primitives']]
W('i', len(prims))
for m,p in prims:
    pos = acc(p['attributes']['POSITION']); nv = len(pos)//3
    nor = acc(p['attributes']['NORMAL'])
    uv = acc(p['attributes']['TEXCOORD_0']) if 'TEXCOORD_0' in p['attributes'] else [0.0]*(nv*2)
    jnt = acc(p['attributes']['JOINTS_0']) if 'JOINTS_0' in p['attributes'] else [0]*(nv*4); wgt = acc(p['attributes']['WEIGHTS_0']) if 'WEIGHTS_0' in p['attributes'] else [0.0]*(nv*4)
    idx = acc(p['indices'])
    tgts = p.get('targets',[])
    W('iiii', nv, len(idx), p.get('material',-1), len(tgts))
    W('%df'%len(pos), *pos); W('%df'%len(nor), *nor); W('%df'%len(uv), *uv)
    out.write(bytes(jnt)); W('%df'%len(wgt), *wgt)
    W('%dI'%len(idx), *idx)
    for t in tgts:
        tp = acc(t['POSITION']); tn = acc(t['NORMAL'])
        W('%df'%len(tp), *tp); W('%df'%len(tn), *tn)
# skin
skin = g['skins'][0]; joints = skin['joints']; ibm = acc(skin['inverseBindMatrices'])
W('i', len(joints)); W('%di'%len(joints), *joints); W('%df'%len(ibm), *ibm)
# animations: only the two used by Three.js scene
PATH = {'translation':0,'rotation':1,'scale':2,'weights':3}
chans = []
for a in g['animations']:
    if a['name'] not in ('01 | Walk',): continue
    for c in a['channels']:
        s = a['samplers'][c['sampler']]
        times = acc(s['input']); vals = acc(s['output'])
        comp = len(vals)//len(times)
        chans.append((c['target']['node'], PATH[c['target']['path']],
                      1 if s.get('interpolation')=='STEP' else 0, times, vals, comp))
W('i', len(chans))
for node,path,interp,times,vals,comp in chans:
    W('iiiii', node, path, interp, len(times), comp)
    W('%df'%len(times), *times); W('%df'%len(vals), *vals)
open(dst,'wb').write(out.getvalue())
print('channels', len(chans), 'bytes', len(out.getvalue()))
