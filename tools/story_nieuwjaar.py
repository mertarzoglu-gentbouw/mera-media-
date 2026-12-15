#!/usr/bin/env python3
"""Story nieuwjaarswens 2027 (1080x1920) in de Mera-huisstijl, met het originele logo."""
import sys, math, random
sys.path.insert(0, "/tmp/mera-media-/tools")
from PIL import Image, ImageDraw, ImageFilter
import mera_media as mm
import mera_doorsnede as md
from mera_doorsnede import W, H, WIT, LG, GRIJS, GROEN

im = md.maak_achtergrond().copy()
# zachte gloed achter het raam
gl = Image.new("L", (W, H), 0); gd = ImageDraw.Draw(gl)
gd.ellipse([180, 420, 900, 1220], fill=70); gl = gl.filter(ImageFilter.GaussianBlur(120))
im = Image.composite(Image.new("RGB", (W, H), (40, 70, 30)), im, gl)
d = ImageDraw.Draw(im)
lg = mm.logo(360); im.paste(lg, (84, 120), lg)
d.text((84, 320), "NIEUWJAAR 2027", font=mm.f(30, 700), fill=LG)
d.rectangle([84, 362, 154, 366], fill=LG)
# raam (kader, middenstijl), met lichtpuntjes als vuurwerk door het glas
x0, y0, x1, y1 = 300, 560, 780, 1180
d.rectangle([x0, y0, x1, y1], fill=(36, 42, 40))
d.rectangle([x0 + 32, y0 + 32, x1 - 32, y1 - 32], fill=(20, 26, 30))
d.rectangle([538, y0 + 32, 552, y1 - 32], fill=(36, 42, 40))
d.rectangle([x0 - 30, y1 + 10, x1 + 30, y1 + 22], fill=(52, 58, 56))
random.seed(7)
def burst(cx, cy, r, kl, n=18):
    for k in range(n):
        a = 2 * math.pi * k / n
        for s in (0.45, 0.72, 1.0):
            px, py = cx + r * s * math.cos(a), cy + r * s * math.sin(a)
            q = 3 if s == 1.0 else 2
            d.ellipse([px - q, py - q, px + q, py + q], fill=kl)
burst(430, 760, 70, LG); burst(660, 700, 55, WIT, 14); burst(640, 950, 80, (200, 225, 190), 20)
burst(420, 1010, 45, LG, 12)
# kader opnieuw over de punten (punten alleen in het glas)
d.rectangle([x0, y0, x1, y0 + 31], fill=(36, 42, 40)); d.rectangle([x0, y1 - 31, x1, y1], fill=(36, 42, 40))
d.rectangle([x0, y0, x0 + 31, y1], fill=(36, 42, 40)); d.rectangle([x1 - 31, y0, x1, y1], fill=(36, 42, 40))
d.rectangle([538, y0 + 32, 552, y1 - 32], fill=(36, 42, 40))
d.text((84, 1270), "Gelukkig", font=mm.f(96, 850), fill=WIT)
d.text((84, 1380), "nieuwjaar!", font=mm.f(96, 850), fill=LG)
d.text((84, 1510), "Wij wensen u een warm en gezond 2027.", font=mm.f(40, 600), fill=(220, 224, 222))
d.text((84, 1566), "Het team van Mera – Ramen & Deuren", font=mm.f(34, 500), fill=GRIJS)
im.save(sys.argv[1], quality=92)
