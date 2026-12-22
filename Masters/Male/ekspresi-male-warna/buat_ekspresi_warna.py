#!/usr/bin/env python3
"""Lembar 8 ekspresi berwarna mata biru Ariq -> set tekstur wajah standar male.
Proporsi sama perbaikan terakhir yang disetujui: skala 1,78, pusat mata (512,485).
Latar putih jadi kulit a9744f, mata biru dan blush dipertahankan."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import os

SRC = os.path.expanduser('~/workspace/user/files/A8BE7887-15B6-4CA4-8408-0024BF0258D2-photo-E7AAA401-D675-4069-A86F-F6F51281B6A9.jpg')
OUT = os.path.dirname(os.path.abspath(__file__))
SKIN = (169, 116, 79)          # a9744f
SCALE = 1.78
EYE_DX = 103
TARGET = (512, 485)

EXPR = [
    ('netral',  355, 228, (58, 42)),
    ('senyum',  925, 228, (58, 46)),
    ('sedih',   355, 632, (58, 34)),
    ('marah',   925, 632, (58, 32)),
    ('kaget',   355, 1045, (55, 52)),
    ('lelah',   925, 1052, (58, 30)),
    ('takut',   355, 1455, (58, 48)),
    ('tertawa', 925, 1448, None),
]
CROP_W, CROP_TOP, CROP_BOT = 520, 125, 185

src = np.asarray(Image.open(SRC).convert('RGB')).astype(np.float32)

for name, fx, ey, er in EXPR:
    crop = src[ey - CROP_TOP:ey + CROP_BOT, fx - CROP_W // 2:fx + CROP_W // 2]
    h, w = crop.shape[:2]
    nw, nh = round(w * SCALE), round(h * SCALE)
    crop_big = np.asarray(Image.fromarray(crop.astype(np.uint8)).resize((nw, nh), Image.LANCZOS)).astype(np.float32)
    ox = round(TARGET[0] - (w / 2) * SCALE)
    oy = round(TARGET[1] - CROP_TOP * SCALE)
    canvas = np.ones((1024, 1024, 3), np.float32) * np.array(SKIN, np.float32)
    draw = Image.fromarray(canvas.astype(np.uint8))
    d = ImageDraw.Draw(draw, 'RGBA')
    def P(x, y):
        return (TARGET[0] + x * SCALE, TARGET[1] + y * SCALE)
    # putih mata di bawah fitur berwarna
    if er:
        for sgn in (-1, 1):
            cx, cy = P(sgn * EYE_DX, 2)
            rx, ry = er[0] * SCALE, er[1] * SCALE
            d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(250, 247, 242, 255))
    # gigi putih mulut terbuka
    if name == 'marah':
        cx, cy = P(0, 148); rx, ry = 52 * SCALE, 13 * SCALE
        d.rounded_rectangle([cx - rx, cy - ry, cx + rx, cy + ry], radius=ry, fill=(245, 240, 232, 255))
    if name == 'tertawa':
        cx, cy = P(0, 142); rx, ry = 60 * SCALE, 33 * SCALE
        d.pieslice([cx - rx, cy - ry, cx + rx, cy + ry * .55], 0, 180, fill=(245, 240, 232, 255))
    canvas = np.asarray(draw).astype(np.float32)
    # fitur berwarna: alpha dari jarak ke putih, warna di-unmultiply dari latar putih
    minc = crop_big.min(axis=2)
    alpha = np.clip((255.0 - minc) / 180.0, 0, 1)
    a = np.maximum(alpha, 1e-3)
    recovered = np.clip((crop_big - (1 - a[..., None]) * 255.0) / a[..., None], 0, 255)
    sub = canvas[oy:oy + nh, ox:ox + nw]
    canvas[oy:oy + nh, ox:ox + nw] = sub * (1 - alpha[..., None]) + recovered * alpha[..., None]
    img = Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8))
    img.save(os.path.join(OUT, f'wajah-male-warna-{name}.png'))
    print(name, 'ok')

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
