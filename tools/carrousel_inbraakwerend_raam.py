#!/usr/bin/env python3
"""Carrousel 'Inbraakwerend raam: waar let u op?' (6 beelden, 1080x1350).
Inhoud uitsluitend volgens de brochure 'Veilig Wonen' (FOD Binnenlandse Zaken, besafe.be),
de folder inbraakpreventie 2026 (Stad Leuven, politie.be) en 'Stap 2: Fysische beveiliging' (PZ HerKo).
Gebruik: python3 tools/carrousel_inbraakwerend_raam.py <uit-prefix>
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mera_media import *  # noqa

STAPPEN = [
    ("Paddenstoelnokken", "Ze beletten dat een inbreker de ruimte tussen raam en kader als hefboom gebruikt.", "Gewone rolnokken bieden weinig weerstand."),
    ("Afsluitbare raamkruk", "Een raamkruk die u met een sleutel afsluit. Inbrekers boren soms een gaatje ter hoogte van de kruk.", "Laat de sleutel niet op het raam zitten."),
    ("Gelaagd glas", "Gelaagd glas is moeilijk in te slaan en vormt voor de inbreker een extra hindernis.", None),
    ("Stevig verankerd", "Het raamkader moet stevig verankerd zitten in het metselwerk. Inbraakwerende producten werken alleen als ze professioneel geplaatst zijn.", None),
    ("Niet op kiep", "Een raam op kiep is een open raam. Gaat u weg? Sluit alle ramen, ook die van het toilet en de garage.", None),
]


def stap(i, kop, tekst, noot, uit, laatste=False):
    W, H, x = 1080, 1350, 80
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    lg = logo(380); im.paste(lg, (x - 4, 80), lg); d = ImageDraw.Draw(im)
    t = f"{i:02d} / {len(STAPPEN):02d}"; ft = f(30, 600)
    d.text((W - x - d.textlength(t, font=ft), 110), t, font=ft, fill=GRIJS)
    y = 300
    d.text((x - 6, y), f"{i:02d}", font=f(200, 900), fill=LICHTGROEN); y += 250
    d.rectangle([x, y, x + 120, y + 10], fill=GROEN); y += 50
    for r in wrap(d, kop, f(72, 800), W - 2 * x):
        d.text((x, y), r, font=f(72, 800), fill=WIT); y += 86
    y += 30
    for r in wrap(d, tekst, f(42, 500), W - 2 * x):
        d.text((x, y), r, font=f(42, 500), fill=GRIJS); y += 58
    if noot:
        y += 24
        for r in wrap(d, noot, f(34, 500), W - 2 * x):
            d.text((x, y), r, font=f(34, 500), fill=SUBGROEN); y += 46
    if laatste:
        d.rectangle([0, 1040, W, 1130], fill=GROEN)
        d.text((x, 1066), "Bewaar deze post voor later.", font=f(38, 700), fill=WIT)
    assert y < 1030, (i, y)
    voet(d, W, 1170)
    im.save(uit, quality=90)


if __name__ == "__main__":
    pre = sys.argv[1]
    beeld({"titel": "Inbraakwerend raam", "kern": "Waar let u op?", "sub": "5 punten. Swipe →"}, pre + "-1.jpg")
    for i, (k, t, n) in enumerate(STAPPEN, 1):
        stap(i, k, t, n, f"{pre}-{i+1}.jpg", laatste=(i == len(STAPPEN)))
