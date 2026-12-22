#!/usr/bin/env python3
"""Lembar 8 ekspresi mata ungu Ariq -> template wajah Female.
Potong tiap ekspresi, sejajarkan pusat mata ke (512,485) skala 1,78 (zoom, mata naik,
jidat sempit, proporsi yang disetujui Ariq di male), latar putih jadi kulit kepala
Female pucat hangat, mata ungu dan blush dipertahankan apa adanya.
Putih mata dipertahankan: hanya putih yang terhubung ke tepi potongan yang diganti kulit."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
import os

SRC = os.path.expanduser('~/workspace/user/files/8888F0C1-2F91-4604-8BF1-7928E8665E97-photo-675E0B85-166B-4F3D-B411-E87B8DDB1538.jpg')
OUT = os.path.dirname(os.path.abspath(__file__))
SKIN = (255, 246, 240)   # kulit kepala Female, tekstur head-rereee asli putih pucat
SCALE = 1.78
TARGET = (512, 485)      # pusat mata di tekstur 1024, sama dengan male

# nama, pusat wajah x, y mata di lembar sumber 1284x1712 (diukur dari klaster iris)
EXPR = [
    ('netral',  342, 205),
    ('senyum',  940, 202),
    ('sedih',   342, 630),
    ('marah',   940, 625),
    ('kaget',   342, 1048),
    ('lelah',   940, 1058),
    ('takut',   342, 1471),
    ('tertawa', 940, 1478),
]
CROP_W, CROP_TOP, CROP_BOT = 540, 140, 205   # relatif y mata

src = np.asarray(Image.open(SRC).convert('RGB')).astype(np.float32)

def ganti_latar(crop):
    """Putih terhubung tepi -> kulit. Putih mata di dalam garis mata tidak tersentuh."""
    cand = crop.min(axis=2) > 238
    lab, _ = ndimage.label(cand)
    tepi = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bg = np.isin(lab, list(tepi))
    # tepi lembut: piksel latar dekat fitur dibaur menurut kegelapannya
    d = np.clip((252 - crop.min(axis=2)) / 30.0, 0, 1)
    alpha = np.where(bg, 1 - d, 0)          # 1 = kulit penuh
    skin = np.array(SKIN, np.float32)
    return crop * (1 - alpha[..., None]) + skin * alpha[..., None]

for name, fx, ey in EXPR:
    crop = src[ey - CROP_TOP:ey + CROP_BOT, fx - CROP_W // 2:fx + CROP_W // 2].copy()
    crop = ganti_latar(crop)
    h, w = crop.shape[:2]
    nw, nh = round(w * SCALE), round(h * SCALE)
    big = np.asarray(Image.fromarray(np.clip(crop, 0, 255).astype(np.uint8))
                     .resize((nw, nh), Image.LANCZOS)).astype(np.float32)
    ox = round(TARGET[0] - (w / 2) * SCALE)
    oy = round(TARGET[1] - CROP_TOP * SCALE)
    canvas = np.ones((1024, 1024, 3), np.float32) * np.array(SKIN, np.float32)
    # tempel dengan potong aman di tepi kanvas
    x0, y0 = max(ox, 0), max(oy, 0)
    x1, y1 = min(ox + nw, 1024), min(oy + nh, 1024)
    canvas[y0:y1, x0:x1] = big[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
    Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8)).save(
        os.path.join(OUT, f'wajah-female-{name}.png'))
    print(name, 'ok')

try:
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 44)
except Exception:
    font = ImageFont.load_default()
sheet = Image.new('RGB', (4 * 512, 2 * 568), (24, 24, 28))
d = ImageDraw.Draw(sheet)
for i, (name, _, _) in enumerate(EXPR):
    im = Image.open(os.path.join(OUT, f'wajah-female-{name}.png')).resize((512, 512), Image.LANCZOS)
    x, y = (i % 4) * 512, (i // 4) * 568
    sheet.paste(im, (x, y + 56))
    d.text((x + 18, y + 6), name, fill=(255, 255, 255), font=font)
sheet.save(os.path.join(OUT, 'lembar-ekspresi-female.png'))
print('lembar kontak ok')
