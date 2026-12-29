#!/usr/bin/env python3
"""Uw vraag, ons antwoord: nieuwe ramen plaatsen in de winter? (1080x1920, 30 fps) — huisstijl zoals mera_doorsnede."""
import os, sys, subprocess, tempfile, shutil, math
sys.path.insert(0, "/tmp/mera-media-/tools")
from PIL import Image, ImageDraw
import mera_media as mm
import mera_reel as mr
import mera_doorsnede as md
from mera_doorsnede import W, H, FPS, BG, WIT, LG, GRIJS, GROEN, ease, smooth, mix

SPEC = {"reeks": "UW VRAAG, ONS ANTWOORD", "hook": ["Nieuwe ramen", "*in de winter?*"]}
DUUR = 23.5
STAP_T = [3.2, 7.2, 11.2, 15.2]
EIND_T = 19.2
STAPPEN = [
    ("Oud raam eruit", "verwijderd en afgevoerd", "raam"),
    ("Nieuw raam op maat", "geplaatst door eigen monteurs", "huis"),
    ("Luchtdicht aangesloten", "rondom het nieuwe raam", "schild"),
    ("Afkitten binnen en buiten", "standaard inbegrepen", "kit"),
]
ONDER = [
    (0.9, 3.1, "Nieuwe ramen in de winter? Ja, ook dan plaatsen wij."),
    (3.3, 7.1, "Eerst wordt het oude schrijnwerk verwijderd en afgevoerd."),
    (7.3, 11.1, "Het nieuwe raam is op maat gemaakt. Onze eigen monteurs plaatsen het."),
    (11.3, 15.1, "Daarna sluiten ze het luchtdicht aan."),
    (15.3, 19.0, "En afkitten binnen en buiten is standaard inbegrepen."),
]
Y0, RIJ = 720, 180
X_CIRKEL, R = 140, 50

BG_IM = md.maak_achtergrond()
LOGO = mm.logo(360)
FONTS = {"reeks": mm.f(30, 700), "hook": mm.f(92, 850), "hook_size": 92, "onder": mm.f(40, 600)}
F_NR = mm.f(22, 800); F_T = mm.f(44, 750); F_S = mm.f(29, 500)
F_EIND1 = mm.f(58, 850); F_EIND2 = mm.f(38, 600)


def icoon(d, soort, cx, cy, kl, w=5):
    if soort == "aanvraag":  # gsm met bericht
        d.rounded_rectangle([cx - 17, cy - 28, cx + 17, cy + 28], radius=6, outline=kl, width=w)
        d.line([(cx - 7, cy + 19), (cx + 7, cy + 19)], fill=kl, width=w)
        d.line([(cx - 8, cy - 10), (cx + 8, cy - 10)], fill=kl, width=w - 1)
        d.line([(cx - 8, cy + 1), (cx + 4, cy + 1)], fill=kl, width=w - 1)
    elif soort == "telefoon":  # hoorn + belgolven
        d.arc([cx - 26, cy - 26, cx + 22, cy + 22], 100, 260, fill=kl, width=w + 4)
        d.arc([cx - 2, cy - 30, cx + 26, cy - 2], 300, 30, fill=kl, width=w - 1)
        d.arc([cx + 2, cy - 38, cx + 36, cy - 4], 300, 30, fill=kl, width=w - 1)
    elif soort == "huis":  # huis met meetlint
        d.line([(cx - 28, cy - 2), (cx, cy - 28), (cx + 28, cy - 2)], fill=kl, width=w)
        d.rectangle([cx - 21, cy - 6, cx + 21, cy + 26], outline=kl, width=w)
        d.rectangle([cx - 8, cy + 4, cx + 8, cy + 18], outline=kl, width=w - 2)
    elif soort == "schild":  # schild met vinkje
        d.polygon([(cx, cy - 30), (cx + 24, cy - 20), (cx + 22, cy + 6), (cx, cy + 30), (cx - 22, cy + 6), (cx - 24, cy - 20)], outline=kl, width=w)
        d.line([(cx - 10, cy), (cx - 2, cy + 9), (cx + 12, cy - 10)], fill=kl, width=w)
    elif soort == "offerte":  # document
        d.polygon([(cx - 20, cy - 28), (cx + 10, cy - 28), (cx + 22, cy - 16), (cx + 22, cy + 28), (cx - 20, cy + 28)], outline=kl, width=w)
        for k in range(3):
            d.line([(cx - 11, cy - 8 + 12 * k), (cx + 13, cy - 8 + 12 * k)], fill=kl, width=w - 2)
    elif soort == "kit":  # kitspuit
        d.rectangle([cx - 26, cy - 10, cx + 10, cy + 10], outline=kl, width=w)
        d.polygon([(cx + 10, cy - 6), (cx + 28, cy - 2), (cx + 28, cy + 2), (cx + 10, cy + 6)], outline=kl, width=w - 2)
        d.line([(cx - 26, cy), (cx - 34, cy)], fill=kl, width=w)
        d.line([(cx - 14, cy + 10), (cx - 18, cy + 28)], fill=kl, width=w)
    elif soort == "raam":  # raam met vinkje
        d.rectangle([cx - 24, cy - 28, cx + 24, cy + 28], outline=kl, width=w)
        d.line([(cx, cy - 28), (cx, cy + 28)], fill=kl, width=w - 2)
        d.line([(cx - 10, cy + 2), (cx - 2, cy + 11), (cx + 14, cy - 10)], fill=kl, width=w)


def onder(d, tekst, a):
    ft = FONTS["onder"]; x = 84; y0 = 1460
    regels = mm.wrap(d, tekst, ft, W - 2 * x - 40)[:3]
    for k, r in enumerate(regels):
        d.text((x, y0 + k * 54 + (1 - a) * 16), r, font=ft, fill=mix(BG, WIT, a))
    d.rectangle([x - 26, y0 + 6, x - 21, y0 + 6 + 54 * len(regels) - 18], fill=mix(BG, LG, a))


def frame(t):
    im = BG_IM.copy()
    im.paste(LOGO, (84, 120), LOGO)
    d = ImageDraw.Draw(im)
    md.teken_hook(d, im, SPEC, t, FONTS)
    eind = smooth((t - EIND_T) / 0.6)  # eindbeeld
    # verticale lijn van de tijdlijn
    for k, (titel, sub, ic) in enumerate(STAPPEN):
        ts = STAP_T[k]
        a = ease((t - ts) / 0.6)
        if a <= 0:
            continue
        y = Y0 + k * RIJ
        volgende = STAP_T[k + 1] if k + 1 < len(STAP_T) else EIND_T
        actief = 1 - smooth((t - volgende) / 0.5)  # licht op zolang de stap loopt
        actief = max(actief * (1 - eind), 0)
        dim = 0.55 + 0.45 * actief
        if eind > 0:
            dim = 0.55 + 0.45 * eind  # op het einde alles terug helder
        # verbindingslijn naar de vorige stap
        if k > 0:
            p = ease((t - ts) / 0.5)
            y_prev = Y0 + (k - 1) * RIJ + R
            d.line([(X_CIRKEL, y_prev), (X_CIRKEL, y_prev + (RIJ - 2 * R) * p)], fill=(52, 58, 55), width=3)
        rr = R * (0.7 + 0.3 * a)
        vul = mix(BG, GROEN, a * (0.35 + 0.65 * actief) if eind == 0 else a)
        d.ellipse([X_CIRKEL - rr, y - rr, X_CIRKEL + rr, y + rr], fill=vul, outline=mix(BG, LG, a * dim), width=3)
        icoon(d, ic, X_CIRKEL, y, mix(BG, WIT, a * dim))
        xt = 236 + (1 - a) * 40
        d.text((xt, y - 52), f"0{k + 1}", font=F_NR, fill=mix(BG, LG, a * dim))
        d.text((xt, y - 26), titel, font=F_T, fill=mix(BG, WIT, a * dim))
        d.text((xt, y + 26), sub, font=F_S, fill=mix(BG, GRIJS, a * dim * 0.95))
    for van, tot, tekst in ONDER:
        a = md.venster({"van": van, "tot": tot}, t, 0.3, 0.3)
        if a > 0:
            onder(d, tekst, a)
    if eind > 0:
        y = 1420
        d.rectangle([0, y, int(W * eind), y + 210], fill=GROEN)
        q = ease((t - (EIND_T + 0.4)) / 0.5)
        if q > 0:
            d.text((84 + (1 - q) * 50, y + 30), "Bewaar deze video voor later.", font=F_EIND1, fill=mix(GROEN, WIT, q))
            d.text((84 + (1 - q) * 50, y + 96), "Gratis opmeting aan huis,", font=F_EIND2, fill=mix(GROEN, (214, 232, 206), q))
            d.text((84 + (1 - q) * 50, y + 142), "zonder verplichting: mera-rd.be", font=F_EIND2, fill=mix(GROEN, (214, 232, 206), q))
    return im


def controle(uit, tijden):
    bs = [frame(t) for t in tijden]; sw = 540
    sheet = Image.new("RGB", (sw * len(bs) + 10 * (len(bs) - 1), int(H * sw / W)), (255, 255, 255))
    for i, b in enumerate(bs):
        sheet.paste(b.resize((sw, int(H * sw / W)), Image.LANCZOS), (i * (sw + 10), 0))
    sheet.save(uit, quality=90)


def render(uit):
    tmp = tempfile.mkdtemp(prefix="winter-")
    hoofd = os.path.join(tmp, "hoofd.mp4")
    n = int(round(DUUR * FPS))
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-vf", f"fade=t=out:st={DUUR - 0.35:.3f}:d=0.35", *mr.ENC, hoofd],
                         stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(frame(i / FPS).tobytes())
    p.stdin.close(); p.wait()
    outro = os.path.join(tmp, "outro.mp4"); mr.outro_mp4(outro)
    lijst = os.path.join(tmp, "l.txt"); open(lijst, "w").write(f"file '{hoofd}'\nfile '{outro}'\n")
    stil = os.path.join(tmp, "stil.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lijst, "-c", "copy", stil], check=True)
    mr.muziek(stil, uit, "auto")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if sys.argv[1] == "controle":
        controle(sys.argv[2], [float(x) for x in sys.argv[3].split(",")])
    else:
        render(sys.argv[2])
