#!/usr/bin/env python3
"""Lembar 8 ekspresi berwarna mata biru Ariq -> set tekstur wajah standar male.
Proporsi skala 1,78, pusat mata (512,485). Latar putih jadi kulit a9744f,
mata biru dan blush dipertahankan.

Putih mata dan gigi TIDAK digambar elips (elips lama lebih besar dari garis
kelopak, putihnya tembus keluar mata). Putih diambil dari piksel pucat sumber
sendiri yang terkunci di dalam garis mata/mulut: komponen pucat di sekitar
mata dan gigi dipilih dari titik benih, dibatasi elips mata yang diperkecil
0,94, jadi putih berhenti di garis kelopak persis gambar sumber."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
import os

SRC = os.path.expanduser('~/workspace/user/files/A8BE7887-15B6-4CA4-8408-0024BF0258D2-photo-E7AAA401-D675-4069-A86F-F6F51281B6A9.jpg')
OUT = os.path.dirname(os.path.abspath(__file__))
SKIN = np.array((169, 116, 79), np.float32)          # a9744f
SCALE = 1.78
EYE_DX = 103
TARGET = (512, 485)

# nama, pusat wajah x, pusat mata y, jari-jari mata, gigi (dx, dy, rx, ry) dari pusat mata
EXPR = [
    ('netral',  355, 228,  (58, 42), None),
    ('senyum',  925, 228,  (58, 46), None),
    ('sedih',   355, 632,  (58, 34), None),
    ('marah',   925, 632,  (58, 32), (0, 148, 52, 13)),
    ('kaget',   355, 1045, (55, 52), (0, 126, 20, 7)),
    ('lelah',   925, 1052, (58, 30), None),
    ('takut',   355, 1455, (58, 48), None),
    ('tertawa', 925, 1448, None,     (0, 112, 58, 9)),
]
CROP_W, CROP_TOP, CROP_BOT = 520, 125, 185

src = np.asarray(Image.open(SRC).convert('RGB')).astype(np.float32)

for name, fx, ey, er, teeth in EXPR:
    crop = src[ey - CROP_TOP:ey + CROP_BOT, fx - CROP_W // 2:fx + CROP_W // 2]
    h, w = crop.shape[:2]
    nw, nh = round(w * SCALE), round(h * SCALE)
    big = np.asarray(Image.fromarray(crop.astype(np.uint8)).resize((nw, nh), Image.LANCZOS)).astype(np.float32)
    ox = round(TARGET[0] - (w / 2) * SCALE)
    oy = round(TARGET[1] - CROP_TOP * SCALE)
    canvas = np.ones((1024, 1024, 3), np.float32) * SKIN
    minc, maxc = big.min(axis=2), big.max(axis=2)

    # piksel pucat: putih mata, gigi, highlight. Blush pink tersisih oleh R-B.
    pale = (minc > 155) & ((maxc - minc) < 42) & ((big[:, :, 0] - big[:, :, 2]) < 16)
    core = ndimage.binary_erosion(pale, iterations=3, border_value=1)
    lab, n = ndimage.label(core)
    yy, xx = np.mgrid[0:nh, 0:nw]
    clip = np.zeros((nh, nw), bool)
    seeds = []
    if er:
        for sgn in (-1, 1):
            cx, cy = (w / 2 + sgn * EYE_DX) * SCALE, (CROP_TOP + 2) * SCALE
            clip |= ((xx - cx) / (er[0] * 0.94 * SCALE)) ** 2 + ((yy - cy) / (er[1] * 0.94 * SCALE)) ** 2 <= 1.0
            seeds += [(cx - 42 * SCALE, cy), (cx + 42 * SCALE, cy)]
    if teeth:
        tx, ty, trx, try_ = teeth
        cx, cy = (w / 2 + tx) * SCALE, (CROP_TOP + ty) * SCALE
        clip |= ((xx - cx) / (trx * SCALE)) ** 2 + ((yy - cy) / (try_ * SCALE)) ** 2 <= 1.0
        seeds.append((cx, cy))
    keep = set()
    for sx, sy in seeds:
        sx, sy = int(sx), int(sy)
        if lab[sy, sx]:
            keep.add(lab[sy, sx])
            continue
        sub = lab[max(0, sy - 25):sy + 25, max(0, sx - 25):sx + 25]
        vals = [v for v in np.unique(sub) if v]
        if vals:
            keep.add(max(vals, key=lambda v: (sub == v).sum()))
    # highlight kecil di dalam iris ikut, asal hampir seluruhnya di dalam batas
    for i in range(1, n + 1):
        m = lab == i
        if m.sum() >= 12 and (m & clip).sum() >= 0.85 * m.sum():
            keep.add(i)
    grow = np.isin(lab, list(keep)) & clip
    for _ in range(9):
        grow = ndimage.binary_dilation(grow) & pale & clip
    for _ in range(3):
        grow = ndimage.binary_dilation(grow) & (minc > 105) & clip

    sub = canvas[oy:oy + nh, ox:ox + nw]
    white = np.clip(255 - (255 - big) * 0.5, 0, 255)
    sub[grow] = white[grow]
    # fitur berwarna: alpha dari jarak ke putih, warna di-unmultiply dari latar putih
    alpha = np.clip((255.0 - minc) / 180.0, 0, 1) ** 1.35
    alpha[grow] = np.minimum(alpha[grow], 0.25)
    a = np.maximum(alpha, 1e-3)
    recovered = np.clip((big - (1 - a[..., None]) * 255.0) / a[..., None], 0, 255)
    canvas[oy:oy + nh, ox:ox + nw] = sub * (1 - alpha[..., None]) + recovered * alpha[..., None]
    Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8)).save(
        os.path.join(OUT, f'wajah-male-warna-{name}.png'))
    print(name, 'ok, putih terkunci', int(grow.sum()), 'piksel')

try:
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 44)
except Exception:
    font = ImageFont.load_default()
sheet = Image.new('RGB', (4 * 512, 2 * 568), (24, 24, 28))
d = ImageDraw.Draw(sheet)
for i, (name, *_ ) in enumerate(EXPR):
    im = Image.open(os.path.join(OUT, f'wajah-male-warna-{name}.png')).resize((512, 512), Image.LANCZOS)
    x, y = (i % 4) * 512, (i // 4) * 568
    sheet.paste(im, (x, y + 56))
    d.text((x + 18, y + 6), name, fill=(255, 255, 255), font=font)
sheet.save(os.path.join(OUT, 'lembar-ekspresi-male-warna.png'))
print('lembar kontak ok')
