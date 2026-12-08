#!/usr/bin/env python3
"""Mera – reeks "Wat zit erin?": doorsnede-video's (1080x1920, 30 fps) in de Mera-huisstijl.

  python3 tools/mera_doorsnede.py spec.json uit.mp4            volledige video (met outro en Mera-muziek)
  python3 tools/mera_doorsnede.py spec.json controle.jpg 2,6,12  losse controlebeelden op die tijdstippen

Een doorsnede is een 2D-profiel (in mm) dat in 3D wordt uitgetrokken en schuin bekeken, met genummerde labels.
Alles is zelf getekend (geen AI-beelden, geen stockbeelden); het logo is altijd het originele bestand.

spec.json (zie specs/doorsnede-*.json voor volledige voorbeelden):
{"reeks": "WAT ZIT ERIN?",                        kleine titel boven de haak
 "hook": ["PVC of", "*aluminium?*"],               1-3 regels, *...* = accentkleur (lichtgroen)
 "duur": 21.5,                                     duur zonder outro (outro komt er automatisch achter)
 "muziek": "auto",
 "objecten": {"pvc": {"schaal": 5.6, "lengte": 110, "delen": [
     {"id": "kader", "kleur": "pvc", "poly": [[x,y],...], "gaten": [[[x,y],...]], "prio": 0,
      "in": {"t": 0.2, "duur": 0.9, "van": [0, -80, 0]},          optioneel: invliegen
      "uit": {"t": 9.4, "duur": 0.8, "naar": [0, 120, 0]}}],       optioneel: wegvliegen
     "deeltjes": [{"regio": [x0,y0,x1,y1], "n": 40, "van": 3, "tot": 12}]}},   optioneel: gas of water
                 (extra: "as": "x"|"y", "richting": 1|-1 (bv. -1 = vallend water), "snelheid": factor)
 "sporen": [{"obj": "pvc", "van": 0, "tot": 10.2, "pos": [560, 1040], "yaw": [-34, -26], "pitch": [16, 20],
             "in": [0, 0], "uit": [-1100, 0]}],    in/uit: schermverschuiving bij binnenkomen/weggaan (0,0 = geen)
 "labels": [{"van": 3.3, "tot": 9.4, "obj": "pvc", "delen": ["kader"], "anker": [x, y], "nr": "01",
             "tekst": "Kunststof met 6 kamers", "sub": "lucht isoleert", "pos": [80, 700], "kant": "links"}],
 "ondertitels": [{"van": 3.3, "tot": 6.8, "tekst": "..."}],
 "kaarten": [{"van": 16.5, "tot": 21.5, "soort": "vergelijk", "kolommen": [{"titel": "PVC", "punten": ["..."]}],
              "onder": "..."},
             {"van": 12, "tot": 17, "soort": "balken", "groepen": [{"titel": "...", "eenheid": "W/m²K",
              "rijen": [{"naam": "Dubbel", "waarde": 1.0, "tekst": "1,0"}]}], "onder": "..."}]}
Kleuren: pvc, staal, dichting, glas, alu, polyamide, isolatie, afstandhouder, kit, pleister, steen, blok, spouw,
hout, schuim, mortel, coating, wit (of een [r,g,b]).
"""
import json, math, os, subprocess, sys, tempfile, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mera_media as mm  # noqa: E402
import mera_reel as mr  # noqa: E402

W, H, FPS, SS = 1080, 1920, 30, 2
BG = (14, 16, 15); WIT = (255, 255, 255); GROEN = (23, 83, 0); LG = (120, 200, 90); GRIJS = (196, 202, 198)
PANEEL = (22, 25, 23); LIJN = (52, 58, 55)
KLEUREN = {"pvc": (238, 239, 234), "staal": (138, 146, 152), "dichting": (30, 32, 31), "glas": (150, 198, 190),
           "alu": (178, 184, 188), "polyamide": (58, 61, 63), "isolatie": (120, 200, 90), "afstandhouder": (26, 27, 26),
           "kit": (74, 77, 75), "pleister": (228, 223, 212), "steen": (152, 100, 78), "blok": (172, 168, 160),
           "spouw": (216, 196, 122), "hout": (134, 92, 58), "schuim": (232, 206, 118), "mortel": (150, 148, 140),
           "coating": (120, 200, 90), "wit": (242, 242, 238)}
LICHT = np.array([-0.42, 0.66, -0.62]); LICHT = LICHT / np.linalg.norm(LICHT)
PERSP = 4200.0  # px; mild perspectief


def ease(t):
    t = max(0.0, min(1.0, t)); return 1 - (1 - t) ** 3


def smooth(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)


def mix(a, b, t):
    return tuple(int(round(x * (1 - t) + y * t)) for x, y in zip(a, b))


def kleur(k):
    return tuple(k) if isinstance(k, (list, tuple)) else KLEUREN[k]


def rot(yaw, pitch):
    a, b = math.radians(yaw), math.radians(pitch)
    ry = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    rx = np.array([[1, 0, 0], [0, math.cos(b), math.sin(b)], [0, -math.sin(b), math.cos(b)]])
    return rx @ ry


# ---------- achtergrond, logo, haak ----------

def maak_achtergrond():
    im = Image.new("RGB", (W, H), BG)
    licht = Image.new("L", (W, H), 0); d = ImageDraw.Draw(licht)
    d.ellipse([W / 2 - 620, 1040 - 560, W / 2 + 620, 1040 + 560], fill=255)
    licht = licht.filter(ImageFilter.GaussianBlur(260))
    im.paste(Image.new("RGB", (W, H), (30, 34, 32)), (0, 0), licht.point(lambda v: int(v * 0.85)))
    # fijn raster, heel subtiel (technische tekening)
    d = ImageDraw.Draw(im)
    for x in range(0, W, 60):
        d.line([(x, 640), (x, 1480)], fill=(19, 22, 20), width=1)
    for y in range(640, 1481, 60):
        d.line([(0, y), (W, y)], fill=(19, 22, 20), width=1)
    rand = Image.new("L", (W, H), 0); d2 = ImageDraw.Draw(rand)
    d2.rectangle([0, 560, W, 1560], fill=255); rand = rand.filter(ImageFilter.GaussianBlur(70))
    vol = Image.new("RGB", (W, H), BG); vol.paste(im, (0, 0), rand)
    return vol


def hook_regels(regels):
    """['PVC of', '*aluminium?*'] -> lijst van [(tekst, accent)]"""
    uit = []
    for r in regels:
        stukken, acc = [], False
        for i, s in enumerate(r.split("*")):
            if s:
                stukken.append((s, i % 2 == 1))
        uit.append(stukken)
    return uit


def teken_hook(d, im, spec, t, fonts):
    x = 84
    a = ease(t / 0.6)
    reeks = spec.get("reeks", "WAT ZIT ERIN?")
    if a > 0:
        ftr = fonts["reeks"]
        mr.draw_tracked(d, x, 318, reeks, ftr, mix(BG, LG, a) + (255,), 6)
        d.rectangle([x, 362, x + int(70 * a), 365], fill=mix(BG, LG, a))
    ft = fonts["hook"]; size = fonts["hook_size"]
    for k, stukken in enumerate(hook_regels(spec["hook"])):
        p = ease((t - 0.12 - 0.14 * k) / 0.55)
        if p <= 0:
            continue
        xx = x; y = 392 + k * size * 1.04 + (1 - p) * 50
        for tekst, acc in stukken:
            d.text((xx, y), tekst, font=ft, fill=mix(BG, LG if acc else WIT, p))
            xx += d.textlength(tekst, font=ft)


# ---------- 3D ----------

class Deel:
    def __init__(self, s):
        self.id = s["id"]; self.kleur = kleur(s.get("kleur", "pvc"))
        self.poly = np.array(s["poly"], float)
        self.gaten = [np.array(g, float) for g in s.get("gaten", [])]
        self.prio = s.get("prio", 0); self.inn = s.get("in"); self.uit = s.get("uit")
        self.z0 = s.get("z0", 0.0); self.lengte = s.get("lengte")
        self.vlak = s.get("vlak", False)  # vlak = alleen de doorsnede tekenen (bv. dunne coating)

    def offset(self, t):
        """(zichtbaar, [dx,dy,dz])"""
        o = np.zeros(3)
        if self.inn:
            if t < self.inn["t"]:
                return False, o
            p = ease((t - self.inn["t"]) / self.inn.get("duur", 0.8))
            o = o + np.array(self.inn.get("van", [0, 0, 0]), float) * (1 - p)
        if self.uit and t >= self.uit["t"]:
            p = smooth((t - self.uit["t"]) / self.uit.get("duur", 0.8))
            if p >= 1:
                return False, o
            o = o + np.array(self.uit.get("naar", [0, 0, 0]), float) * p
        return True, o


class Obj:
    def __init__(self, s):
        self.delen = [Deel(d) for d in s["delen"]]
        self.schaal = s.get("schaal", 5.0); self.lengte = s.get("lengte", 100.0)
        alle = np.vstack([d.poly for d in self.delen])
        self.centrum = np.array([(alle[:, 0].min() + alle[:, 0].max()) / 2, (alle[:, 1].min() + alle[:, 1].max()) / 2,
                                 self.lengte / 2])
        self.deeltjes = []
        rng = np.random.default_rng(7)
        for dl in s.get("deeltjes", []):
            x0, y0, x1, y1 = dl["regio"]; n = dl.get("n", 40)
            self.deeltjes.append({"x": rng.uniform(x0, x1, n), "y": rng.uniform(y0, y1, n), "r": rng.uniform(0.5, 1.0, n),
                                  "v": rng.uniform(1.5, 4.0, n) * dl.get("snelheid", 1.0) * dl.get("richting", 1),
                                  "as": dl.get("as", "y"), "regio": dl["regio"], "van": dl.get("van", 0),
                                  "tot": dl.get("tot", 999)})


def projecteer(P, R, s, pos):
    V = P @ R.T
    f = PERSP / (PERSP + V[:, 2] * s)
    x = pos[0] + V[:, 0] * s * f; y = pos[1] - V[:, 1] * s * f
    return np.stack([x, y], 1), V[:, 2]


def oriëntatie(poly):
    x, y = poly[:, 0], poly[:, 1]
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)


def tint(c, sh):
    return tuple(int(max(0, min(255, v * sh))) for v in c)


def vlakken(obj, t, R, pos, hl):
    """Alle zichtbare vlakken van een object: (diepte, prio, punten2d, kleur, gaten2d, gatkleur)"""
    s = obj.schaal; uit = []
    for dl in obj.delen:
        zicht, o = dl.offset(t)
        if not zicht:
            continue
        poly = dl.poly if oriëntatie(dl.poly) > 0 else dl.poly[::-1]
        L = dl.lengte if dl.lengte is not None else obj.lengte
        z0 = dl.z0
        n = len(poly)
        voor = np.column_stack([poly, np.full(n, z0)]) + o - obj.centrum
        achter = np.column_stack([poly, np.full(n, z0 + L)]) + o - obj.centrum
        p2v, zv = projecteer(voor, R, s, pos); p2a, za = projecteer(achter, R, s, pos)
        basis = dl.kleur
        if hl.get(dl.id, 0) > 0:
            basis = mix(basis, LG, 0.55 * hl[dl.id])
        # voorkant (doorsnede)
        nv = R @ np.array([0, 0, -1.0])
        if nv[2] < 0:
            sh = 0.50 + 0.55 * max(0, float(nv @ LICHT))
            gaten = []
            for g in dl.gaten:
                gp = np.column_stack([g, np.full(len(g), z0)]) + o - obj.centrum
                gaten.append(projecteer(gp, R, s, pos)[0])
            uit.append((float(zv.mean()), dl.prio + 0.5, p2v, tint(basis, sh), gaten, mix(tint(basis, 0.30), BG, 0.25)))
        if dl.vlak:
            continue
        na = R @ np.array([0, 0, 1.0])
        if na[2] < 0:
            sh = 0.50 + 0.55 * max(0, float(na @ LICHT))
            uit.append((float(za.mean()), dl.prio, p2a, tint(basis, sh), [], None))
        for i in range(n):
            j = (i + 1) % n
            e = poly[j] - poly[i]
            if abs(e[0]) + abs(e[1]) < 1e-9:
                continue
            nrm = np.array([e[1], -e[0], 0.0]); nrm /= np.linalg.norm(nrm)
            nw = R @ nrm
            if nw[2] >= -1e-6:
                continue
            sh = 0.46 + 0.62 * max(0, float(nw @ LICHT))
            quad = np.array([p2v[i], p2v[j], p2a[j], p2a[i]])
            uit.append((float((zv[i] + zv[j] + za[i] + za[j]) / 4), dl.prio, quad, tint(basis, sh), [], None))
    return uit


def teken_object(d, obj, t, R, pos, hl):
    vl = vlakken(obj, t, R, pos, hl)
    vl.sort(key=lambda v: (-(v[0] - v[1] * 0.6)))
    for diepte, prio, pts, kl, gaten, gk in vl:
        pp = [tuple(p) for p in (pts * SS)]
        rand = tint(kl, 0.82)
        d.polygon(pp, fill=kl, outline=rand, width=2)
        for g in gaten:
            d.polygon([tuple(p) for p in (g * SS)], fill=gk, outline=tint(kl, 0.7), width=2)


def anker_scherm(obj, anker, R, pos):
    a = np.array([[anker[0], anker[1], anker[2] if len(anker) > 2 else 0.0]]) - obj.centrum
    return projecteer(a, R, obj.schaal, pos)[0][0]


# ---------- labels, ondertitels, kaarten ----------

def teken_label(d, lb, a, ank, fonts):
    x, y = lb["pos"]; links = lb.get("kant", "rechts") == "links"
    nr, tekst, sub = lb.get("nr", ""), lb["tekst"], lb.get("sub", "")
    fn, ft, fs = fonts["nr"], fonts["label"], fonts["sub"]
    tw = max(d.textlength(tekst, font=ft), d.textlength(sub, font=fs) if sub else 0)
    chip_w = 58
    breedte = chip_w + 16 + tw
    x0 = x if links else x
    # paneel voor leesbaarheid
    hgt = 52 + (36 if sub else 0)
    pa = 0.78 * a
    d.rounded_rectangle([x0 - 12, y - 10, x0 + breedte + 14, y + hgt], radius=10,
                        fill=mix(BG, PANEEL, pa) if pa > 0 else None)
    d.rounded_rectangle([x0, y, x0 + chip_w, y + 42], radius=8, fill=mix(BG, GROEN, a))
    nw = d.textlength(nr, font=fn)
    d.text((x0 + (chip_w - nw) / 2, y + 6), nr, font=fn, fill=mix(GROEN, WIT, a))
    d.text((x0 + chip_w + 16, y + 3), tekst, font=ft, fill=mix(BG, WIT, a))
    if sub:
        d.text((x0 + chip_w + 16, y + 48), sub, font=fs, fill=mix(BG, GRIJS, a))
    # leidlijn naar het anker
    if ank is not None:
        sx = x0 + breedte + 14 if ank[0] > x0 + breedte / 2 else x0 - 12
        sy = y + 21
        q = ease(a * 1.4 - 0.2)
        ex = sx + (ank[0] - sx) * q; ey = sy + (ank[1] - sy) * q
        d.line([(sx, sy), (ex, ey)], fill=mix(BG, LG, a), width=3)
        if q > 0.95:
            r = 7
            d.ellipse([ank[0] - r, ank[1] - r, ank[0] + r, ank[1] + r], fill=LG, outline=BG, width=2)


def teken_ondertitel(d, tekst, a, fonts):
    ft = fonts["onder"]; x = 84; y0 = 1500
    regels = mm.wrap(d, tekst, ft, W - 2 * x - 40)[:3]
    for k, r in enumerate(regels):
        d.text((x, y0 + k * 54 + (1 - a) * 16), r, font=ft, fill=mix(BG, WIT, a))
    d.rectangle([x - 26, y0 + 6, x - 21, y0 + 6 + 54 * len(regels) - 18], fill=mix(BG, LG, a))


def teken_kaart(d, k, a, t, fonts):
    x0, x1, y0 = 84, W - 84, k.get("y", 760)
    if k["soort"] == "vergelijk":
        kol = k["kolommen"]; n = len(kol); gap = 30
        bw = (x1 - x0 - gap * (n - 1)) / n
        for i, c in enumerate(kol):
            p = ease((t - k["van"] - 0.15 * i) / 0.6)
            if p <= 0:
                continue
            bx = x0 + i * (bw + gap); by = y0 + (1 - p) * 60
            bh = 170 + 104 * len(c["punten"])
            d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=18, fill=mix(BG, PANEEL, p * a),
                                outline=mix(BG, LIJN, p * a), width=2)
            d.rectangle([bx + 34, by + 40, bx + 34 + 50, by + 44], fill=mix(BG, LG, p * a))
            d.text((bx + 34, by + 62), c["titel"], font=fonts["kaarttitel"], fill=mix(BG, WIT, p * a))
            for j, pt in enumerate(c["punten"]):
                q = ease((t - k["van"] - 0.4 - 0.15 * i - 0.12 * j) / 0.5) * a
                if q <= 0:
                    continue
                yy = by + 168 + j * 104
                d.ellipse([bx + 36, yy + 16, bx + 52, yy + 32], fill=mix(BG, LG, q))
                for m, r in enumerate(mm.wrap(d, pt, fonts["kaartpunt"], bw - 84)[:2]):
                    d.text((bx + 66, yy + m * 40), r, font=fonts["kaartpunt"], fill=mix(BG, WIT, q))
        ytxt = y0 + 170 + 104 * max(len(c["punten"]) for c in kol) + 70
    else:  # balken
        yy = y0
        for gi, g in enumerate(k["groepen"]):
            p = ease((t - k["van"] - 0.25 * gi) / 0.6) * a
            if p <= 0:
                yy += 120 + 110 * len(g["rijen"]); continue
            d.text((x0, yy), g["titel"], font=fonts["kaarttitel2"], fill=mix(BG, WIT, p))
            if g.get("uitleg"):
                d.text((x0, yy + 52), g["uitleg"], font=fonts["sub"], fill=mix(BG, GRIJS, p))
            mx = max(r["waarde"] for r in g["rijen"]) * 1.08
            for j, r in enumerate(g["rijen"]):
                q = ease((t - k["van"] - 0.25 * gi - 0.3 - 0.15 * j) / 0.9)
                by = yy + 110 + j * 104
                d.text((x0, by + 6), r["naam"], font=fonts["kaartpunt"], fill=mix(BG, GRIJS, p))
                bx = x0 + 250; bwmax = x1 - bx - 170
                d.rounded_rectangle([bx, by, bx + bwmax, by + 52], radius=10, fill=mix(BG, PANEEL, p))
                bl = max(8, bwmax * (r["waarde"] / mx) * q)
                d.rounded_rectangle([bx, by, bx + bl, by + 52], radius=10, fill=mix(BG, LG if r.get("accent") else
                                                                                       (150, 158, 154), p))
                txt = r["tekst"] + (" " + g["eenheid"] if g.get("eenheid") else "")
                d.text((bx + bl + 18, by + 6), txt, font=fonts["kaartpunt"], fill=mix(BG, WIT, p * q))
            yy += 120 + 110 * len(g["rijen"]) + 40
        ytxt = yy + 10
    if k.get("onder"):
        q = ease((t - k["van"] - 1.0) / 0.6) * a
        if q > 0:
            for m, r in enumerate(mm.wrap(d, k["onder"], fonts["kaartonder"], x1 - x0)[:3]):
                d.text((x0, ytxt + m * 50), r, font=fonts["kaartonder"], fill=mix(BG, GRIJS, q))


def venster(item, t, inn=0.35, uit=0.35):
    """0..1 zichtbaarheid van een tijdvenster met in- en uitfaden"""
    if t < item["van"] or t > item["tot"]:
        return 0.0
    return min(ease((t - item["van"]) / inn), smooth((item["tot"] - t) / uit))


# ---------- frame ----------

class Video:
    def __init__(self, spec):
        self.spec = spec
        self.obj = {k: Obj(v) for k, v in spec["objecten"].items()}
        self.bg = maak_achtergrond()
        self.bg_ss = self.bg.resize((W * SS, H * SS), Image.BILINEAR)
        self.logo = mm.logo(360)
        hs = spec.get("hook_grootte", 84)
        self.fonts = {"reeks": mm.f(30, 700), "hook": mm.f(hs, 850), "hook_size": hs, "nr": mm.f(26, 800),
                      "label": mm.f(31, 700), "sub": mm.f(24, 500), "onder": mm.f(40, 600),
                      "kaarttitel": mm.f(52, 800), "kaarttitel2": mm.f(40, 750), "kaartpunt": mm.f(35, 600),
                      "kaartonder": mm.f(38, 600), "tekstje": mm.f(24, 700),
                      "tekstje_groot": mm.f(34, 800)}
        sch = Image.new("L", (900, 220), 0); ImageDraw.Draw(sch).ellipse([60, 60, 840, 160], fill=150)
        self.schaduw = sch.filter(ImageFilter.GaussianBlur(40))

    def spoor_status(self, sp, t):
        """positie, R, zichtbaar"""
        if t < sp["van"] - 1.0 or t > sp["tot"] + 1.0:
            return None
        dur = sp["tot"] - sp["van"]
        u = smooth((t - sp["van"]) / max(0.01, dur))
        yaw = sp["yaw"][0] + (sp["yaw"][1] - sp["yaw"][0]) * u
        pitch = sp["pitch"][0] + (sp["pitch"][1] - sp["pitch"][0]) * u
        pos = np.array(sp["pos"], float)
        inn = np.array(sp.get("in", [0, 0]), float); uitv = np.array(sp.get("uit", [0, 0]), float)
        tin, tuit = sp.get("in_duur", 0.9), sp.get("uit_duur", 0.8)
        if np.any(inn):
            if t < sp["van"]:
                return None
            pos = pos + inn * (1 - ease((t - sp["van"]) / tin))
        elif t < sp["van"]:
            return None
        zf = 1.0
        if np.any(uitv) or "uit_zoom" in sp:
            if t > sp["tot"]:
                return None
            q = smooth((t - (sp["tot"] - tuit)) / tuit)
            pos = pos + uitv * q
            zf = 1 + (sp.get("uit_zoom", 1.0) - 1) * q
        elif t > sp["tot"]:
            return None
        if "zoom" in sp:
            z = sp["zoom"][0] + (sp["zoom"][1] - sp["zoom"][0]) * u
        else:
            z = 1.0
        return pos, rot(yaw, pitch), z * zf

    def frame(self, t):
        spec = self.spec
        im = self.bg_ss.copy(); d = ImageDraw.Draw(im)
        # highlights
        hl = {}
        for lb in spec.get("labels", []):
            # kort oplichten als het label verschijnt, daarna terug naar de eigen kleur
            a = venster(lb, t, 0.45, 0.35) * (1 - smooth((t - lb["van"] - lb.get("licht", 1.8)) / 0.7))
            for did in lb.get("delen", []):
                hl[did] = max(hl.get(did, 0), a)
        actief = {}; actief_zoom = {}
        for sp in spec.get("sporen", []):
            st = self.spoor_status(sp, t)
            if st is None:
                continue
            pos, R, z = st
            o = self.obj[sp["obj"]]
            schaal0 = o.schaal; o.schaal = schaal0 * z
            # zachte schaduw onder het object
            sch = self.schaduw.resize((int(900 * SS * z * sp.get("schaduw", 1.0)), int(220 * SS * z)))
            im.paste(Image.new("RGB", sch.size, (6, 7, 6)),
                     (int(pos[0] * SS - sch.size[0] / 2), int((pos[1] + sp.get("schaduw_y", 380) * z) * SS - sch.size[1] / 2)),
                     sch.point(lambda v: int(v * 0.6)))
            d = ImageDraw.Draw(im)
            teken_object(d, o, t, R, pos, hl)
            # deeltjes (bv. edelgas)
            for dl in o.deeltjes:
                a = venster({"van": dl["van"], "tot": dl["tot"]}, t, 0.6, 0.4)
                if a <= 0:
                    continue
                x0, y0, x1, y1 = dl["regio"]
                if dl["as"] == "x":
                    xs = x0 + ((dl["x"] - x0 + dl["v"] * t) % (x1 - x0)); ys = dl["y"]
                else:
                    xs = dl["x"]; ys = y0 + ((dl["y"] - y0 + dl["v"] * t) % (y1 - y0))
                P = np.column_stack([xs, ys, np.full(len(ys), -0.3)]) - o.centrum
                p2, _ = projecteer(P, R, o.schaal, pos)
                for (px, py), r in zip(p2, dl["r"]):
                    rr = (2.2 + 2.6 * r) * SS * z
                    d.ellipse([px * SS - rr, py * SS - rr, px * SS + rr, py * SS + rr], fill=mix(BG, (186, 226, 236), a * 0.9))
            actief[sp["obj"]] = (pos, R); actief_zoom[sp["obj"]] = z
            o.schaal = schaal0
        frame = im.reduce(SS)
        d = ImageDraw.Draw(frame)
        frame.paste(self.logo, (84, 120), self.logo)
        d = ImageDraw.Draw(frame)
        teken_hook(d, frame, spec, t, self.fonts)
        for lb in spec.get("labels", []):
            a = venster(lb, t, 0.45, 0.35)
            if a <= 0:
                continue
            ank = None
            if lb.get("obj") in actief and "anker" in lb:
                pos, R = actief[lb["obj"]]
                o = self.obj[lb["obj"]]; sch0 = o.schaal; o.schaal = sch0 * actief_zoom.get(lb["obj"], 1.0)
                ank = anker_scherm(o, lb["anker"], R, pos); o.schaal = sch0
            teken_label(d, lb, a, ank, self.fonts)
        for tj in spec.get("tekstjes", []):
            a = venster(tj, t, 0.4, 0.35)
            if a > 0 and tj.get("obj") in actief:
                pos, R = actief[tj["obj"]]
                o = self.obj[tj["obj"]]; sch0 = o.schaal; o.schaal = sch0 * actief_zoom.get(tj["obj"], 1.0)
                pt = anker_scherm(o, tj["anker"], R, pos); o.schaal = sch0
                ft = self.fonts["tekstje"] if not tj.get("groot") else self.fonts["tekstje_groot"]
                tw = mr.tracked_w(d, tj["tekst"], ft, 5)
                mr.draw_tracked(d, pt[0] - tw / 2, pt[1] - (64 if tj.get("groot") else 20), tj["tekst"], ft,
                                mix(BG, LG if tj.get("groot") else GRIJS, a) + (255,), 5)
        for ot in spec.get("ondertitels", []):
            a = venster(ot, t, 0.35, 0.3)
            if a > 0:
                teken_ondertitel(d, ot["tekst"], a, self.fonts)
        for k in spec.get("kaarten", []):
            a = venster(k, t, 0.4, 0.4)
            if a > 0:
                teken_kaart(d, k, a, t, self.fonts)
        # zachte inval vanuit zwart in de eerste frames (haak staat er meteen)
        return frame


def render(spec, uit):
    v = Video(spec)
    tmp = tempfile.mkdtemp(prefix="doorsnede-")
    duur = spec["duur"]; n = int(round(duur * FPS))
    hoofd = os.path.join(tmp, "hoofd.mp4"); hoofd_tmp = os.path.join(tmp, "hoofd.tmp.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-vf", f"fade=t=out:st={duur - 0.35:.3f}:d=0.35", *mr.ENC, hoofd_tmp],
                         stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(v.frame(i / FPS).tobytes())
    p.stdin.close(); p.wait()
    if p.returncode:
        raise SystemExit("ffmpeg mislukt (hoofd)")
    os.replace(hoofd_tmp, hoofd)
    outro = os.path.join(tmp, "outro.mp4"); outro_tmp = os.path.join(tmp, "outro.tmp.mp4")
    mr.outro_mp4(outro_tmp); os.replace(outro_tmp, outro)
    lijst = os.path.join(tmp, "lijst.txt")
    with open(lijst, "w") as fh:
        fh.write(f"file '{hoofd}'\nfile '{outro}'\n")
    stil = os.path.join(tmp, "stil.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lijst, "-c", "copy", stil],
                   check=True)
    uit_tmp = uit + ".tmp.mp4"
    mr.muziek(stil, uit_tmp, spec.get("muziek", "auto"))
    os.replace(uit_tmp, uit)
    shutil.rmtree(tmp, ignore_errors=True)


def controle(spec, uit, tijden):
    v = Video(spec)
    beelden = [v.frame(t) for t in tijden]
    k = len(beelden); sw = 540
    sheet = Image.new("RGB", (sw * k + 10 * (k - 1), int(H * sw / W)), (255, 255, 255))
    for i, b in enumerate(beelden):
        sheet.paste(b.resize((sw, int(H * sw / W)), Image.LANCZOS), (i * (sw + 10), 0))
    sheet.save(uit, quality=90)


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    if len(sys.argv) > 3:
        tijden = [float(x) for x in sys.argv[3].split(",")]
        if len(tijden) == 1:
            Video(spec).frame(tijden[0]).save(sys.argv[2], quality=92)
        else:
            controle(spec, sys.argv[2], tijden)
    else:
        render(spec, sys.argv[2])
    print(sys.argv[2])
