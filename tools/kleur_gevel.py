#!/usr/bin/env python3
"""Kleur en stijl: welke raamkleur past bij uw gevel? (1080x1920, 30 fps) in de Mera-huisstijl.

  python3 tools/kleur_gevel.py controle uit.jpg 1.8,5.5,9.5      losse controlebeelden
  python3 tools/kleur_gevel.py cover uit.jpg                     coverbeeld (1080x1920)
  python3 tools/kleur_gevel.py render uit.mp4                    volledige video met outro en Mera-muziek

Alles is schematisch zelf getekend (geen foto's, geen AI-beelden); het logo is altijd het originele bestand.
Bronnen: bouwinfo.be-artikels over kleurkeuze van ramen (Belisol 2021, Reynaers 2026, Deceuninck 2026).
"""
import math, os, shutil, subprocess, sys, tempfile
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mera_media as mm  # noqa: E402
import mera_reel as mr  # noqa: E402
import mera_doorsnede as md  # noqa: E402
from mera_doorsnede import W, H, FPS, BG, WIT, LG, GRIJS, GROEN, ease, smooth, mix  # noqa: E402

DUUR = 28.6
SS = 2
LY0, LY1 = 600, 1420
LIJN = (52, 58, 55); SUBGROEN = (214, 232, 206)

REEKS = "KLEUR EN STIJL"
HOOK = [[("Welke kleur past", False)], [("bij ", False), ("uw gevel?", True)]]
TITEL = "Kleur van uw ramen"
INTRO = "Vier vuistregels om te kiezen."
T_KLEIN = 2.5
STAPPEN = [  # van, tot, streepjes, nr, titel, uitleg
    (2.8, 7.4, 1, "01", "Lichte gevel", "Donkere ramen, zoals antraciet of zwart, geven een strak contrast."),
    (7.4, 12.0, 2, "02", "Donkere gevel", "Zachte grijs- of aardetinten sluiten mooi aan bij het geheel."),
    (12.0, 16.6, 3, "03", "Baksteen? Kijk naar de voegen", "Ook de kleur van de voegen bepaalt hoe uw gevel oogt."),
    (16.6, 21.2, 4, "04", "Binnen een andere kleur", "Buiten past bij de gevel, binnen bij uw interieur."),
    (21.2, 25.0, 4, "04", "Denk aan het geheel", "Stem ramen en voordeur op elkaar af. Kies een kleur die u over jaren nog mooi vindt."),
]
T_EIND = 25.0
EIND_TITEL = "Twijfelt u over de kleur?"
EIND_TEKST = "Stuur ons een bericht. We denken graag met u mee."

# kleuren
CREPI = (228, 224, 214); DONKER = (66, 68, 70); STEEN = (168, 92, 62); VOEG = (214, 208, 196)
ANTR = (52, 56, 58); AARDE = (150, 132, 108); WITR = (240, 240, 236); EIK = (176, 128, 80)
DAK = (34, 38, 40); GLAS = (40, 58, 62); GLANS = (70, 92, 96)

# huis
HX0, HX1, HY0, HY1 = 170, 910, 860, 1360
NOK = (540, 660)
RAMEN = [(250, 920, 480, 1100), (600, 920, 830, 1100), (250, 1160, 480, 1340)]
DEUR = (640, 1150, 790, 1360)
TF = 16


def seg(t, t0, t1):
    return max(0.0, min(1.0, (t - t0) / (t1 - t0)))


def toestand(t):
    s = {}
    a1 = smooth(seg(t, 3.0, 3.9)); a2 = smooth(seg(t, 7.6, 8.5)); a3 = smooth(seg(t, 12.2, 13.1))
    gevel = mix((196, 196, 190), CREPI, a1); gevel = mix(gevel, DONKER, a2); gevel = mix(gevel, STEEN, a3)
    raam = mix(WITR, ANTR, smooth(seg(t, 3.6, 4.6))); raam = mix(raam, AARDE, smooth(seg(t, 8.2, 9.2)))
    raam = mix(raam, ANTR, smooth(seg(t, 12.8, 13.7)))
    s["gevel"], s["raam"] = gevel, raam
    s["voeg"] = smooth(seg(t, 12.2, 13.1))
    s["voegpuls"] = md.venster({"van": 13.4, "tot": 16.5}, t, 0.4, 0.4)
    s["huis"] = ease(seg(t, 0.35, 1.1)) * (1 - smooth(seg(t, 16.6, 17.2))) + smooth(seg(t, 20.9, 21.6))
    s["split"] = md.venster({"van": 16.9, "tot": 21.2}, t, 0.5, 0.4)
    s["splitopen"] = ease(seg(t, 17.6, 18.8))
    s["markers"] = [ease(seg(t, 21.8 + 0.4 * k, 22.3 + 0.4 * k)) for k in range(4)]
    s["chips"] = md.venster({"van": 3.2, "tot": 16.6}, t, 0.4, 0.4)
    return s


class Laag:
    def __init__(self):
        self.im = Image.new("RGBA", (W * SS, (LY1 - LY0) * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def p(self, x, y):
        return (x * SS, (y - LY0) * SS)

    def poly(self, pts, fill, outline=None, width=0):
        q = [self.p(x, y) for x, y in pts]
        self.d.polygon(q, fill=fill)
        if outline:
            self.d.line(q + [q[0]], fill=outline, width=int(width * SS), joint="curve")

    def lijn(self, pts, fill, width):
        self.d.line([self.p(x, y) for x, y in pts], fill=fill, width=max(1, int(width * SS)))

    def rect(self, x0, y0, x1, y1, fill=None, outline=None, width=0):
        a = self.p(x0, y0); b = self.p(x1, y1)
        self.d.rectangle([a[0], a[1], b[0], b[1]], fill=fill, outline=outline, width=int(width * SS))

    def cirkel(self, x, y, r, fill=None, outline=None, width=0):
        cx, cy = self.p(x, y)
        self.d.ellipse([cx - r * SS, cy - r * SS, cx + r * SS, cy + r * SS], fill=fill, outline=outline, width=int(width * SS))


def teken_raam(L, x0, y0, x1, y1, kl, tf=TF, deur=False):
    L.rect(x0, y0, x1, y1, fill=kl + (255,))
    L.rect(x0 + tf, y0 + tf, x1 - tf, y1 - tf, fill=GLAS + (255,))
    if not deur:
        mx = (x0 + x1) / 2
        L.rect(mx - tf / 2, y0, mx + tf / 2, y1, fill=kl + (255,))
        for a, b in ((x0 + tf, mx - tf / 2), (mx + tf / 2, x1 - tf)):
            L.lijn([(a + 18, y1 - tf - 40), (a + 60, y0 + tf + 30)], GLANS + (255,), 6)
    else:
        L.rect(x0 + tf, (y0 + y1) / 2 - tf / 2, x1 - tf, (y0 + y1) / 2 + tf / 2, fill=kl + (255,))
        L.rect(x1 - tf - 26, (y0 + y1) / 2 + 20, x1 - tf - 14, (y0 + y1) / 2 + 80, fill=(200, 205, 202, 255))
    L.rect(x0, y0, x1, y1, outline=(20, 22, 21, 255), width=2)


def teken_huis(L, s):
    g = s["gevel"]
    L.poly([(HX0 - 40, HY0), NOK, (HX1 + 40, HY0)], DAK + (255,))
    L.rect(HX0, HY0, HX1, HY1, fill=g + (255,))
    if s["voeg"] > 0.01:  # baksteenverband met voegen
        puls = s["voegpuls"]
        vk = mix(g, mix(VOEG, (245, 240, 225), puls), s["voeg"])
        dikte = 3 + 2 * puls
        y = HY0 + 22
        rij = 0
        while y < HY1:
            L.lijn([(HX0, y), (HX1, y)], vk + (255,), dikte)
            x = HX0 + (0 if rij % 2 else 40)
            while x < HX1:
                L.lijn([(x, y - 22), (x, y)], vk + (255,), dikte)
                x += 80
            y += 22; rij += 1
    L.rect(HX0 - 30, HY1, HX1 + 30, HY1 + 8, fill=(60, 66, 63, 255))
    kl = s["raam"]
    for r in RAMEN:
        L.rect(r[0] - 6, r[3], r[2] + 6, r[3] + 10, fill=(150, 152, 148, 255))  # dorpel
        teken_raam(L, *r, kl)
    teken_raam(L, *DEUR, kl, tf=18, deur=True)


def teken_split(L, s):
    """één groot raam: links buitenkant, rechts binnenkant"""
    a = s["split"]
    x0, y0, x1, y1 = 260, 720, 820, 1340
    gap = 40 * s["splitopen"]
    mx = (x0 + x1) / 2
    lagen = Laag()
    teken_raam(lagen, x0 - gap, y0, mx - gap, y1, ANTR, tf=34, deur=True)
    teken_raam(lagen, mx + gap, y0, x1 + gap, y1, WITR, tf=34, deur=True)
    al = lagen.im.getchannel("A").point(lambda v: int(v * a))
    lagen.im.putalpha(al)
    L.im.alpha_composite(lagen.im)


def tekening(t, s):
    L = Laag()
    if s["huis"] > 0.01:
        H_ = Laag(); teken_huis(H_, s)
        H_.im.putalpha(H_.im.getchannel("A").point(lambda v: int(v * min(1, s["huis"]))))
        L.im.alpha_composite(H_.im)
    if s["split"] > 0.01:
        teken_split(L, s)
    pts = [(365, 1010), (715, 1010), (365, 1250), (715, 1255)]
    for k, (mx, my) in enumerate(pts):
        a = s["markers"][k]
        if a <= 0.01:
            continue
        al = int(255 * a)
        L.cirkel(mx, my, 30 * (0.6 + 0.4 * a), outline=LG + (al,), width=5)
    return L.im.resize((W, LY1 - LY0), Image.LANCZOS)


F_REEKS = mm.f(30, 700); F_HOOK = mm.f(92, 850); F_TITEL = mm.f(54, 850); F_INTRO = mm.f(44, 700)
F_NR = mm.f(54, 850); F_STAP = mm.f(46, 800); F_UITLEG = mm.f(36, 500)
F_LABEL = mm.f(24, 800); F_EIND1 = mm.f(50, 850); F_EIND2 = mm.f(35, 550)
F_VOET1 = mm.f(32, 600); F_VOET2 = mm.f(32, 700)
BG_IM = md.maak_achtergrond()
LOGO = mm.logo(360)


def midden_tracked(d, cx, y, tekst, ft, kleur, tr=3):
    b = sum(d.textlength(c, font=ft) + tr for c in tekst) - tr
    mr.draw_tracked(d, cx - b / 2, y, tekst, ft, kleur + (255,), tr)


def kop(d, t):
    x = 84
    a = ease(t / 0.6)
    if a > 0:
        mr.draw_tracked(d, x, 318, REEKS, F_REEKS, mix(BG, LG, a) + (255,), 6)
        d.rectangle([x, 362, x + int(70 * a), 365], fill=mix(BG, LG, a))
    weg = smooth(seg(t, T_KLEIN - 0.35, T_KLEIN))
    if weg < 1:
        for k, stukken in enumerate(HOOK):
            p = ease((t - 0.12 - 0.14 * k) / 0.55) * (1 - weg)
            if p <= 0:
                continue
            xx = x; y = 392 + k * 96 + (1 - ease((t - 0.12 - 0.14 * k) / 0.55)) * 50 - weg * 24
            for tekst, acc in stukken:
                d.text((xx, y), tekst, font=F_HOOK, fill=mix(BG, LG if acc else WIT, p))
                xx += d.textlength(tekst, font=F_HOOK)
    k_in = ease(seg(t, T_KLEIN - 0.1, T_KLEIN + 0.45))
    if k_in > 0:
        d.text((x, 396 + (1 - k_in) * 22), TITEL, font=F_TITEL, fill=mix(BG, WIT, k_in))
        aan = 0
        for van, tot, n, *_ in STAPPEN:
            if t >= van:
                aan = n
        for i in range(4):
            x0 = x + i * 70
            kl = LG if i < aan else LIJN
            d.rounded_rectangle([x0, 484, x0 + 56, 492], radius=4, fill=mix(BG, kl, k_in))


def chips(d, s):
    a = s["chips"]
    if a <= 0.01:
        return
    x = 700
    for k, (lab, kl) in enumerate((("GEVEL", s["gevel"]), ("RAAM", s["raam"]))):
        y = 560 + k * 0
        xx = x + k * 170
        d.rounded_rectangle([xx, y, xx + 56, y + 56], radius=12, fill=mix(BG, kl, a), outline=mix(BG, (90, 98, 94), a), width=2)
        d.text((xx + 68, y + 16), lab, font=F_LABEL, fill=mix(BG, GRIJS, a))


def split_labels(d, s):
    a = s["split"] * s["splitopen"]
    if a <= 0.01:
        return
    midden_tracked(d, 400, 655, "BUITEN", F_LABEL, mix(BG, LG, a))
    midden_tracked(d, 680, 655, "BINNEN", F_LABEL, mix(BG, LG, a))


def staptekst(d, t):
    x = 84
    a = md.venster({"van": 0.9, "tot": T_KLEIN + 0.1}, t, 0.4, 0.3)
    if a > 0:
        d.text((x, 1480 + (1 - a) * 16), INTRO, font=F_INTRO, fill=mix(BG, WIT, a))
    for van, tot, n, nr, titel, uitleg in STAPPEN:
        a = md.venster({"van": van + 0.05, "tot": tot - 0.02}, t, 0.35, 0.25)
        if a <= 0:
            continue
        y = 1450 + (1 - a) * 18
        if nr == STAPPEN[-1][3] and titel == STAPPEN[-1][4]:
            nr = "+"
        d.text((x, y), nr, font=F_NR, fill=mix(BG, LG, a))
        d.text((x + d.textlength(nr, font=F_NR) + 22, y + 5), titel, font=F_STAP, fill=mix(BG, WIT, a))
        for k, r in enumerate(mm.wrap(d, uitleg, F_UITLEG, W - 2 * x)[:3]):
            d.text((x, y + 84 + k * 48), r, font=F_UITLEG, fill=mix(BG, GRIJS, a))


def eindkaart(d, t):
    e = smooth(seg(t, T_EIND, T_EIND + 0.6))
    if e <= 0:
        return
    x0, y0, x1, y1 = 60, 1424, W - 60, 1660
    d.rounded_rectangle([x0, y0, x0 + max(int((x1 - x0) * e), 40), y1], radius=22, fill=GROEN)
    q = ease(seg(t, T_EIND + 0.35, T_EIND + 0.9))
    if q > 0:
        tx = 96 + (1 - q) * 40
        d.text((tx, y0 + 26), EIND_TITEL, font=F_EIND1, fill=mix(GROEN, WIT, q))
        for k, r in enumerate(mm.wrap(d, EIND_TEKST, F_EIND2, x1 - x0 - 72)[:2]):
            d.text((tx, y0 + 104 + k * 48), r, font=F_EIND2, fill=mix(GROEN, SUBGROEN, q))


def voet(d, t):
    a = ease(seg(t, 0.6, 1.2))
    if a <= 0:
        return
    x = 84; y = 1716
    d.line([(x, y), (W - x, y)], fill=mix(BG, LIJN, a), width=2)
    d.text((x, y + 30), "Gratis opmeting aan huis", font=F_VOET1, fill=mix(BG, WIT, a))
    tk = "mera-rd.be"
    d.text((W - x - d.textlength(tk, font=F_VOET2), y + 30), tk, font=F_VOET2, fill=mix(BG, LG, a))


def frame(t, tekst_t=None, zonder_chips=False):
    im = BG_IM.copy()
    im.paste(LOGO, (84, 120), LOGO)
    s = toestand(t)
    if zonder_chips:  # cover: de chips GEVEL/RAAM mogen de haak niet raken (feedback Mert 09/12)
        s["chips"] = 0
    tek = tekening(t, s)
    im.paste(tek, (0, LY0), tek)
    d = ImageDraw.Draw(im)
    tt = t if tekst_t is None else tekst_t
    kop(d, tt); chips(d, s); split_labels(d, s); staptekst(d, tt); eindkaart(d, tt); voet(d, tt)
    return im


def cover():
    return frame(5.5, tekst_t=1.9, zonder_chips=True)


def controle(uit, tijden):
    bs = [frame(t) for t in tijden]; sw = 540
    sheet = Image.new("RGB", (sw * len(bs) + 10 * (len(bs) - 1), int(H * sw / W)), (255, 255, 255))
    for i, b in enumerate(bs):
        sheet.paste(b.resize((sw, int(H * sw / W)), Image.LANCZOS), (i * (sw + 10), 0))
    sheet.save(uit, quality=90)


def render(uit):
    tmp = tempfile.mkdtemp(prefix="kleur-")
    hoofd = os.path.join(tmp, "hoofd-bezig.mp4")
    n = int(round(DUUR * FPS))
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-vf", f"fade=t=out:st={DUUR - 0.35:.3f}:d=0.35", *mr.ENC, hoofd],
                         stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(frame(i / FPS).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit("ffmpeg mislukt")
    klaar = os.path.join(tmp, "hoofd.mp4"); os.rename(hoofd, klaar)
    outro = os.path.join(tmp, "outro.mp4"); mr.outro_mp4(outro)
    lijst = os.path.join(tmp, "l.txt"); open(lijst, "w").write(f"file '{klaar}'\nfile '{outro}'\n")
    stil = os.path.join(tmp, "stil.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lijst, "-c", "copy", stil], check=True)
    mr.muziek(stil, uit, "auto")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if sys.argv[1] == "controle":
        controle(sys.argv[2], [float(x) for x in sys.argv[3].split(",")])
    elif sys.argv[1] == "cover":
        cover().save(sys.argv[2], quality=92)
    else:
        render(sys.argv[2])
