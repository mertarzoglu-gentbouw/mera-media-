#!/usr/bin/env python3
"""Tips voor thuis: tochttest met een blad papier (1080x1920, 30 fps) in de Mera-huisstijl.

  python3 tools/tip_tochttest.py controle uit.jpg 1.8,5.5,9.5      losse controlebeelden
  python3 tools/tip_tochttest.py cover uit.jpg                     coverbeeld (1080x1920)
  python3 tools/tip_tochttest.py render uit.mp4                    volledige video met outro en Mera-muziek

Alles is zelf getekend (geen AI-beelden, geen stockbeelden); het logo is altijd het originele bestand.
Methode: Verbraucherzentrale NRW, brochure "Fenster" (blad papier tussen kader en vleugel, op meerdere plaatsen).
"""
import math, os, shutil, subprocess, sys, tempfile
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mera_media as mm  # noqa: E402
import mera_reel as mr  # noqa: E402
import mera_doorsnede as md  # noqa: E402
from mera_doorsnede import W, H, FPS, BG, WIT, LG, GRIJS, GROEN, ease, smooth, mix  # noqa: E402

DUUR = 28.6
SS = 2                      # supersampling van de tekening
LY0, LY1 = 630, 1420        # verticale zone van de tekening
LIJN = (52, 58, 55); SUBGROEN = (214, 232, 206)

# ---------- teksten ----------
REEKS = "TIPS VOOR THUIS"
HOOK = [[("Sluit uw raam", False)], [("nog ", False), ("goed?", True)]]
TITEL = "De papiertest"
INTRO = "Test het zelf met één blad papier."
T_KLEIN = 2.5               # hook wordt kleine titel
STAPPEN = [  # van, tot, streepjes, nr, titel, uitleg
    (2.8, 7.2, 1, "01", "Blad papier ertussen", "Open het raam en leg een blad papier tussen het raam en het kader."),
    (7.2, 11.0, 2, "02", "Raam dicht", "Sluit het raam en draai de kruk volledig dicht."),
    (11.0, 15.6, 3, "03", "Trek zacht aan het blad", "Blijft het klemmen? Dan sluit uw raam daar goed."),
    (15.6, 20.4, 3, "03", "Glijdt het er zo uit?", "Dan sluit uw raam daar niet meer goed af."),
    (20.4, 24.8, 4, "04", "Herhaal rond het raam", "Test op meerdere plaatsen: boven, onder en aan beide zijkanten."),
]
T_EIND = 24.8
EIND_TITEL = "Glijdt het blad er vaak uit?"
EIND_TEKST = "Laat de dichtingen en de afstelling nakijken. Vragen? Stuur ons een bericht."

# ---------- raam (schermcoördinaten) ----------
FX0, FX1, FY0, FY1 = 190, 730, 690, 1370       # kader
TF = 44                                         # kaderbreedte
OX0, OX1, OY0, OY1 = FX0 + TF, FX1 - TF, FY0 + TF, FY1 - TF   # opening
OPDEK = 14
SX0, SX1, SY0, SY1 = OX0 - OPDEK, OX1 + OPDEK, OY0 - OPDEK, OY1 + OPDEK   # vleugel (dicht)
SW, SH = SX1 - SX0, SY1 - SY0
CY = (SY0 + SY1) / 2
TS = 56                                         # vleugelprofiel
PERS = 0.15                                     # perspectief bij het opendraaien
DIEPTE = 34                                     # dikte van de vleugel
THETA_OPEN = 58.0
K_KADER = (58, 66, 62); K_KADER_R = (40, 46, 43); K_BUITEN = (9, 12, 13)
K_VLEUGEL = (80, 90, 85); K_VLEUGEL_Z = (60, 68, 64); K_NAAD = (28, 33, 31)
K_GLAS = (24, 31, 29); K_GLANS = (46, 57, 53); K_DICHTING = (17, 19, 18)
K_KRUK = (212, 218, 214); K_KRUKPLAAT = (150, 158, 154); K_SCHARNIER = (128, 136, 132)
K_PAPIER = (247, 247, 243); K_PAPIER_L = (188, 193, 189)
K_TOCHT = (160, 198, 206)

PAP_W, PAP_H = 190, 250
PAP_X, PAP_Y = OX1 + 64, 1185                  # rustpositie (midden van het blad)
BADGE = (905, 1030)
MARKERS = [(460, SY0), (SX1, 860), (SX1, 1185), (460, SY1), (SX0, 1185), (SX0, 860)]

BG_IM = md.maak_achtergrond()
LOGO = mm.logo(360)
F_REEKS = mm.f(30, 700); F_HOOK = mm.f(92, 850); F_TITEL = mm.f(54, 850); F_INTRO = mm.f(44, 700)
F_NR = mm.f(54, 850); F_STAP = mm.f(50, 800); F_UITLEG = mm.f(36, 500)
F_LABEL = mm.f(24, 800); F_EIND1 = mm.f(50, 850); F_EIND2 = mm.f(35, 550)
F_VOET1 = mm.f(32, 600); F_VOET2 = mm.f(32, 700)


def lerp(a, b, t):
    return a + (b - a) * t


def seg(t, t0, t1):
    """0..1 tussen t0 en t1"""
    return max(0.0, min(1.0, (t - t0) / (t1 - t0)))


# ---------- toestand per tijdstip ----------

def toestand(t):
    s = {}
    # kruk: 0 = naar beneden (dicht), 90 = horizontaal (draaistand)
    s["kruk"] = 90 * smooth(seg(t, 2.8, 3.1)) - 90 * smooth(seg(t, 8.7, 9.3))
    s["theta"] = THETA_OPEN * (smooth(seg(t, 3.1, 4.1)) - smooth(seg(t, 7.5, 8.5)))
    # papier
    p_in = ease(seg(t, 4.3, 5.3))
    s["pap_a"] = p_in
    s["pap_dx"] = (1 - p_in) * 300
    s["pap_dy"] = (1 - p_in) * -70
    s["pap_rot"] = lerp(12, -4, p_in)
    # trekken, goed geval: blad klemt
    trek = 0.0
    if 11.6 <= t <= 13.4:
        q = (t - 11.6) / 1.8
        trek = 9 * abs(math.sin(q * math.pi * 3)) * (1 - 0.35 * q)
    # trekken, slecht geval: blad glijdt eruit
    if 16.2 <= t < 16.7:
        trek = 9 * abs(math.sin((t - 16.2) / 0.5 * math.pi))
    uit = ease(seg(t, 16.7, 17.8))
    s["pap_dx"] += trek + uit * 250
    s["pap_dy"] += uit * uit * 95
    s["pap_rot"] += uit * 22
    s["pap_a"] *= 1 - smooth(seg(t, 17.3, 17.8))
    s["pijl"] = max(md.venster({"van": 11.3, "tot": 13.6}, t, 0.3, 0.3), md.venster({"van": 15.9, "tot": 16.95}, t, 0.3, 0.25))
    s["pijl_dx"] = trek + uit * 250
    s["goed"] = md.venster({"van": 13.0, "tot": 15.7}, t, 0.35, 0.35)
    s["slecht"] = md.venster({"van": 17.7, "tot": 20.5}, t, 0.35, 0.35)
    s["tocht"] = md.venster({"van": 17.6, "tot": 20.5}, t, 0.5, 0.4)
    s["markers"] = [ease(seg(t, 20.8 + 0.45 * k, 21.3 + 0.45 * k)) for k in range(len(MARKERS))]
    s["venster_in"] = ease(seg(t, 0.35, 1.1))
    return s


# ---------- tekening (2x) ----------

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

    def lijn(self, pts, fill, width, rond=True):
        q = [self.p(x, y) for x, y in pts]
        self.d.line(q, fill=fill, width=int(width * SS), joint="curve")
        if rond:
            r = width * SS / 2
            for x, y in (q[0], q[-1]):
                self.d.ellipse([x - r, y - r, x + r, y + r], fill=fill)

    def cirkel(self, x, y, r, fill=None, outline=None, width=0):
        cx, cy = self.p(x, y)
        self.d.ellipse([cx - r * SS, cy - r * SS, cx + r * SS, cy + r * SS], fill=fill, outline=outline, width=int(width * SS))

    def rect(self, x0, y0, x1, y1, fill=None, outline=None, width=0):
        a = self.p(x0, y0); b = self.p(x1, y1)
        self.d.rectangle([a[0], a[1], b[0], b[1]], fill=fill, outline=outline, width=int(width * SS))


def vleugel_punt(theta, u, v):
    th = math.radians(theta)
    x = SX0 + u * SW * math.cos(th)
    sc = 1 + PERS * u * math.sin(th)
    return (x, CY + (v - 0.5) * SH * sc)


def teken_papier(L, s, a_extra=1.0):
    a = s["pap_a"] * a_extra
    if a <= 0.01:
        return
    cx, cy = PAP_X + s["pap_dx"], PAP_Y + s["pap_dy"]
    r = math.radians(s["pap_rot"]); c, sn = math.cos(r), math.sin(r)

    def pt(dx, dy):
        return (cx + dx * c - dy * sn, cy + dx * sn + dy * c)
    hw, hh = PAP_W / 2, PAP_H / 2
    al = int(255 * a)
    L.poly([pt(-hw + 7, -hh + 9), pt(hw + 7, -hh + 9), pt(hw + 7, hh + 9), pt(-hw + 7, hh + 9)], (0, 0, 0, int(90 * a)))
    L.poly([pt(-hw, -hh), pt(hw, -hh), pt(hw, hh), pt(-hw, hh)], K_PAPIER + (al,), K_PAPIER_L + (al,), 2)
    for k in range(5):  # tekstlijntjes op het blad
        y = -hh + 46 + k * 34
        L.lijn([pt(-hw + 30, y), pt(hw - (30 if k < 4 else 80), y)], (206, 210, 206, al), 5, rond=False)


def teken_vleugel(L, s):
    th = s["theta"]

    def P(u, v):
        return vleugel_punt(th, u, v)
    sinth = math.sin(math.radians(th))
    if sinth > 0.01:  # zijkant van de vleugel met de dichting
        dx = DIEPTE * sinth
        a, b = P(1, 0), P(1, 1)
        kort = 5 * sinth
        zij = [a, (a[0] + dx, a[1] + kort), (b[0] + dx, b[1] - kort), b]
        L.poly(zij, K_VLEUGEL_Z + (255,))
        m0 = (a[0] + dx * 0.55, a[1] + kort * 0.55 + 10); m1 = (b[0] + dx * 0.55, b[1] - kort * 0.55 - 10)
        L.lijn([m0, m1], K_DICHTING + (255,), max(2.5, 7 * sinth), rond=False)
    L.poly([P(0, 0), P(1, 0), P(1, 1), P(0, 1)], K_VLEUGEL + (255,), K_NAAD + (255,), 3)
    ut, vt = TS / SW, TS / SH
    L.poly([P(ut, vt), P(1 - ut, vt), P(1 - ut, 1 - vt), P(ut, 1 - vt)], K_GLAS + (255,), K_NAAD + (255,), 4)
    L.lijn([P(0.34, 0.66), P(0.56, 0.30)], K_GLANS + (255,), 9)
    for v in (0.13, 0.87):  # scharnieren
        x, y = P(0, v)
        L.rect(x - 9, y - 26, x + 5, y + 26, fill=K_SCHARNIER + (255,))
    # kruk
    uk = 1 - (TS / 2) / SW
    px, py = P(uk, 0.5)
    L.poly([P(uk - 11 / SW, 0.5 - 36 / SH), P(uk + 11 / SW, 0.5 - 36 / SH), P(uk + 11 / SW, 0.5 + 36 / SH), P(uk - 11 / SW, 0.5 + 36 / SH)],
           K_KRUKPLAAT + (255,))
    fi = math.radians(s["kruk"]); lengte = 92
    ex, ey = P(uk - lengte * math.sin(fi) / SW, 0.5 + lengte * math.cos(fi) / SH)
    L.lijn([(px + 3, py + 4), (ex + 3, ey + 4)], (0, 0, 0, 90), 17)
    L.lijn([(px, py), (ex, ey)], K_KRUK + (255,), 17)


def teken_pijl(L, s):
    a = s["pijl"]
    if a <= 0.01:
        return
    al = int(255 * a)
    x0 = PAP_X + PAP_W / 2 + 26 + s["pijl_dx"]; y = PAP_Y
    x1 = x0 + 84
    L.lijn([(x0, y), (x1, y)], LG + (al,), 9)
    L.lijn([(x1 - 26, y - 24), (x1 + 4, y), (x1 - 26, y + 24)], LG + (al,), 9)


def teken_tocht(L, s, t):
    a = s["tocht"]
    if a <= 0.01:
        return
    for k, y0 in enumerate((1115, 1185, 1255)):
        pts = []
        fase = t * 3.2 + k * 1.3
        lengte = 150
        for i in range(0, lengte + 1, 6):
            x = SX1 + 8 + i
            y = y0 + 9 * math.sin(i / 21.0 - fase) * min(1, i / 40)
            pts.append((x, y))
        # kop van de luchtstroom loopt van links naar rechts
        kop = (t * 0.9 + k * 0.33) % 1.0
        n = len(pts)
        i0 = int(max(0, kop - 0.55) * n); i1 = max(i0 + 2, int(min(1.0, kop + 0.25) * n))
        L.lijn(pts[i0:i1], K_TOCHT + (int(210 * a),), 6)


def teken_badge(L, d_tekst, s):
    """vinkje (klemt) of uitroepteken (glijdt eruit)"""
    bx, by = BADGE
    g = s["goed"]
    if g > 0.01:
        r = 46 * (0.7 + 0.3 * g); al = int(255 * g)
        L.cirkel(bx, by, r, fill=GROEN + (al,), outline=LG + (al,), width=4)
        L.lijn([(bx - 20, by + 2), (bx - 6, by + 17), (bx + 21, by - 15)], WIT + (al,), 8)
    b = s["slecht"]
    if b > 0.01:
        r = 46 * (0.7 + 0.3 * b); al = int(255 * b)
        L.cirkel(bx, by, r, fill=(30, 34, 32, al), outline=WIT + (al,), width=4)
        L.lijn([(bx, by - 21), (bx, by + 6)], WIT + (al,), 8)
        L.cirkel(bx, by + 22, 5.5, fill=WIT + (al,))


def teken_markers(L, s, t):
    for k, (mx, my) in enumerate(MARKERS):
        a = s["markers"][k]
        if a <= 0.01:
            continue
        al = int(255 * a)
        puls = 0.5 + 0.5 * math.sin(t * 4.0 - k * 0.9)
        L.cirkel(mx, my, 30 + 8 * puls, outline=LG + (int(150 * a * (1 - 0.5 * puls)),), width=3)
        L.cirkel(mx, my, 24 * (0.6 + 0.4 * a), fill=GROEN + (al,), outline=LG + (al,), width=3)
        L.poly([(mx - 8, my - 11), (mx + 8, my - 11), (mx + 8, my + 11), (mx - 8, my + 11)], K_PAPIER + (al,))


def tekening(t, s):
    L = Laag()
    # kader en opening
    L.rect(FX0, FY0, FX1, FY1, fill=K_KADER + (255,))
    L.rect(FX0, FY0, FX1, FY1, outline=K_NAAD + (255,), width=3)
    L.rect(OX0, OY0, OX1, OY1, fill=K_BUITEN + (255,), outline=K_KADER_R + (255,), width=7)
    L.rect(OX0 - 9, OY0 - 9, OX1 + 9, OY1 + 9, outline=K_DICHTING + (255,), width=4)   # dichting op het kader
    teken_papier(L, s)
    teken_vleugel(L, s)
    teken_tocht(L, s, t)
    teken_pijl(L, s)
    teken_badge(L, None, s)
    teken_markers(L, s, t)
    klein = L.im.resize((W, LY1 - LY0), Image.LANCZOS)
    if s["venster_in"] < 1:
        klein.putalpha(klein.getchannel("A").point(lambda v: int(v * s["venster_in"])))
    return klein


# ---------- tekst ----------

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


def staptekst(d, t):
    x = 84
    a = md.venster({"van": 0.9, "tot": T_KLEIN + 0.1}, t, 0.4, 0.3)
    if a > 0:
        d.text((x, 1500 + (1 - a) * 16), INTRO, font=F_INTRO, fill=mix(BG, WIT, a))
    for van, tot, n, nr, titel, uitleg in STAPPEN:
        a = md.venster({"van": van + 0.05, "tot": tot - 0.02}, t, 0.35, 0.25)
        if a <= 0:
            continue
        y = 1440 + (1 - a) * 18
        d.text((x, y), nr, font=F_NR, fill=mix(BG, LG, a))
        d.text((x + d.textlength(nr, font=F_NR) + 22, y + 3), titel, font=F_STAP, fill=mix(BG, WIT, a))
        for k, r in enumerate(mm.wrap(d, uitleg, F_UITLEG, W - 2 * x)[:2]):
            d.text((x, y + 86 + k * 50), r, font=F_UITLEG, fill=mix(BG, GRIJS, a))


def labels(d, s):
    bx, by = BADGE
    if s["goed"] > 0.01:
        midden_tracked(d, bx, by + 64, "KLEMT", F_LABEL, mix(BG, LG, s["goed"]))
    if s["slecht"] > 0.01:
        midden_tracked(d, bx, by + 64, "GLIJDT ERUIT", F_LABEL, mix(BG, WIT, s["slecht"]))


def eindkaart(im, d, t):
    e = smooth(seg(t, T_EIND, T_EIND + 0.6))
    if e <= 0:
        return
    x0, y0, x1, y1 = 60, 1424, W - 60, 1660
    breedte = int((x1 - x0) * e)
    d.rounded_rectangle([x0, y0, x0 + max(breedte, 40), y1], radius=22, fill=GROEN)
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


def frame(t):
    im = BG_IM.copy()
    im.paste(LOGO, (84, 120), LOGO)
    s = toestand(t)
    tek = tekening(t, s)
    im.paste(tek, (0, LY0), tek)
    d = ImageDraw.Draw(im)
    kop(d, t)
    labels(d, s)
    staptekst(d, t)
    eindkaart(im, d, t)
    voet(d, t)
    return im


def cover():
    """coverbeeld: grote haak met het ingeklemde blad"""
    im = BG_IM.copy()
    im.paste(LOGO, (84, 120), LOGO)
    s = toestand(12.3); s["pijl_dx"] = 0; s["pap_dx"] = 0
    tek = tekening(12.3, s)
    im.paste(tek, (0, LY0), tek)
    d = ImageDraw.Draw(im)
    kop(d, 1.9); staptekst(d, 1.9); voet(d, 1.9)
    return im


def controle(uit, tijden):
    bs = [frame(t) for t in tijden]; sw = 540
    sheet = Image.new("RGB", (sw * len(bs) + 10 * (len(bs) - 1), int(H * sw / W)), (255, 255, 255))
    for i, b in enumerate(bs):
        sheet.paste(b.resize((sw, int(H * sw / W)), Image.LANCZOS), (i * (sw + 10), 0))
    sheet.save(uit, quality=90)


def render(uit):
    tmp = tempfile.mkdtemp(prefix="tochttest-")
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
