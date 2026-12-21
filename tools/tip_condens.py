#!/usr/bin/env python3
"""Tips voor thuis: condens onderaan het raam in de winter (1080x1920, 30 fps) — huisstijl zoals mera_doorsnede.

  python3 tools/tip_condens.py controle uit.jpg 2,5,9,14,21     losse controlebeelden
  python3 tools/tip_condens.py cover uit.jpg                    coverbeeld
  python3 tools/tip_condens.py render uit.mp4                   volledige video met outro en Mera-muziek

Alles is zelf getekend (geen AI-beelden, geen stockbeelden); het logo is altijd het originele bestand.
Bronnen: Buildwise (afwerkingstoleranties glaswerken), vlaanderen.be (verluchting en ventilatie),
Milieu Centraal (woning ventileren).
"""
import os, sys, subprocess, tempfile, shutil, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
import mera_media as mm  # noqa: E402
import mera_reel as mr  # noqa: E402
import mera_doorsnede as md  # noqa: E402
from mera_doorsnede import W, H, FPS, BG, WIT, LG, GRIJS, GROEN, ease, smooth, mix  # noqa: E402

SPEC = {"reeks": "TIPS VOOR THUIS", "hook": ["Condens onderaan", "*uw raam?*"]}
DUUR = 26.0
RAAM_UIT = 6.0                      # raamtekening verdwijnt
STAP_T = [6.4, 9.6, 12.8, 16.0]
KAART_T = 19.4                      # kaart: condens tussen de glasbladen
EIND_T = 23.4
STAPPEN = [
    ("Roosters open", "laat de ventilatieroosters dag en nacht open", "rooster"),
    ("Kort verluchten", "zet even ramen tegenover elkaar open", "lucht"),
    ("Koken en douchen", "afzuigkap of ventilatie aan, was liefst buiten", "pan"),
    ("Niet te koud", "een te koud huis geeft juist condens", "thermo"),
]
ONDER = [
    (0.9, 3.4, "Condens aan de binnenkant van het glas? Dat is geen gebrek van het glas."),
    (3.5, 6.2, "Te weinig ventilatie kan condens op ramen veroorzaken."),
    (6.5, 9.5, "Laat de ventilatieroosters in uw ramen altijd openstaan."),
    (9.7, 12.7, "Verlucht kort: zet ramen en deuren tegenover elkaar even open."),
    (12.9, 15.9, "Bij koken en douchen komt veel vocht vrij: gebruik de afzuigkap of de ventilatie."),
    (16.1, 19.2, "Stook niet te zuinig: wordt het te koud, dan krijgt u net meer condens."),
    (19.5, 23.2, "Condens tússen de glasbladen? Dan is de afdichting niet meer dicht. Laat het nakijken."),
]
Y0, RIJ = 700, 178
X_CIRKEL, R = 140, 50
# raam (schermcoördinaten)
RX0, RX1, RY0, RY1 = 250, 830, 650, 1340
KADER = 40

BG_IM = md.maak_achtergrond()
LOGO = mm.logo(360)
FONTS = {"reeks": mm.f(30, 700), "hook": mm.f(92, 850), "hook_size": 92, "onder": mm.f(40, 600)}
F_NR = mm.f(22, 800); F_T = mm.f(44, 750); F_S = mm.f(29, 500)
F_EIND2 = mm.f(38, 600); F_K1 = mm.f(50, 850); F_K2 = mm.f(34, 500); F_LBL = mm.f(26, 700)
K_KADER = (238, 239, 234); K_GLAS = (34, 46, 44); K_GLANS = (52, 68, 64); K_DRUP = (170, 214, 222)

random.seed(7)
DRUPPELS = []
for i in range(70):
    x = random.uniform(RX0 + KADER + 8, RX1 - KADER - 8)
    hoogte = random.random() ** 2.2          # meeste druppels laag tegen de rand
    y = RY1 - KADER - 8 - hoogte * 230
    DRUPPELS.append((x, y, random.uniform(3, 8), random.uniform(0.5, 3.2)))


def raam(d, t, a):
    """raam van binnen gezien, met condens die onderaan ontstaat"""
    if a <= 0:
        return
    k = mix(BG, K_KADER, a); g = mix(BG, K_GLAS, a)
    d.rectangle([RX0, RY0, RX1, RY1], fill=k)
    d.rectangle([RX0 + KADER, RY0 + KADER, RX1 - KADER, RY1 - KADER], fill=g)
    # glans
    d.polygon([(RX0 + KADER + 30, RY0 + KADER), (RX0 + KADER + 110, RY0 + KADER),
               (RX0 + KADER + 10, RY0 + KADER + 260), (RX0 + KADER, RY0 + KADER + 260)], fill=mix(BG, K_GLANS, a))
    # mist onderaan
    mist = smooth((t - 0.5) / 2.5) * a
    if mist > 0:
        for j in range(26):
            yy = RY1 - KADER - j * 9
            d.rectangle([RX0 + KADER, yy - 9, RX1 - KADER, yy], fill=mix(g, (70, 88, 88), mist * (1 - j / 26) * 0.8))
    for x, y, r, t0 in DRUPPELS:
        p = smooth((t - t0) / 0.8) * a
        if p <= 0:
            continue
        rr = r * p
        d.ellipse([x - rr, y - rr * 1.25, x + rr, y + rr * 1.25], fill=mix(g, K_DRUP, p * 0.9))
    # kruk
    d.rounded_rectangle([RX1 - KADER + 8, (RY0 + RY1) / 2 - 60, RX1 - KADER + 26, (RY0 + RY1) / 2 + 60], radius=8,
                        fill=mix(BG, (200, 204, 200), a))
    lb = ease((t - 2.2) / 0.6) * a
    if lb > 0:
        tk = "BINNENKANT"
        mr.draw_tracked(d, RX0, RY1 + 30, tk, F_LBL, mix(BG, LG, lb) + (255,), 5)


def icoon(d, soort, cx, cy, kl, w=5):
    if soort == "rooster":  # ventilatierooster met lamellen
        d.rounded_rectangle([cx - 30, cy - 16, cx + 30, cy + 16], radius=5, outline=kl, width=w)
        for i in range(4):
            x = cx - 18 + i * 12
            d.line([(x, cy - 8), (x + 5, cy + 8)], fill=kl, width=w - 2)
    elif soort == "lucht":  # golvende lijnen
        for i in range(3):
            y = cy - 16 + i * 16
            pts = [(cx - 28 + s, y + 5 * math.sin(s / 7)) for s in range(0, 57, 3)]
            d.line(pts, fill=kl, width=w - 1)
    elif soort == "pan":  # pan met stoom
        d.rounded_rectangle([cx - 26, cy, cx + 22, cy + 24], radius=5, outline=kl, width=w)
        d.line([(cx + 22, cy + 6), (cx + 34, cy + 6)], fill=kl, width=w)
        for i in range(3):
            x = cx - 14 + i * 14
            d.arc([x - 6, cy - 30, x + 6, cy - 14], 90, 270, fill=kl, width=w - 2)
            d.arc([x - 6, cy - 16, x + 6, cy - 2], 270, 90, fill=kl, width=w - 2)
    elif soort == "thermo":  # thermometer
        d.rounded_rectangle([cx - 8, cy - 30, cx + 8, cy + 12], radius=8, outline=kl, width=w)
        d.ellipse([cx - 15, cy + 6, cx + 15, cy + 34], outline=kl, width=w)
        d.line([(cx, cy - 12), (cx, cy + 18)], fill=kl, width=w)


def onder(d, tekst, a):
    ft = FONTS["onder"]; x = 84; y0 = 1460
    regels = mm.wrap(d, tekst, ft, W - 2 * x - 40)[:3]
    for k, r in enumerate(regels):
        d.text((x, y0 + k * 54 + (1 - a) * 16), r, font=ft, fill=mix(BG, WIT, a))
    d.rectangle([x - 26, y0 + 6, x - 21, y0 + 6 + 54 * len(regels) - 18], fill=mix(BG, LG, a))


def dubbel_glas(d, cx, cy, a, t):
    """doorsnede dubbel glas met druppels tussen de bladen"""
    g = mix(BG, (150, 198, 190), a); kl = mix(BG, (26, 27, 26), a)
    d.rectangle([cx - 70, cy - 150, cx - 52, cy + 150], fill=g)
    d.rectangle([cx + 52, cy - 150, cx + 70, cy + 150], fill=g)
    d.rectangle([cx - 52, cy + 128, cx + 52, cy + 150], fill=kl)
    d.rectangle([cx - 52, cy - 150, cx + 52, cy - 128], fill=kl)
    random.seed(3)
    for i in range(16):
        x = random.uniform(cx - 44, cx + 44); y = random.uniform(cy - 40, cy + 118)
        p = smooth((t - KAART_T - 0.6 - i * 0.08) / 0.6) * a
        if p > 0:
            r = 5 * p
            d.ellipse([x - r, y - r * 1.2, x + r, y + r * 1.2], fill=mix(BG, K_DRUP, p))


def frame(t):
    im = BG_IM.copy()
    im.paste(LOGO, (84, 120), LOGO)
    d = ImageDraw.Draw(im)
    md.teken_hook(d, im, SPEC, t, FONTS)
    ar = ease(t / 0.7) * (1 - smooth((t - RAAM_UIT + 0.5) / 0.5))
    raam(d, t, ar)
    kaart = smooth((t - KAART_T) / 0.5)
    eind = smooth((t - EIND_T) / 0.6)
    lijst_a = 1 - kaart
    for k, (titel, sub, ic) in enumerate(STAPPEN):
        ts = STAP_T[k]
        a = ease((t - ts) / 0.6) * lijst_a
        if a <= 0:
            continue
        y = Y0 + k * RIJ
        volgende = STAP_T[k + 1] if k + 1 < len(STAP_T) else KAART_T
        actief = 1 - smooth((t - volgende) / 0.5)
        dim = 0.55 + 0.45 * actief
        if k > 0:
            p = ease((t - ts) / 0.5) * lijst_a
            y_prev = Y0 + (k - 1) * RIJ + R
            d.line([(X_CIRKEL, y_prev), (X_CIRKEL, y_prev + (RIJ - 2 * R) * p)], fill=mix(BG, (52, 58, 55), lijst_a), width=3)
        rr = R * (0.7 + 0.3 * a)
        d.ellipse([X_CIRKEL - rr, y - rr, X_CIRKEL + rr, y + rr], fill=mix(BG, GROEN, a * (0.35 + 0.65 * actief)),
                  outline=mix(BG, LG, a * dim), width=3)
        icoon(d, ic, X_CIRKEL, y, mix(BG, WIT, a * dim))
        xt = 236 + (1 - a) * 40
        d.text((xt, y - 52), f"0{k + 1}", font=F_NR, fill=mix(BG, LG, a * dim))
        d.text((xt, y - 26), titel, font=F_T, fill=mix(BG, WIT, a * dim))
        d.text((xt, y + 26), sub, font=F_S, fill=mix(BG, GRIJS, a * dim * 0.95))
    if kaart > 0:
        ka = kaart
        x0, y0, x1, y1 = 60, 680, W - 60, 1360
        d.rounded_rectangle([x0, y0 + (1 - ka) * 30, x1, y1], radius=22, fill=mix(BG, (22, 25, 23), ka),
                            outline=mix(BG, (52, 58, 55), ka), width=2)
        d.rectangle([x0 + 40, y0 + 44, x0 + 110, y0 + 48], fill=mix(BG, LG, ka))
        d.text((x0 + 40, y0 + 70), "Wanneer ligt het", font=F_K1, fill=mix(BG, WIT, ka))
        d.text((x0 + 40, y0 + 130), "aan het raam?", font=F_K1, fill=mix(BG, LG, ka))
        regels = ["Condens tússen de", "glasbladen: de afdichting", "is niet meer dicht.", "",
                  "Laat het glas dan", "nakijken."]
        for i, r in enumerate(regels):
            d.text((x0 + 40, y0 + 240 + i * 48), r, font=F_K2, fill=mix(BG, GRIJS, ka))
        dubbel_glas(d, x1 - 170, y0 + 420, ka, t)
        mr.draw_tracked(d, x1 - 260, y0 + 600, "DUBBEL GLAS", F_LBL, mix(BG, LG, ka) + (255,), 4)
    for van, tot, tekst in ONDER:
        a = md.venster({"van": van, "tot": tot}, t, 0.3, 0.3)
        if a > 0:
            onder(d, tekst, a)
    if eind > 0:
        y = 1460
        d.rectangle([0, y, int(W * eind), y + 150], fill=GROEN)
        q = ease((t - (EIND_T + 0.4)) / 0.5)
        if q > 0:
            d.text((84 + (1 - q) * 50, y + 22), "Twijfelt u? Vraag een gratis", font=F_EIND2, fill=mix(GROEN, WIT, q))
            d.text((84 + (1 - q) * 50, y + 74), "opmeting aan huis via mera-rd.be", font=F_EIND2, fill=mix(GROEN, (214, 232, 206), q))
    return im


def controle(uit, tijden):
    bs = [frame(t) for t in tijden]; sw = 540
    sheet = Image.new("RGB", (sw * len(bs) + 10 * (len(bs) - 1), int(H * sw / W)), (255, 255, 255))
    for i, b in enumerate(bs):
        sheet.paste(b.resize((sw, int(H * sw / W)), Image.LANCZOS), (i * (sw + 10), 0))
    sheet.save(uit, quality=90)


def render(uit):
    tmp = tempfile.mkdtemp(prefix="condens-")
    hoofd = os.path.join(tmp, "hoofd.mp4")
    n = int(round(DUUR * FPS))
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-vf", f"fade=t=out:st={DUUR - 0.35:.3f}:d=0.35", *mr.ENC, hoofd],
                         stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(frame(i / FPS).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit("ffmpeg mislukt")
    outro = os.path.join(tmp, "outro.mp4"); mr.outro_mp4(outro)
    lijst = os.path.join(tmp, "l.txt"); open(lijst, "w").write(f"file '{hoofd}'\nfile '{outro}'\n")
    stil = os.path.join(tmp, "stil.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lijst, "-c", "copy", stil], check=True)
    mr.muziek(stil, uit, "auto")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if sys.argv[1] == "controle":
        controle(sys.argv[2], [float(x) for x in sys.argv[3].split(",")])
    elif sys.argv[1] == "cover":
        frame(3.0).save(sys.argv[2], quality=92)
    else:
        render(sys.argv[2])
