#!/usr/bin/env python3
"""Lembar 8 ekspresi Ariq -> set tekstur wajah standar male.
Potong tiap ekspresi, sejajarkan pusat mata ke (512,485) skala 1,78 (zoom, mata naik, jidat sempit),
latar putih jadi kulit a9744f, iris cokelat, garis pensil jadi cokelat gelap."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import os

SRC = os.path.expanduser('~/workspace/user/files/34C02D4F-2B52-4BF1-A974-9BF004DD34A9-photo-3098E2E3-A2ED-49A7-BEFE-57ADE8A9E227.jpg')
OUT = os.path.dirname(os.path.abspath(__file__))
SKIN = (169, 116, 79)          # a9744f
LINE = (46, 28, 18)            # cokelat gelap garis
SCALE = 1.78
EYE_DX = 103                   # jarak pusat mata dari tengah wajah di sumber
TARGET = (512, 485)            # pusat mata di tekstur 1024

# nama, pusat wajah x, y mata, radius mata (rx,ry), radius iris
EXPR = [
    ('netral',  355, 228, (58, 42), 30),
    ('senyum',  925, 228, (58, 46), 31),
    ('sedih',   355, 632, (58, 34), 29),
    ('marah',   925, 632, (58, 32), 28),
    ('kaget',   355, 1045, (55, 52), 30),
    ('lelah',   925, 1052, (58, 30), 27),
    ('takut',   355, 1455, (58, 48), 31),
    ('tertawa', 925, 1448, None, 0),
]
CROP_W, CROP_TOP, CROP_BOT = 520, 125, 185   # relatif y mata

gray = np.asarray(Image.open(SRC).convert('L')).astype(np.float32)

def iris_layer(size, cx, cy, r):
    """Iris cokelat gradasi vertikal gelap di atas, amber di bawah."""
    yy, xx = np.mgrid[0:size, 0:size]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    t = np.clip((yy - (cy - r)) / (2 * r), 0, 1)
    top = np.array([61, 33, 19], float); bot = np.array([160, 106, 53], float)
    col = top[None, None, :] * (1 - t[..., None]) + bot[None, None, :] * t[..., None]
    edge = np.clip((r - d) / 3.0, 0, 1)
    return col, edge

for name, fx, ey, er, ir in EXPR:
    crop = gray[ey - CROP_TOP:ey + CROP_BOT, fx - CROP_W // 2:fx + CROP_W // 2]
    h, w = crop.shape
    nw, nh = round(w * SCALE), round(h * SCALE)
    crop_big = np.asarray(Image.fromarray(crop.astype(np.uint8)).resize((nw, nh), Image.LANCZOS)).astype(np.float32)
    # posisi crop di kanvas: pusat mata sumber (w/2, CROP_TOP) -> TARGET
    ox = round(TARGET[0] - (w / 2) * SCALE)
    oy = round(TARGET[1] - CROP_TOP * SCALE)
    canvas = np.ones((1024, 1024, 3), np.float32) * np.array(SKIN, np.float32)
    draw = Image.fromarray(canvas.astype(np.uint8))
    d = ImageDraw.Draw(draw, 'RGBA')
    def P(x, y):  # koordinat sumber relatif pusat wajah/mata -> kanvas
        return (TARGET[0] + x * SCALE, TARGET[1] + y * SCALE)
    # mulut terbuka diwarnai dulu di bawah garis
    if name == 'kaget':
        cx, cy = P(0, 152); rx, ry = 30 * SCALE, 23 * SCALE
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(122, 70, 54, 255))
        d.ellipse([cx - rx * .8, cy + ry * .1, cx + rx * .8, cy + ry], fill=(176, 110, 92, 255))
    if name == 'tertawa':
        cx, cy = P(0, 142); rx, ry = 60 * SCALE, 33 * SCALE
        d.pieslice([cx - rx, cy - ry, cx + rx, cy + ry], 0, 180, fill=(138, 85, 64, 255))
        d.pieslice([cx - rx, cy - ry, cx + rx, cy + ry * .55], 0, 180, fill=(245, 240, 232, 255))
        d.ellipse([cx - rx * .62, cy + ry * .18, cx + rx * .62, cy + ry], fill=(190, 122, 100, 255))
    if name in ('marah', 'takut'):
        cx, cy = P(0, 148 if name == 'marah' else 152)
        rx, ry = (52 if name == 'marah' else 48) * SCALE, 13 * SCALE
        d.rounded_rectangle([cx - rx, cy - ry, cx + rx, cy + ry], radius=ry, fill=(242, 236, 226, 255))
    canvas = np.asarray(draw).astype(np.float32)
    # putih mata + iris
    if er:
        for sgn in (-1, 1):
            cx, cy = P(sgn * EYE_DX, 2)
            rx, ry = er[0] * SCALE, er[1] * SCALE
            yy, xx = np.mgrid[0:1024, 0:1024]
            e = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
            m = np.clip((1 - e) * 6, 0, 1)
            white = np.array([250, 247, 242], float)
            canvas = canvas * (1 - m[..., None]) + white * m[..., None]
            col, edge = iris_layer(1024, cx, cy, ir * SCALE)
            canvas = canvas * (1 - edge[..., None]) + col * edge[..., None]
    # garis pensil di atas: alpha dari kegelapan
    alpha = np.clip((250 - crop_big) / 195.0, 0, 1) ** 0.9
    sub = canvas[oy:oy + nh, ox:ox + nw]
    line = np.array(LINE, np.float32)
    canvas[oy:oy + nh, ox:ox + nw] = sub * (1 - alpha[..., None]) + line * alpha[..., None]
    # highlight mata di atas garis
    img = Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8))
    if er:
        d = ImageDraw.Draw(img)
        for sgn in (-1, 1):
            cx, cy = P(sgn * EYE_DX, 2)
            r1, r2 = 8.5 * SCALE, 4.5 * SCALE
            d.ellipse([cx - 12 * SCALE - r1, cy - 14 * SCALE - r1, cx - 12 * SCALE + r1, cy - 14 * SCALE + r1], fill=(255, 255, 255))
            d.ellipse([cx + 14 * SCALE - r2, cy + 15 * SCALE - r2, cx + 14 * SCALE + r2, cy + 15 * SCALE + r2], fill=(255, 255, 255))
    img.save(os.path.join(OUT, f'wajah-male-{name}.png'))
    print(name, 'ok')

# lembar kontak 4x2
try:
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 44)
except Exception:
    font = ImageFont.load_default()
sheet = Image.new('RGB', (4 * 512, 2 * 568), (24, 24, 28))
d = ImageDraw.Draw(sheet)
for i, (name, *_ ) in enumerate(EXPR):
    im = Image.open(os.path.join(OUT, f'wajah-male-{name}.png')).resize((512, 512), Image.LANCZOS)
    x, y = (i % 4) * 512, (i // 4) * 568
    sheet.paste(im, (x, y + 56))
    d.text((x + 18, y + 6), name, fill=(255, 255, 255), font=font)
sheet.save(os.path.join(OUT, 'lembar-ekspresi-male.png'))
print('lembar kontak ok')
