"""Mera – reeks "Wat klanten zeggen": video (1080x1920) en carrousel (1080x1350) met echte Google-reviews.

  python3 tools/mera_reviews.py reel spec.json uit.mp4              video met outro en Mera-muziek
  python3 tools/mera_reviews.py controle spec.json controle.jpg 2,6,10   losse controlebeelden van de video
  python3 tools/mera_reviews.py carrousel spec.json uit-prefix       beelden uit-prefix-1.jpg, -2.jpg, ...
  python3 tools/mera_reviews.py story spec.json uit.jpg              story (1080x1920) met één review: spec["story"]

Alleen echte reviews, letterlijk overgenomen (inkorten mag met …), met voornaam en eerste letter van de familienaam.
Geen foto's van reviewers, geen adressen, geen prijzen. Logo altijd het originele bestand.

spec.json:
{"reeks": "WAT KLANTEN ZEGGEN",
 "hook": ["48 reviews.", "*Allemaal 5 sterren.*"],
 "score": "5,0", "aantal": 48,
 "reviews": [{"naam": "Karouma S.", "tekst": "..."}],          video: 3 tot 5 reviews
 "carrousel": [{"naam": "Pieter D.", "tekst": "..."}],          carrousel: 3 tot 6 reviews
 "slot": ["Bedankt aan al onze klanten.", "Ook uw ramen en deuren in goede handen?"],
 "story": {"naam": "Salah B.", "tekst": "...", "label": "NIEUWE REVIEW"},   story: één review
 "muziek": "auto"}
"""
import json, math, os, subprocess, sys, tempfile, shutil
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mera_media as mm  # noqa: E402
import mera_reel as mr  # noqa: E402

FPS = 30
BG = (14, 16, 15); WIT = (255, 255, 255); LG = (120, 200, 90); GRIJS = (196, 202, 198)
PANEEL = (22, 25, 23); LIJN = (52, 58, 55)


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def ster_beeld(r, kleur=LG):
    """Ster als RGBA-beeld met zachte randen (4x getekend en verkleind)."""
    s = 4; R = r * s
    im = Image.new("RGBA", (2 * R + 4, 2 * R + 4), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    pts = []
    for k in range(10):
        hoek = -math.pi / 2 + k * math.pi / 5
        rr = R if k % 2 == 0 else R * 0.46
        pts.append((R + 2 + rr * math.cos(hoek), R + 2 + rr * math.sin(hoek)))
    d.polygon(pts, fill=kleur + (255,))
    return im.resize(((2 * R + 4) // s, (2 * R + 4) // s), Image.LANCZOS)


def plak(im, laag, xy, alpha):
    if alpha <= 0:
        return
    if alpha < 1:
        laag = laag.copy(); laag.putalpha(laag.getchannel("A").point(lambda v: int(v * alpha)))
    im.alpha_composite(laag, (int(xy[0]), int(xy[1])))


def achtergrond(W, H, cy):
    im = Image.new("RGB", (W, H), BG)
    licht = Image.new("L", (W, H), 0); d = ImageDraw.Draw(licht)
    d.ellipse([W / 2 - 640, cy - 560, W / 2 + 640, cy + 560], fill=255)
    licht = licht.filter(ImageFilter.GaussianBlur(260))
    im.paste(Image.new("RGB", (W, H), (30, 34, 32)), (0, 0), licht.point(lambda v: int(v * 0.8)))
    return im.convert("RGBA")


def hook_regels(regels):
    uit = []
    for r in regels:
        uit.append([(s, i % 2 == 1) for i, s in enumerate(r.split("*")) if s])
    return uit


def citaat_laag(W, review, maxw, size, sterren):
    """Reviewkaart als RGBA-laag: aanhalingsteken, tekst, sterren, naam."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    ft = mm.f(size, 600)
    regels = mm.wrap(tmp, review["tekst"], ft, maxw)
    lh = int(size * 1.32)
    h = 170 + len(regels) * lh + 60 + 70 + 60
    laag = Image.new("RGBA", (W, h), (0, 0, 0, 0)); d = ImageDraw.Draw(laag)
    d.text((0, -40), "“", font=mm.f(240, 800), fill=LG + (255,))
    y = 170
    for r in regels:
        d.text((0, y), r, font=ft, fill=WIT + (255,)); y += lh
    y += 50
    d.rectangle([0, y, 70, y + 3], fill=LG + (255,))
    y += 34
    x = 0
    for _ in range(5):
        laag.alpha_composite(sterren, (x, y)); x += sterren.width + 8
    d.text((x + 18, y + 2), review["naam"], font=mm.f(38, 700), fill=WIT + (255,))
    d.text((x + 18 + d.textlength(review["naam"], font=mm.f(38, 700)) + 16, y + 6), "· Google-review",
           font=mm.f(32, 500), fill=GRIJS + (255,))
    return laag


# ---------- video ----------

class Video:
    W, H = 1080, 1920

    def __init__(self, spec):
        self.s = spec
        self.bg = achtergrond(self.W, self.H, 1060)
        self.logo = mm.logo(360)
        self.ster_groot = ster_beeld(46); self.ster_klein = ster_beeld(20)
        self.hook = hook_regels(spec["hook"]); self.hook_size = spec.get("hook_grootte", 92)
        self.reviews = spec["reviews"]
        self.kaarten = [citaat_laag(self.W - 168, r, self.W - 168, spec.get("citaat_grootte", 56), self.ster_klein)
                        for r in self.reviews]
        self.t_intro = 3.6; self.t_kaart = spec.get("kaart_duur", 3.8); self.t_slot = 2.8
        self.duur = self.t_intro + len(self.reviews) * self.t_kaart + self.t_slot

    def frame(self, t):
        W, H = self.W, self.H
        im = self.bg.copy(); d = ImageDraw.Draw(im)
        im.alpha_composite(self.logo, (84, 120))
        # reekslabel en haak (blijven staan)
        a = ease(t / 0.6)
        if a > 0:
            mr.draw_tracked(d, 84, 318, self.s.get("reeks", "WAT KLANTEN ZEGGEN"), mm.f(30, 700),
                            mix(BG, LG, a) + (255,), 6)
            d.rectangle([84, 362, 84 + int(70 * a), 365], fill=mix(BG, LG, a))
        ft = mm.f(self.hook_size, 800)
        for k, stukken in enumerate(self.hook):
            p = ease((t - 0.12 - 0.14 * k) / 0.55)
            if p <= 0:
                continue
            xx = 84; y = 392 + k * self.hook_size * 1.06 + (1 - p) * 50
            for tekst, acc in stukken:
                d.text((xx, y), tekst, font=ft, fill=mix(BG, LG if acc else WIT, p))
                xx += d.textlength(tekst, font=ft)
        midden = 1080
        # 1. score
        if t < self.t_intro + 0.4:
            uit = 1 - ease((t - self.t_intro + 0.2) / 0.5)
            p = ease((t - 0.5) / 0.7) * uit
            if p > 0:
                fs = mm.f(300, 800); sc = self.s.get("score", "5,0")
                w = d.textlength(sc, font=fs)
                d.text(((W - w) / 2, midden - 330 + (1 - p) * 40), sc, font=fs, fill=mix(BG, WIT, p))
            sw = self.ster_groot.width; tot = 5 * sw + 4 * 18; x0 = (W - tot) / 2
            for k in range(5):
                q = ease((t - 0.9 - 0.14 * k) / 0.4) * uit
                plak(im, self.ster_groot, (x0 + k * (sw + 18), midden + 20 + (1 - q) * 30), q)
            r = ease((t - 1.8) / 0.6) * uit
            if r > 0:
                tx = f"{self.s.get('aantal', '')} reviews op Google".strip(); fs2 = mm.f(40, 600)
                w = d.textlength(tx, font=fs2)
                d.text(((W - w) / 2, midden + 150), tx, font=fs2, fill=mix(BG, GRIJS, r))
        # 2. reviews
        for i, kaart in enumerate(self.kaarten):
            t0 = self.t_intro + i * self.t_kaart; t1 = t0 + self.t_kaart
            if t0 - 0.1 <= t <= t1 + 0.1:
                p = ease((t - t0) / 0.6) * (1 - ease((t - (t1 - 0.45)) / 0.45))
                y = midden - kaart.height / 2 + 40 + (1 - ease((t - t0) / 0.6)) * 60
                plak(im, kaart, (84, y), p)
        # voortgang
        n = len(self.kaarten)
        if self.t_intro - 0.3 < t < self.t_intro + n * self.t_kaart:
            for i in range(n):
                actief = self.t_intro + i * self.t_kaart <= t < self.t_intro + (i + 1) * self.t_kaart
                x = W / 2 - (n - 1) * 22 + i * 44
                d.ellipse([x - 7, 1648 - 7, x + 7, 1648 + 7], fill=LG if actief else LIJN)
        # 3. slot
        ts = self.t_intro + n * self.t_kaart
        if t >= ts:
            regels = self.s.get("slot", ["Bedankt aan al onze klanten."])
            for k, r in enumerate(regels):
                p = ease((t - ts - 0.15 * k) / 0.6)
                fs = mm.f(64 if k == 0 else 42, 800 if k == 0 else 500)
                lijnen = mm.wrap(d, r, fs, W - 168)
                y0 = midden - 120 + k * 170
                for j, l in enumerate(lijnen):
                    d.text((84, y0 + j * fs.size * 1.2 + (1 - p) * 40), l, font=fs, fill=mix(BG, WIT if k == 0 else GRIJS, p))
        return im.convert("RGB")


def reel(spec, uit):
    v = Video(spec)
    tmp = tempfile.mkdtemp(prefix="reviews-")
    n = int(round(v.duur * FPS))
    hoofd = os.path.join(tmp, "hoofd.mp4"); hoofd_tmp = os.path.join(tmp, "hoofd.tmp.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                          f"{v.W}x{v.H}", "-r", str(FPS), "-i", "-", "-vf", f"fade=t=out:st={v.duur - 0.35:.3f}:d=0.35",
                          *mr.ENC, hoofd_tmp], stdin=subprocess.PIPE)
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
    sw = 540; sh = int(v.H * sw / v.W)
    sheet = Image.new("RGB", (sw * len(beelden) + 10 * (len(beelden) - 1), sh), (255, 255, 255))
    for i, b in enumerate(beelden):
        sheet.paste(b.resize((sw, sh), Image.LANCZOS), (i * (sw + 10), 0))
    sheet.save(uit, quality=90)


# ---------- carrousel ----------

def carrousel(spec, prefix):
    W, H = 1080, 1350
    reeks = spec.get("reeks", "WAT KLANTEN ZEGGEN")
    items = spec["carrousel"]; n = len(items) + 2
    lg = mm.logo(330); ster_g = ster_beeld(42); ster_k = ster_beeld(19)
    paden = []

    def basis(nr):
        im = achtergrond(W, H, 700); d = ImageDraw.Draw(im)
        im.alpha_composite(lg, (84, 90))
        lab = f"{reeks}  ·  {nr}/{n}"
        mr.draw_tracked(d, 84, 270, lab, mm.f(28, 700), LG + (255,), 6)
        d.rectangle([84, 312, 154, 315], fill=LG)
        return im, d

    # 1. cover
    im, d = basis(1)
    ft = mm.f(84, 800)
    y = 370
    for stukken in hook_regels(spec.get("carrousel_titel", ["Wat onze klanten", "*zeggen.*"])):
        x = 84
        for tekst, acc in stukken:
            d.text((x, y), tekst, font=ft, fill=LG if acc else WIT); x += d.textlength(tekst, font=ft)
        y += 92
    fs = mm.f(250, 800); sc = spec.get("score", "5,0")
    d.text((84, y + 40), sc, font=fs, fill=WIT)
    x = 84 + d.textlength(sc, font=fs) + 40; ys = y + 150
    for k in range(5):
        im.alpha_composite(ster_g, (int(x + k * (ster_g.width + 12)), int(ys)))
    d.text((x, ys + 110), f"{spec.get('aantal', '')} reviews op Google".strip(), font=mm.f(40, 600), fill=GRIJS)
    d.text((84, 1090), "Swipe en lees mee  →", font=mm.f(34, 600), fill=GRIJS)
    mm.voet(d, W, 1170)
    paden.append(im)

    # 2..n-1 reviews
    for i, r in enumerate(items):
        im, d = basis(i + 2)
        kaart = citaat_laag(W - 168, r, W - 168, spec.get("carrousel_grootte", 58), ster_k)
        ruimte_top, ruimte_bod = 360, 1130
        y = ruimte_top + max(0, (ruimte_bod - ruimte_top - kaart.height) / 2)
        im.alpha_composite(kaart, (84, int(y)))
        mm.voet(d, W, 1170)
        paden.append(im)

    # slot
    im, d = basis(n)
    regels = spec.get("carrousel_slot", ["Ook uw ramen en deuren", "*in goede handen?*"])
    size = 86
    while size > 56 and any(sum(d.textlength(t_, font=mm.f(size, 800)) for t_, _ in st) > W - 168
                            for st in hook_regels(regels)):
        size -= 2
    ft = mm.f(size, 800); y = 420
    for stukken in hook_regels(regels):
        x = 84
        for tekst, acc in stukken:
            d.text((x, y), tekst, font=ft, fill=LG if acc else WIT); x += d.textlength(tekst, font=ft)
        y += int(size * 1.14)
    y += 50
    for l in mm.wrap(d, "Vraag uw gratis opmeting aan. Wij komen persoonlijk bij u langs voor advies op maat.",
                     mm.f(44, 500), W - 168):
        d.text((84, y), l, font=mm.f(44, 500), fill=GRIJS); y += 60
    y += 50
    d.rounded_rectangle([84, y, 84 + 520, y + 110], radius=55, fill=(23, 83, 0))
    t = "mera-rd.be"; fb = mm.f(46, 700)
    d.text((84 + (520 - d.textlength(t, font=fb)) / 2, y + 28), t, font=fb, fill=WIT)
    mm.voet(d, W, 1170)
    paden.append(im)

    uit = []
    for k, im in enumerate(paden, 1):
        p = f"{prefix}-{k}.jpg"; im.convert("RGB").save(p, quality=92); uit.append(p)
    print("\n".join(uit))


# ---------- story ----------

def story(spec, uit):
    W, H = 1080, 1920
    r = spec["story"]
    im = achtergrond(W, H, 1000); d = ImageDraw.Draw(im)
    im.alpha_composite(mm.logo(360), (84, 120))
    mr.draw_tracked(d, 84, 318, r.get("label", "NIEUWE REVIEW"), mm.f(30, 700), LG + (255,), 6)
    d.rectangle([84, 362, 154, 365], fill=LG)
    ster = ster_beeld(40); x = 84
    for _ in range(5):
        im.alpha_composite(ster, (x, 400)); x += ster.width + 14
    d.text((x + 16, 404), "op Google", font=mm.f(44, 600), fill=GRIJS)
    kaart = citaat_laag(W - 168, r, W - 168, spec.get("story_grootte", 62), ster_beeld(20))
    boven, onder = 520, 1420
    y = boven + max(0, (onder - boven - kaart.height) / 2)
    im.alpha_composite(kaart, (84, int(y)))
    d.line([(84, 1470), (W - 84, 1470)], fill=LIJN, width=2)
    d.text((84, 1500), "Dank u wel voor uw vertrouwen!", font=mm.f(44, 700), fill=WIT)
    d.text((84, 1566), "Gratis opmeting aan huis", font=mm.f(36, 600), fill=GRIJS)
    t = "mera-rd.be"; ft = mm.f(36, 700)
    d.text((W - 84 - d.textlength(t, font=ft), 1566), t, font=ft, fill=LG)
    im.convert("RGB").save(uit, quality=92)
    print(uit)


if __name__ == "__main__":
    cmd, specpad, uit = sys.argv[1], sys.argv[2], sys.argv[3]
    spec = json.load(open(specpad, encoding="utf-8"))
    if cmd == "reel":
        reel(spec, uit)
    elif cmd == "controle":
        controle(spec, uit, [float(x) for x in sys.argv[4].split(",")])
    elif cmd == "carrousel":
        carrousel(spec, uit)
    elif cmd == "story":
        story(spec, uit)
    else:
        raise SystemExit(__doc__)
