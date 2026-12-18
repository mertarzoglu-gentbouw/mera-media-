#!/usr/bin/env python3
"""Carrousel 'Wat zit er in een renovatie-offerte van Mera?' (6 beelden, 1080x1350).
Inhoud uitsluitend volgens Mert (03/12/2026): renovatie en standaardofferte.
Gebruik: python3 tools/carrousel_renovatie_offerte.py <uit-prefix>
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mera_media import *  # noqa

STAPPEN = [
    ("Oud schrijnwerk eruit", "Het oude schrijnwerk wordt verwijderd en afgevoerd. De binnenbekleding wordt afgebroken.", None),
    ("Nieuw raam op maat", "Geplaatst door onze eigen monteurs en luchtdicht aangesloten.", None),
    ("Afkitten binnen en buiten", "Standaard inbegrepen in de offerte.", None),
    ("Binnenafwerking", "Omdat de binnenbekleding verdwijnt, is er altijd een binnenafwerking nodig: met MDF (panelen en chambranten) of met pleister. Als optie in uw offerte.", "Bij MDF doet de schilder het plamuren en schilderen."),
    ("Garantie", "Fabrieksgarantie op de profielen en 10 jaar garantie op de montage.", None),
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
        d.text((x, 1066), "Bewaar deze post voor uw renovatie.", font=f(38, 700), fill=WIT)
    assert y < 1030, (i, y)
    voet(d, W, 1170)
    im.save(uit, quality=90)


if __name__ == "__main__":
    pre = sys.argv[1]
    beeld({"titel": "Uw renovatie", "kern": "Wat zit er in een offerte van Mera?", "sub": "In 5 stappen. Swipe →"}, pre + "-1.jpg")
    for i, (k, t, n) in enumerate(STAPPEN, 1):
        stap(i, k, t, n, f"{pre}-{i+1}.jpg", laatste=(i == len(STAPPEN)))
