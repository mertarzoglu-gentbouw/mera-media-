#!/usr/bin/env python3
"""Mera huisstijl: post-afbeelding (1080x1350) en marketingreel (1080x1920) uit één spec.

Gebruik:
  python3 tools/mera_media.py beeld spec.json uit.jpg
  python3 tools/mera_media.py reel  spec.json uit.mp4
  python3 tools/mera_media.py foto  spec.json uit.jpg     echte foto (1080x1350) met het originele logo

Logo: altijd het originele bestand, nooit nagetekend of vervormd:
  logo-wit-hd.png op een donkere achtergrond, logo-hd.png op een lichte achtergrond.

spec.json:
  {"titel": "NOG 1 WEEK",                       # 1-3 woorden, hoofdletters
   "kern": "Black Friday-korting op ramen en deuren",
   "sub": "PVC en aluminium, op maat",          # optioneel
   "extra_klein": "Tot en met",                 # optioneel
   "extra_groot": "zaterdag 5 december"}        # optioneel

spec.json voor foto:
  {"foto": "pad/naar/foto.jpg",                 # echte werf- of realisatiefoto
   "focus": 0.5,                                # optioneel: 0 links ... 1 rechts
   "titel": "Strak afgewerkt",                  # optioneel, max. 4 woorden
   "sub": "Aluminium schuifraam, Gent",         # optioneel
   "formaat": "story"}                          # optioneel: 1080x1920 voor een story
"""
import json, os, subprocess, sys, glob
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGO = os.path.join(ROOT, "logo-wit-hd.png")      # origineel logo, versie voor donkere achtergrond
LOGO_LICHT = os.path.join(ROOT, "logo-hd.png")   # origineel logo, versie voor lichte achtergrond
BG = (14, 16, 15); WIT = (255, 255, 255); GROEN = (23, 83, 0); LICHTGROEN = (120, 200, 90)
GRIJS = (200, 206, 202); LIJN = (50, 56, 53); RAAM = (38, 44, 41); SUBGROEN = (214, 232, 206)


def font_pad():
    for p in ["/usr/share/fonts/truetype/google-fonts/ofl/montserrat/Montserrat[wght].ttf"] + \
             glob.glob("/usr/share/fonts/**/Montserrat*wght*.ttf", recursive=True):
        if os.path.exists(p) and "Italic" not in p:
            return p
    out = subprocess.run(["fc-list", ":family=Montserrat", "file"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        p = line.split(":")[0]
        if "Italic" not in p:
            return p
    raise SystemExit("Montserrat niet gevonden")


FONT = font_pad()


def f(size, w):
    ft = ImageFont.truetype(FONT, size)
    try:
        ft.set_variation_by_axes([w])
    except Exception:
        pass
    return ft


def wrap(d, tekst, font, maxw):
    woorden, regels, huidig = tekst.split(), [], ""
    for w in woorden:
        test = (huidig + " " + w).strip()
        if d.textlength(test, font=font) <= maxw:
            huidig = test
        else:
            if huidig:
                regels.append(huidig)
            huidig = w
    if huidig:
        regels.append(huidig)
    return regels


def titel_font(d, titel, maxw, maxh, start=190, minimum=90):
    size = start
    while size >= minimum:
        ft = f(size, 900)
        regels = wrap(d, titel, ft, maxw)
        if len(regels) <= 3 and all(d.textlength(r, font=ft) <= maxw for r in regels) and len(regels) * size * 1.0 <= maxh:
            return ft, regels, size
        size -= 6
    ft = f(minimum, 900)
    return ft, wrap(d, titel, ft, maxw), minimum


def logo(breedte, licht=False):
    lg = Image.open(LOGO_LICHT if licht else LOGO).convert("RGBA")
    r = breedte / lg.size[0]
    return lg.resize((breedte, int(lg.size[1] * r)), Image.LANCZOS)


def raam(d, x0, y0, x1, y1, kleur=RAAM, frac=1.0):
    """Sober raamkader; frac < 1 tekent het gedeeltelijk (animatie)."""
    w = max(2, int(22))
    if frac <= 0:
        return
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    totaal = 2 * ((x1 - x0) + (y1 - y0)); te_tekenen = totaal * min(frac, 1)
    for a, b in zip(pts, pts[1:]):
        l = abs(b[0] - a[0]) + abs(b[1] - a[1])
        if te_tekenen <= 0:
            break
        t = min(1, te_tekenen / l)
        d.line([a, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)], fill=kleur, width=w)
        te_tekenen -= l
    if frac >= 1:
        mx = (x0 + x1) // 2
        d.rectangle([x0 + 40, y0 + 40, x1 - 40, y1 - 40], outline=(30, 35, 33), width=8)
        d.line([(mx, y0 + 40), (mx, y1 - 40)], fill=(30, 35, 33), width=8)


def voet(d, W, y, x=80):
    d.line([(x, y), (W - x, y)], fill=LIJN, width=2)
    d.text((x, y + 30), "Gratis opmeting aan huis", font=f(32, 600), fill=WIT)
    t = "mera-rd.be"; ft = f(32, 700)
    d.text((W - x - d.textlength(t, font=ft), y + 30), t, font=ft, fill=LICHTGROEN)
    d.text((x, y + 82), "Eigen plaatsingsteam · 10 jaar garantie op plaatsing", font=f(26, 500), fill=GRIJS)


def beeld(spec, uit):
    W, H, x = 1080, 1350, 80
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    raam(d, 600, 170, 1000, 820)
    lg = logo(380); im.paste(lg, (x - 4, 80), lg); d = ImageDraw.Draw(im)
    voet_y = 1170
    # extra blok (onderaan, boven de voet)
    extra_h = (50 if spec.get("extra_klein") else 0) + 72 if spec.get("extra_groot") else 0
    extra_top = voet_y - 45 - extra_h
    # groene balk boven het extra blok
    kern = wrap(d, spec["kern"], f(46, 700), W - 2 * x)[:2]
    band = 60 + 56 * len(kern) + (44 if spec.get("sub") else 0)
    band_top = (extra_top - 50 if extra_h else voet_y - 60) - band
    # titel boven de balk, tussen logo en balk
    beschikbaar = band_top - 25 - 250
    ft, regels, size = titel_font(d, spec["titel"].upper(), W - 2 * x, beschikbaar)
    ytop = band_top - 25 - len(regels) * size * 0.98
    for i, r in enumerate(regels):
        d.text((x, ytop + i * size * 0.98), r, font=ft, fill=WIT)
    d.rectangle([0, band_top, W, band_top + band], fill=GROEN)
    for i, r in enumerate(kern):
        d.text((x, band_top + 34 + i * 56), r, font=f(46, 700), fill=WIT)
    if spec.get("sub"):
        d.text((x, band_top + 34 + 56 * len(kern)), spec["sub"], font=f(30, 500), fill=SUBGROEN)
    if extra_h:
        y2 = extra_top
        if spec.get("extra_klein"):
            d.text((x, y2), spec["extra_klein"], font=f(40, 500), fill=GRIJS); y2 += 50
        d.text((x, y2), spec["extra_groot"], font=f(64, 800), fill=WIT)
    voet(d, W, voet_y)
    im.save(uit, quality=88)


def foto(spec, uit):
    """Echte foto als post: 1080x1350, rustige kleur, origineel logo linksboven (vaste plaats en grootte)."""
    from PIL import ImageOps, ImageEnhance
    W, H, x = (1080, 1920, 70) if spec.get("formaat") == "story" else (1080, 1350, 70)
    src = ImageOps.exif_transpose(Image.open(spec["foto"])).convert("RGB")
    sw, sh = src.size; r = max(W / sw, H / sh)
    src = src.resize((int(sw * r + 0.5), int(sh * r + 0.5)), Image.LANCZOS)
    fx = float(spec.get("focus", 0.5)); left = int((src.size[0] - W) * min(1, max(0, fx))); top = (src.size[1] - H) // 2
    im = src.crop((left, top, left + W, top + H))
    im = ImageEnhance.Contrast(im).enhance(1.04); im = ImageEnhance.Color(im).enhance(0.92)
    # zachte donkere verloop bovenaan, zodat de witte logoversie altijd leesbaar is
    grad = Image.new("L", (1, 380)); grad.putdata([int(205 * (1 - i / 379) ** 1.3) for i in range(380)])
    zwart = Image.new("RGB", (W, 380), (10, 11, 10))
    im.paste(zwart, (0, 0), grad.resize((W, 380)))
    heeft_tekst = bool(spec.get("titel") or spec.get("sub"))
    if heeft_tekst:
        gh = 820 if spec.get("formaat") == "story" else 420  # story: tekst staat hoger (boven de Instagram-knoppen)
        g2 = Image.new("L", (1, gh)); g2.putdata([int((215 if gh > 420 else 185) * (i / (gh - 1)) ** (0.9 if gh > 420 else 1.4)) for i in range(gh)])
        im.paste(Image.new("RGB", (W, gh), (10, 11, 10)), (0, H - gh), g2.resize((W, gh)))
    lg = logo(300); im.paste(lg, (x, 64), lg)
    d = ImageDraw.Draw(im)
    if heeft_tekst:
        y = H - (260 if spec.get("formaat") == "story" else 92)
        if spec.get("sub"):
            d.text((x, y - 34), spec["sub"], font=f(30, 500), fill=GRIJS); y -= 52
        if spec.get("titel"):
            ft = f(58, 700); d.text((x, y - 66), spec["titel"], font=ft, fill=WIT)
            d.line([(x, y - 86), (x + 64, y - 86)], fill=LICHTGROEN, width=3)
    im.save(uit, quality=90)


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def reel(spec, uit, fps=30):
    W, H, x = 1080, 1920, 90
    lg_klein = logo(360); lg_groot = logo(620)
    tmp = Image.new("RGB", (W, H)); dt = ImageDraw.Draw(tmp)
    ft, regels, size = titel_font(dt, spec["titel"].upper(), W - 2 * x, 620, start=200)
    kern = wrap(dt, spec["kern"], f(54, 700), W - 2 * x)[:3]
    duur = 13.0
    n = int(duur * fps)
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                             "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                             "-shortest", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", uit],
                            stdin=subprocess.PIPE)
    for i in range(n):
        t = i / fps
        im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
        if t < 10.0:
            raam(d, 560, 260, 1000, 1000, frac=ease(t / 2.2))
            a = ease(t / 0.8)
            lgf = lg_klein.copy(); lgf.putalpha(lgf.getchannel("A").point(lambda v: int(v * a)))
            im.paste(lgf, (x - 6, 120), lgf); d = ImageDraw.Draw(im)
            ytop = 1000 - len(regels) * size * 0.98
            for k, r in enumerate(regels):
                p = ease((t - 0.4 - 0.25 * k) / 0.7)
                if p > 0:
                    d.text((x, ytop + k * size * 0.98 + (1 - p) * 120), r, font=ft, fill=tuple(int(c * p + b * (1 - p)) for c, b in zip(WIT, BG)))
            p = ease((t - 2.6) / 0.6)
            band = 70 + 66 * len(kern) + (50 if spec.get("sub") else 0)
            y = 1060
            if p > 0:
                d.rectangle([0, y, int(W * p), y + band], fill=GROEN)
                q = ease((t - 3.0) / 0.5)
                for k, r in enumerate(kern):
                    d.text((x + (1 - q) * 60, y + 38 + k * 66), r, font=f(54, 700), fill=tuple(int(c * q + g * (1 - q)) for c, g in zip(WIT, GROEN)))
                if spec.get("sub"):
                    d.text((x + (1 - q) * 60, y + 38 + 66 * len(kern)), spec["sub"], font=f(36, 500), fill=tuple(int(c * q + g * (1 - q)) for c, g in zip(SUBGROEN, GROEN)))
            if spec.get("extra_groot"):
                p = ease((t - 5.2) / 0.6)
                if p > 0:
                    y2 = y + band + 80 + (1 - p) * 40
                    col = tuple(int(c * p + b * (1 - p)) for c, b in zip(WIT, BG))
                    colg = tuple(int(c * p + b * (1 - p)) for c, b in zip(GRIJS, BG))
                    if spec.get("extra_klein"):
                        d.text((x, y2), spec["extra_klein"], font=f(48, 500), fill=colg); y2 += 62
                    d.text((x, y2), spec["extra_groot"], font=f(80, 800), fill=col)
            p = ease((t - 6.5) / 0.6)
            if p > 0:
                d.line([(x, 1640), (x + int((W - 2 * x) * p), 1640)], fill=LIJN, width=2)
                if p > 0.6:
                    d.text((x, 1675), "Gratis opmeting aan huis", font=f(38, 600), fill=WIT)
                    ftu = f(38, 700); tt = "mera-rd.be"
                    d.text((W - x - d.textlength(tt, font=ftu), 1675), tt, font=ftu, fill=LICHTGROEN)
        else:
            # outro zoals de vaste reels: zwart, logo, opmeting, website
            a = ease((t - 10.0) / 0.6)
            lgf = lg_groot.copy(); lgf.putalpha(lgf.getchannel("A").point(lambda v: int(v * a)))
            im.paste(lgf, ((W - lgf.size[0]) // 2, 700), lgf); d = ImageDraw.Draw(im)
            col = tuple(int(c * a + b * (1 - a)) for c, b in zip(WIT, BG))
            for k, (tekst, ftt, kl) in enumerate([("Gratis opmeting aan huis – zonder verplichtingen", f(40, 600), col),
                                                 ("mera-rd.be", f(46, 700), tuple(int(c * a + b * (1 - a)) for c, b in zip(LICHTGROEN, BG)))]):
                d.text(((W - d.textlength(tekst, font=ftt)) / 2, 1000 + k * 80), tekst, font=ftt, fill=kl)
        proc.stdin.write(im.tobytes())
    proc.stdin.close(); proc.wait()
    if proc.returncode:
        raise SystemExit("ffmpeg mislukt")
    # eigen Mera-muziek eronder (rechtenvrij, zie tools/mera_muziek.py)
    import mera_reel
    stil = uit + ".stil.mp4"; os.replace(uit, stil)
    mera_reel.muziek(stil, uit, spec.get("muziek", "auto")); os.remove(stil)


if __name__ == "__main__":
    soort, specpad, uit = sys.argv[1:4]
    spec = json.load(open(specpad, encoding="utf-8"))
    if soort == "foto" and not os.path.isabs(spec.get("foto", "")):
        spec["foto"] = os.path.join(os.path.dirname(os.path.abspath(specpad)), spec["foto"])
    {"beeld": beeld, "reel": reel, "foto": foto}[soort](spec, uit)
    print(uit)
