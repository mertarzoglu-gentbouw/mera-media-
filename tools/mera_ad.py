#!/usr/bin/env python3
"""Mera – advertentievideo's voor Meta (Facebook en Instagram) in 9:16 en 4:5.

  python3 mera_ad.py maak spec.json uitmap        maakt <naam> 9x16.mp4 en <naam> 4x5.mp4
  python3 mera_ad.py strip video.mp4 strip.jpg    8 beelden ter controle
  python3 mera_ad.py paneel spec.json uitmap      paneelstijl: video ("scenes") of losse afbeelding ("beeld")

Paneelstijl (13/12/2026): beeld en mensen bovenaan, daaronder een licht blad met het originele logo,
een kop in twee regels (licht + vet groen) en drie troeven met een vinkje. Groen alleen als accent.

Huisstijl uit tools/mera_reel.py (Montserrat, merkgroen, origineel logo, eigen Mera-muziek).
Verschil met een gewone reel: sterke haak in de eerste seconden, ondertitels die zonder geluid
leesbaar zijn, eindbeeld met de oproep.
Vaste stijl (gekozen door Mert op 13/12/2026): ondertitels in het wit op een volle balk in het groen
van de M uit het logo. Andere stijl alleen als Mert erom vraagt ("balk" in de spec).

spec.json:
{"naam": "Meta Ads A websitevideo",
 "bron": "Mera.mp4",                         # video A: één bronvideo met fragmenten
 "haak": ["Oude ramen?", "Tocht in huis?"],
 "scenes": [
   {"tekst": null, "clips": [{"start": 10.97, "einde": 12.07, "cx": [0.45, 0.40]}, ...]},
   {"tekst": ["Nieuwe ramen en deuren", "op maat, in PVC en aluminium"], "clips": [...]},
   {"tekst": [...], "foto": "a.jpg", "focus": 0.5, "beweging": "in"},   # stilstaand beeld met trage beweging
   {"tekst": [...], "still": 85.8, "cx": [0.5, 0.5]}]}                  # stilstaand beeld uit de bronvideo
Elke scene duurt 2 eenheden (4 tellen van de muziek); een clip 1 eenheid. cx = midden van de
uitsnede als fractie van de beeldbreedte, [9:16, 4:5]; een paar [van, naar] laat de uitsnede meeschuiven.
"""
import json, math, os, shutil, subprocess, sys, tempfile
import cv2
import numpy as np
from PIL import Image, ImageDraw

HIER = os.path.dirname(os.path.abspath(__file__))
for kandidaat in (HIER, os.path.join(HIER, "tools"), "/home/claude/mera-media-/tools"):
    if os.path.exists(os.path.join(kandidaat, "mera_reel.py")):
        sys.path.insert(0, kandidaat)
        break
import mera_reel as mr  # noqa: E402

FPS = 30
FORMATEN = {"9x16": (1080, 1920), "4x5": (1080, 1350)}
# veilige zone Reels/Stories: bovenste 14% en onderste 35% vrij van tekst en logo
LAYOUT = {"9x16": {"logo_y": 290, "logo_w": 200, "haak_cy": 830, "tekst_cy": 1140, "logo_eind": 560},
          "4x5": {"logo_y": 62, "logo_w": 186, "haak_cy": 610, "tekst_cy": 1128, "logo_eind": 500}}
TUSSEN = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p"]
KLEUR_VIDEO = "eq=contrast=1.05:saturation=0.97,unsharp=5:5:0.3:5:5:0"
KLEUR_FOTO = "eq=contrast=1.06:saturation=0.9,unsharp=5:5:0.3:5:5:0"
STIJL_BALK = {"9x16": 1263, "4x5": 1106, "kleur": "logo", "hoogte": 206}
EIND = 3.0      # duur van het eindbeeld
XE = 0.5        # overvloeier naar het eindbeeld
XF = 0.6        # overvloeier tussen foto's


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("ffmpeg-fout:\n" + r.stderr[-2500:])
    return r


def klaar(tmp_pad, pad):
    os.replace(tmp_pad, pad)
    return pad


# ---------- lagen ----------

def kader_png(W, H, lay, pad):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = Image.new("L", (1, H))
    hoogte = lay["logo_y"] + 270
    for y in range(H):
        g.putpixel((0, y), int(max(0.0, 1 - y / hoogte) ** 1.4 * 105))
    zw = Image.new("RGBA", (W, H), (0, 0, 0, 255)); zw.putalpha(g.resize((W, H))); im.alpha_composite(zw)
    lg = Image.open(mr.LOGO_WIT).convert("RGBA")
    lw = lay["logo_w"]; lg = lg.resize((lw, int(lg.height * lw / lg.width)), Image.LANCZOS)
    laag = Image.new("RGBA", (W, H), (0, 0, 0, 0)); laag.alpha_composite(lg, ((W - lw) // 2, lay["logo_y"]))
    im.alpha_composite(mr.met_schaduw(laag, 0.45, 8))
    im.save(pad)


def tekstgrootte(alle_regels, W):
    d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    size = 58
    while size > 44:
        if all(d.textlength(r, font=mr.font(size, 700 if k == 0 else 500)) <= W - 150
               for regels in alle_regels for k, r in enumerate(regels)):
            break
        size -= 2
    return size


def tekst_png(regels, W, size, pad, bh=400, band=True, lijn=True, kleur2=None, schaduw=0.65):
    """Ondertitel: eerste regel vet en wit, tweede regel lichter; dunne groene lijn erboven; zachte donkere band."""
    im = Image.new("RGBA", (W, bh), (0, 0, 0, 0))
    if band:
        bg = Image.new("RGBA", (W, bh), (0, 0, 0, 255)); bg.putalpha(mr.zachte_band(bh, 175)); im.alpha_composite(bg)
    laag = Image.new("RGBA", (W, bh), (0, 0, 0, 0)); d = ImageDraw.Draw(laag)
    lh = int(size * 1.3)
    y = (bh - lh * len(regels)) // 2 + ((8 if band else 12) if lijn else -4)
    if lijn:
        d.rectangle([(W - 72) // 2, y - (26 if band else 20), (W + 72) // 2, y - (23 if band else 17)], fill=mr.ACCENT + (255,))
    for k, r in enumerate(regels):
        ft = mr.font(size, 700 if k == 0 else 500)
        w = d.textlength(r, font=ft)
        d.text(((W - w) / 2, y + k * lh), r, font=ft,
               fill=(255, 255, 255, 255) if k == 0 else tuple(kleur2 or mr.CREME) + (255,))
    im.alpha_composite(mr.met_schaduw(laag, schaduw, 8) if schaduw > 0 else laag)
    im.save(pad)
    return bh


def logo_groen():
    """Het groen van de M uit het originele logo (meest voorkomende groene tint)."""
    lg = np.asarray(Image.open(mr.LOGO_WIT).convert("RGBA")).reshape(-1, 4).astype(int)
    g = lg[(lg[:, 3] > 230) & (lg[:, 1] > lg[:, 0] + 25) & (lg[:, 1] > lg[:, 2] + 25)]
    if not len(g):
        return (23, 83, 0)
    kl, aantal = np.unique(g[:, :3], axis=0, return_counts=True)
    return tuple(int(v) for v in kl[aantal.argmax()])


def haak_mov(regels, n, W, pad, band_aan=True, gewicht=500, max_size=96):
    """Haak in kapitalen met ruime spatiëring, letter per letter; al leesbaar vanaf het eerste beeld."""
    regels = [r.upper() for r in regels]
    d0 = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    size = max_size
    while size > 50:
        ft = mr.font(size, gewicht); tr = size * 0.13
        if max(mr.tracked_w(d0, r, ft, tr) for r in regels) <= W - 150:
            break
        size -= 4
    ft = mr.font(size, gewicht); tr = size * 0.13
    lh = int(size * 1.34)
    bh = lh * len(regels) + 400
    band = mr.zachte_band(bh, 165)
    y0 = (bh - lh * len(regels)) // 2 + 10
    dur = n / FPS
    uit = dur - 0.5

    def frame(t):
        im = Image.new("RGBA", (W, bh), (0, 0, 0, 0))
        fo = 1 - mr.smooth((t - uit) / 0.4) if t > uit else 1.0
        a = mr.smooth((t + 0.2) / 0.45) * fo
        if band_aan:
            bg = Image.new("RGBA", (W, bh), (0, 0, 0, 255)); bg.putalpha(band.point(lambda v: int(v * a))); im.alpha_composite(bg)
        laag = Image.new("RGBA", (W, bh), (0, 0, 0, 0)); d = ImageDraw.Draw(laag)
        lw = int(96 * mr.ease((t + 0.1) / 0.6)) if band_aan else 0
        d.rectangle([(W - lw) // 2, y0 - 40, (W + lw) // 2, y0 - 37], fill=mr.ACCENT + (int(255 * fo),))
        for j, r in enumerate(regels):
            tw = mr.tracked_w(d, r, ft, tr)
            st = 0.5 * j
            alphas = [mr.smooth((t - st - 0.026 * k + 0.16) / 0.38) * fo for k in range(len(r))]
            rise = (1 - mr.smooth((t - st + 0.15) / 0.7)) * 14
            mr.draw_tracked(d, (W - tw) / 2, y0 + j * lh + rise, r, ft, (255, 255, 255, 255), tr, alphas)
        im.alpha_composite(mr.met_schaduw(laag, 0.55, 10) if band_aan else laag)
        return im

    mr.write_mov(frame, n, (W, bh), pad)
    return bh


def eindbeeld_mp4(W, H, lay, pad):
    """Eindbeeld: origineel logo + 'Vraag uw gratis opmeting aan' + mera-rd.be, met het dunne raamkader uit de huisstijl."""
    lg = Image.open(mr.LOGO_WIT).convert("RGBA")
    lw = lay["logo_eind"]; lg = lg.resize((lw, int(lg.height * lw / lg.width)), Image.LANCZOS)
    n = int(round(EIND * FPS))
    f1, f3 = mr.font(37, 500), mr.font(40, 400)
    l1, l3 = "VRAAG UW GRATIS OPMETING AAN", "mera-rd.be"
    d0 = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    w1, w3 = mr.tracked_w(d0, l1, f1, 5), mr.tracked_w(d0, l3, f3, 6)
    blok = lg.height + 96 + 44 + 78 + 46
    ly = (H - blok) // 2 - 6
    x0, x1, y0, y1 = 110, W - 110, ly - 150, ly + blok + 140
    hoeken = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    omtrek = 2 * ((x1 - x0) + (y1 - y0))
    tmp = pad + ".tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", *TUSSEN, tmp], stdin=subprocess.PIPE)
    for i in range(n):
        t = i / FPS
        im = Image.new("RGBA", (W, H), mr.BG + (255,)); d = ImageDraw.Draw(im)
        todo = omtrek * mr.ease(t / 1.5)
        for a_, b_ in zip(hoeken, hoeken[1:]):
            l = abs(b_[0] - a_[0]) + abs(b_[1] - a_[1]); f_ = min(1, max(0, todo / l)); todo -= l
            if f_ > 0:
                d.line([a_, (a_[0] + (b_[0] - a_[0]) * f_, a_[1] + (b_[1] - a_[1]) * f_)], fill=(40, 44, 41), width=2)
        a = mr.smooth((t - 0.05) / 0.6)
        if a > 0:
            s = 1.03 - 0.03 * mr.ease((t - 0.05) / 1.4)
            l2 = lg.resize((int(lw * s), int(lg.height * s)), Image.LANCZOS)
            l2.putalpha(l2.getchannel("A").point(lambda v: int(v * a)))
            im.alpha_composite(l2, ((W - l2.width) // 2, ly + (lg.height - l2.height) // 2))
        d = ImageDraw.Draw(im)
        y = ly + lg.height + 96
        q = mr.ease((t - 0.45) / 0.5)
        if q > 0:
            ll = int(80 * q); d.rectangle([(W - ll) // 2, y - 44, (W + ll) // 2, y - 42], fill=mr.ACCENT)
        r = mr.smooth((t - 0.55) / 0.5)
        if r > 0:
            mr.draw_tracked(d, (W - w1) / 2, y + (1 - r) * 8, l1, f1, (255, 255, 255, int(255 * r)), 5)
        r2 = mr.smooth((t - 0.9) / 0.5)
        if r2 > 0:
            mr.draw_tracked(d, (W - w3) / 2, y + 44 + 78, l3, f3, mr.ACCENT + (int(255 * r2),), 6)
        p.stdin.write(im.convert("RGB").tobytes())
    p.stdin.close(); p.wait()
    return klaar(tmp, pad)


# ---------- beeld ----------

def clip_seg(bron, c, fi, W, H, n, pad):
    """Fragment uit een bronvideo: uitsnede, op de tel gebracht (licht vertraagd met zachte tussenbeelden waar nodig)."""
    info = mr.probe(bron)
    iw, ih = info["w"], info["h"]
    marge = float(c.get("marge", 0.04))
    a, b = float(c["start"]) + marge, float(c["einde"]) - marge
    beschikbaar = b - a
    nodig = n / FPS
    k = max(1.0, nodig / beschikbaar * 1.03)
    if iw / ih > W / H + 1e-3:                    # liggende bron: uitsnede in de breedte, cx kiest het midden
        cw, ch = int(round(ih * W / H / 2)) * 2, ih
        cx = c.get("cx", [0.5, 0.5])[fi]
        cxa, cxb = (cx if isinstance(cx, (list, tuple)) else (cx, cx))
        xa = min(max(0, cxa * iw - cw / 2), iw - cw); xb = min(max(0, cxb * iw - cw / 2), iw - cw)
        xexpr = f"{xa:.1f}" if abs(xa - xb) < 1 else f"{xa:.1f}+({xb - xa:.1f})*t/{beschikbaar:.3f}"
        snij = f"crop={cw}:{ch}:'{xexpr}':0"
    else:                                         # staande bron: volle breedte, y0 kiest de bovenrand
        cw, ch = iw, min(ih, int(round(iw * H / W / 2)) * 2)
        y0 = c.get("y0"); y0 = y0[fi] if isinstance(y0, (list, tuple)) else y0
        y0 = (ih - ch) // 2 if y0 is None else min(max(0, int(y0)), ih - ch)
        if c.get("onder"):
            y0 = max(0, min(y0, int(c["onder"]) - ch))
        snij = f"crop={cw}:{ch}:0:{y0}"
    if c.get("wis"):                              # tekst die al in de bron staat weghalen: strook vullen vanuit de rijen erboven en eronder
        yt, yb = int(c["wis"][0]), int(c["wis"][1]); wh = (yb - yt) // 2 * 2
        snij = (f"split=3[wm][wa][wb];[wa]crop=iw:6:0:{yt - 8},scale=iw:{wh}:flags=bilinear[wat];"
                f"[wb]crop=iw:6:0:{yt + wh + 2},scale=iw:{wh}:flags=bilinear[wbt];"
                f"[wat][wbt]blend=all_expr='A*(1-Y/H)+B*Y/H'[wp];[wm][wp]overlay=0:{yt}," + snij)
    z = c.get("zoom", 1.0); z = z[fi] if isinstance(z, (list, tuple)) else z
    cy = c.get("cy", 0.5); cy = cy[fi] if isinstance(cy, (list, tuple)) else cy
    if z > 1.001:                                 # licht inzoomen om het onderwerp boven de ondertitel te houden
        Wz, Hz = int(round(W * z / 2)) * 2, int(round(H * z / 2)) * 2
        ax = c.get("ax", 0.5); ax = ax[fi] if isinstance(ax, (list, tuple)) else ax
        vf = f"{snij},scale={Wz}:{Hz}:flags=lanczos,crop={W}:{H}:{int((Wz - W) * ax)}:{int((Hz - H) * cy)}"
    else:
        vf = f"{snij},scale={W}:{H}:flags=lanczos"
    if k > 1.001 or abs(info["fps"] - FPS) > 0.5:
        vf += f",setpts=PTS*{k:.4f},framerate=fps={FPS}:interp_start=0:interp_end=255:scene=100"
    vf += f",{KLEUR_VIDEO},setsar=1,format=yuv420p"
    tmp = pad + ".tmp.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{a:.3f}", "-t", f"{beschikbaar:.3f}", "-i", bron, "-vf", vf,
         "-frames:v", str(n), "-r", str(FPS), "-an", *TUSSEN, tmp])
    got = int(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                              "stream=nb_read_frames", "-of", "csv=p=0", tmp], capture_output=True, text=True).stdout.strip() or 0)
    if got != n:
        raise SystemExit(f"fragment {c['start']}: {got} beelden in plaats van {n}")
    return klaar(tmp, pad), k


def pijp(frames, W, H, vf, pad):
    tmp = pad + ".tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-vf", vf, "-an", *TUSSEN, tmp], stdin=subprocess.PIPE)
    for fr in frames:
        p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait()
    if p.returncode:
        raise SystemExit("ffmpeg-fout bij stilstaand beeld")
    return klaar(tmp, pad)


def duw(img, cx, cy, W, H, n, z0, z1, pan=(0.0, 0.0)):
    """Stilstaand beeld met een trage, bijna lineaire beweging (inzoomen of schuiven)."""
    ih, iw = img.shape[:2]
    s = max(W / iw, H / ih)
    bw, bh = W / s, H / s                      # uitsnede bij zoom 1
    for i in range(n):
        x = i / max(1, n - 1); x = 0.75 * x + 0.25 * (0.5 - 0.5 * math.cos(math.pi * x))
        z = z0 + (z1 - z0) * x
        w, h = bw / z, bh / z
        px = min(max(0, (cx + pan[0] * (x - 0.5)) * iw - w / 2), iw - w)
        py = min(max(0, (cy + pan[1] * (x - 0.5)) * ih - h / 2), ih - h)
        M = np.float32([[W / w, 0, -px * W / w], [0, H / h, -py * H / h]])
        yield cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


BEWEGING = {"in": (1.0, 1.07, (0, 0)), "uit": (1.07, 1.0, (0, 0)), "pan-rechts": (1.08, 1.08, (0.09, 0)),
            "pan-links": (1.08, 1.08, (-0.09, 0)), "omhoog": (1.07, 1.07, (0, -0.07)), "omlaag": (1.07, 1.07, (0, 0.07))}


def laad_foto(pad):
    im = mr.load_img(pad)
    return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)


# ---------- montage ----------

def maak_formaat(spec, base, fmt, uit):
    W, H = FORMATEN[fmt]; lay = LAYOUT[fmt]; fi = list(FORMATEN).index(fmt)
    mr.W, mr.H = W, H
    tmp = os.path.join(base, "_tmp_" + spec["naam"].replace(" ", "_") + "_" + fmt)
    os.makedirs(tmp, exist_ok=True)
    muziek, bpm = mr.kies_muziek(spec.get("muziek", "auto"), base)
    u = 2 * 60 / (bpm or 92)                                   # 1 eenheid = 2 tellen
    scenes = spec["scenes"]
    bron = os.path.join(base, spec["bron"]) if spec.get("bron") else None
    # beeldgrenzen op de tel
    eenheden = []
    for sc in scenes:
        eenheden += [float(c.get("eenheden", 1)) for c in sc["clips"]] if sc.get("clips") else [2]
    grenzen = [0]
    for e in eenheden:
        grenzen.append(grenzen[-1] + e)
    F = [int(round(g * u * FPS)) for g in grenzen]
    foto_modus = not any(sc.get("clips") for sc in scenes)
    XH = int(round(XF * FPS / 2)) if foto_modus else 0
    segs, idx, scene_start = [], 0, []
    for si, sc in enumerate(scenes):
        scene_start.append(F[idx])
        delen = sc["clips"] if sc.get("clips") else [sc]
        for c in delen:
            a = F[idx] - (XH if idx > 0 else 0)
            n = F[idx + 1] + XH - a
            pad = os.path.join(tmp, f"seg{idx:02d}.mp4")
            if "start" in c:
                if not os.path.exists(pad):
                    clip_seg(os.path.join(base, c["bron"]) if c.get("bron") else bron, c, fi, W, H, n, pad)
            elif not os.path.exists(pad):
                if "still" in c:
                    png = os.path.join(tmp, f"still{idx}.png")
                    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{c['still']:.3f}", "-i", bron, "-frames:v", "1", png])
                    img = cv2.imread(png); cx = c["cx"][fi]; cy = 0.5
                    z0, z1, pan = 1.0, 1.06, (0, 0)
                    vf = f"{KLEUR_VIDEO},setsar=1,format=yuv420p"
                else:
                    img = laad_foto(os.path.join(base, c["foto"]))
                    f_ = c.get("focus", 0.5); cx = f_[fi] if isinstance(f_, (list, tuple)) else f_
                    cy = c.get("hoogte", 0.5); cy = cy[fi] if isinstance(cy, (list, tuple)) else cy
                    z0, z1, pan = BEWEGING[c.get("beweging") or list(BEWEGING)[idx % 5]]
                    vf = f"format=yuv420p,{mr.GRADE if foto_modus else KLEUR_FOTO},setsar=1"
                pijp(duw(img, cx, cy, W, H, n, z0, z1, pan), W, H, vf, pad)
            segs.append(pad); idx += 1
    scene_start.append(F[-1])
    Tb = F[-1] / FPS
    total = Tb - XE + EIND
    # lagen
    kd = os.path.join(tmp, "kader.png"); kader_png(W, H, lay, kd)
    eind = os.path.join(tmp, "eind.mp4")
    if not os.path.exists(eind):
        eindbeeld_mp4(W, H, lay, eind)
    ins = sum([["-i", s] for s in segs], [])
    m = len(segs)
    fc = ""
    if XH == 0:
        fc += "".join(f"[{k}:v]" for k in range(m)) + f"concat=n={m}:v=1:a=0,settb=AVTB,fps={FPS},format=yuv420p[b0];"
    else:
        fc += "".join(f"[{k}:v]settb=AVTB,fps={FPS},format=yuv420p[s{k}];" for k in range(m))
        prev = "s0"
        for k in range(1, m):
            nxt = f"x{k}" if k < m - 1 else "b0"
            fc += f"[{prev}][s{k}]xfade=transition=fade:duration={XF}:offset={(F[k] - XH) / FPS:.4f}[{nxt}];"
            prev = nxt
    ni = m
    ins += ["-loop", "1", "-framerate", str(FPS), "-t", f"{Tb + 1:.3f}", "-i", kd]
    basis = "b0"
    if spec.get("vignet"):                       # vignet alleen op het beeld, niet op logo, balk of tekst
        fc += "[b0]vignette=angle=PI/7[b0v];"; basis = "b0v"
    fc += f"[{ni}:v]format=rgba[kd];[{basis}][kd]overlay=0:0:eof_action=pass:format=auto[b1];"
    ni += 1; cur = "b1"
    alle = [sc["tekst"] for sc in scenes if sc.get("tekst")]
    size = tekstgrootte(alle, W)
    balk = spec.get("balk", STIJL_BALK)       # vaste stijl (13/12/2026): volle balk in het groen van de M, witte tekst
    massief = None
    if balk:
        size = min(size, 54)
        S1 = next(scene_start[i] for i, sc in enumerate(scenes) if sc.get("tekst")) / FPS
        massief = balk.get("kleur")
    if balk and massief:
        # volle balk in één kleur (standaard het groen van de M uit het logo): dekt alles eronder volledig af
        bbh = int(balk.get("hoogte", 206)); by = int(balk[fmt]) - bbh // 2
        kleur = logo_groen() if massief == "logo" else tuple(massief)
        pl = os.path.join(tmp, "balk_kleur.png"); Image.new("RGBA", (W, bbh), kleur + (255,)).save(pl)
        ins += ["-loop", "1", "-framerate", str(FPS), "-t", f"{Tb + 1:.3f}", "-i", pl]
        fc += (f"[{ni}:v]format=rgba,fade=t=in:st={S1:.3f}:d=0.35:alpha=1[plf];"
               f"[{cur}][plf]overlay=0:{by}:eof_action=pass:format=auto[m3];")
        ni += 1; cur = "m3"
    elif balk:
        # matglazen balk: wazige, donkere strook met zachte randen
        vol, veer = 190, 46
        bbh = vol + 2 * veer; by = int(balk[fmt]) - bbh // 2
        kol = Image.new("L", (1, bbh))
        for yy in range(bbh):
            kol.putpixel((0, yy), int(255 * mr.smooth(min(1.0, yy / veer, (bbh - 1 - yy) / veer))))
        mk = os.path.join(tmp, "balk_masker.png"); kol.resize((W, bbh)).save(mk)
        pl = os.path.join(tmp, "balk_plaat.png")
        plaat = Image.new("RGBA", (W, bbh), (6, 8, 7, 255)); plaat.putalpha(kol.resize((W, bbh)).point(lambda v: int(v * 0.66))); plaat.save(pl)
        ins += ["-loop", "1", "-framerate", str(FPS), "-t", f"{Tb + 1:.3f}", "-i", mk,
                "-loop", "1", "-framerate", str(FPS), "-t", f"{Tb + 1:.3f}", "-i", pl]
        fc += (f"[{cur}]split[m0][m1];[m1]crop={W}:{bbh}:0:{by},gblur=sigma=26:steps=2[bl];[{ni}:v]format=gray[mk];"
               f"[bl][mk]alphamerge,fade=t=in:st={S1:.3f}:d=0.4:alpha=1[blf];"
               f"[m0][blf]overlay=0:{by}:eof_action=pass:format=auto[m2];"
               f"[{ni + 1}:v]format=rgba,fade=t=in:st={S1:.3f}:d=0.4:alpha=1[plf];"
               f"[m2][plf]overlay=0:{by}:eof_action=pass:format=auto[m3];")
        ni += 2; cur = "m3"
    for si, sc in enumerate(scenes):
        S, E = scene_start[si] / FPS, scene_start[si + 1] / FPS
        if si == 0 and spec.get("haak"):
            mov = os.path.join(tmp, "haak.mov")
            bh = haak_mov(spec["haak"], scene_start[1] - scene_start[0], W, mov)
            ins += ["-i", mov]
            fc += f"[{cur}][{ni}:v]overlay=0:{lay['haak_cy'] - bh // 2}:eof_action=pass:format=auto[h];"
            ni += 1; cur = "h"
        if sc.get("tekst"):
            png = os.path.join(tmp, f"tekst{si}.png")
            if balk and massief:
                bh = tekst_png(sc["tekst"], W, size, png, bh=bbh, band=False, lijn=False, kleur2=(255, 255, 255), schaduw=0.0); y = by
            elif balk:
                bh = tekst_png(sc["tekst"], W, size, png, bh=bbh, band=False); y = by
            else:
                bh = tekst_png(sc["tekst"], W, size, png); y = lay["tekst_cy"] - bh // 2
            laatste = si == len(scenes) - 1
            ins += ["-loop", "1", "-framerate", str(FPS), "-t", f"{Tb + 1:.3f}", "-i", png]
            uitf = "" if laatste else f",fade=t=out:st={E - 0.42:.3f}:d=0.34:alpha=1"
            rijs = 8 if balk else 14
            fc += (f"[{ni}:v]format=rgba,fade=t=in:st={S + 0.08:.3f}:d=0.36:alpha=1{uitf}[t{si}];"
                   f"[{cur}][t{si}]overlay=x=0:y='{y}+{rijs}*pow(1-min(1\\,max(0\\,(t-{S + 0.08:.3f})/0.5))\\,2)':"
                   f"eval=frame:eof_action=pass:format=auto[c{si}];")
            ni += 1; cur = f"c{si}"
    ins += ["-i", eind]
    vign = ""
    fc += (f"[{ni}:v]settb=AVTB,fps={FPS},format=yuv420p[e];[{cur}]settb=AVTB,fps={FPS},format=yuv420p[bb];"
           f"[bb][e]xfade=transition=fade:duration={XE}:offset={Tb - XE:.4f},{vign}noise=alls=2:allf=t,format=yuv420p[v];")
    ni += 1
    a_in, af = mr.audio_args(muziek, total, ni)
    tmp_uit = os.path.join(tmp, "uit.tmp.mp4")
    run(["ffmpeg", "-y", "-loglevel", "error", *ins, *a_in, "-filter_complex", fc + af, "-map", "[v]", "-map", "[a]",
         "-t", f"{total:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
         "-maxrate", "9M", "-bufsize", "18M", "-profile:v", "high", "-colorspace", "bt709", "-color_primaries", "bt709",
         "-color_trc", "bt709", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", tmp_uit])
    klaar(tmp_uit, uit)
    print(uit, f"{total:.1f} s", os.path.basename(muziek) if muziek else "geen muziek", flush=True)


# ---------- layout "kaart": groen merkvlak, video als kaart met ronde hoeken, logo op een wit label ----------

LAYOUT_KAART = {
    # 9:16: logo onder de bovenste 14% (Stories/Reels), tekst boven de onderste 20% (knop van de advertentie)
    "9x16": {"kaart": (36, 300, 1008, 960), "straal": 36, "label": (470, 156, 222), "logo_w": 392,
             "tekst_cy": 1382, "tekst": 54, "haak": 74, "regels": [("mera-rd.be", 1494, 33, 500, 3)]},
    "4x5": {"kaart": (30, 104, 1020, 976), "straal": 34, "label": (350, 118, 24), "logo_w": 292,
            "tekst_cy": 1224, "tekst": 52, "haak": 66, "regels": []},
}


def rond(size, straal, kleur):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius=straal, fill=kleur)
    return im


def kaart_lagen(W, H, lay, tmp):
    """Achtergrond (groen + schaduw van de kaart), masker voor de ronde hoeken en de vaste laag met het logolabel."""
    from PIL import ImageFilter
    groen = logo_groen()
    x, y, w, h = lay["kaart"]; r = lay["straal"]
    S = 2                                             # 2x tekenen en verkleinen = gladde ronde hoeken
    bg = Image.new("RGBA", (W, H), groen + (255,))
    sch = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sch.alpha_composite(rond((w, h), r, (0, 0, 0, 120)), (x, y + 12))
    bg.alpha_composite(sch.filter(ImageFilter.GaussianBlur(22)))
    p_bg = os.path.join(tmp, "kaart_bg.png"); bg.convert("RGB").save(p_bg)
    mk = rond((w * S, h * S), r * S, (255, 255, 255, 255)).getchannel("A").resize((w, h), Image.LANCZOS)
    p_mk = os.path.join(tmp, "kaart_masker.png"); mk.save(p_mk)
    laag = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    lw_, lh_, ly = lay["label"]; lx = (W - lw_) // 2
    sch = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sch.alpha_composite(rond((lw_, lh_), 30, (0, 0, 0, 110)), (lx, ly + 8))
    laag.alpha_composite(sch.filter(ImageFilter.GaussianBlur(14)))
    label = rond((lw_ * S, lh_ * S), 30 * S, (255, 255, 255, 255)).resize((lw_, lh_), Image.LANCZOS)
    laag.alpha_composite(label, (lx, ly))
    lg = Image.open(os.path.join(mr.ROOT, "logo-hd.png")).convert("RGBA")       # origineel logo voor een lichte achtergrond
    gw = lay["logo_w"]; lg = lg.resize((gw, int(lg.height * gw / lg.width)), Image.LANCZOS)
    laag.alpha_composite(lg, ((W - gw) // 2, ly + (lh_ - lg.height) // 2))
    d = ImageDraw.Draw(laag)
    ay = lay["tekst_cy"] - 106                        # dunne lichtgroene lijn boven de tekst: het motief uit de huisstijl
    d.rectangle([(W - 76) // 2, ay, (W + 76) // 2, ay + 3], fill=mr.ACCENT + (255,))
    for tekst, ty, size, gewicht, tr in lay["regels"]:
        ft = mr.font(size, gewicht); tw = mr.tracked_w(d, tekst, ft, tr)
        mr.draw_tracked(d, (W - tw) / 2, ty, tekst, ft, (255, 255, 255, 235), tr)
    p_kd = os.path.join(tmp, "kaart_kader.png"); laag.save(p_kd)
    return p_bg, p_mk, p_kd


def eindbeeld_kaart_mp4(W, H, lay, pad):
    """Eindbeeld in dezelfde layout: de videokaart wordt een witte kaart met het originele logo, de oproep eronder."""
    from PIL import ImageFilter
    groen = logo_groen()
    x, y, w, h = lay["kaart"]; r = lay["straal"]; S = 2
    basis = Image.new("RGBA", (W, H), groen + (255,))
    sch = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sch.alpha_composite(rond((w, h), r, (0, 0, 0, 120)), (x, y + 12))
    basis.alpha_composite(sch.filter(ImageFilter.GaussianBlur(22)))
    basis.alpha_composite(rond((w * S, h * S), r * S, (255, 255, 255, 255)).resize((w, h), Image.LANCZOS), (x, y))
    lg = Image.open(os.path.join(mr.ROOT, "logo-hd.png")).convert("RGBA")
    lw = int(w * 0.70); lg = lg.resize((lw, int(lg.height * lw / lg.width)), Image.LANCZOS)
    mx, my = x + w // 2, y + h // 2 - 24
    f1, f3 = mr.font(39, 700), mr.font(37, 500)
    l1, l3 = "VRAAG UW GRATIS OPMETING AAN", "mera-rd.be"
    d0 = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    w1, w3 = mr.tracked_w(d0, l1, f1, 4), mr.tracked_w(d0, l3, f3, 3)
    ty = lay["tekst_cy"] - 62
    n = int(round(EIND * FPS))
    tmp = pad + ".tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", *TUSSEN, tmp], stdin=subprocess.PIPE)
    for i in range(n):
        t = i / FPS
        im = basis.copy(); d = ImageDraw.Draw(im)
        a = mr.smooth((t - 0.1) / 0.6)
        if a > 0:
            s_ = 1.04 - 0.04 * mr.ease((t - 0.1) / 1.4)
            l2 = lg.resize((int(lw * s_), int(lg.height * s_)), Image.LANCZOS)
            l2.putalpha(l2.getchannel("A").point(lambda v: int(v * a)))
            im.alpha_composite(l2, (mx - l2.width // 2, my - l2.height // 2))
        q = mr.ease((t - 0.5) / 0.5)
        if q > 0:
            ll = int(110 * q); yy = my + lg.height // 2 + 54
            d.rectangle([mx - ll // 2, yy, mx + ll // 2, yy + 4], fill=groen + (255,))
        rr = mr.smooth((t - 0.55) / 0.5)
        if rr > 0:
            mr.draw_tracked(d, (W - w1) / 2, ty + (1 - rr) * 8, l1, f1, (255, 255, 255, int(255 * rr)), 4)
        r2 = mr.smooth((t - 0.85) / 0.5)
        if r2 > 0:
            mr.draw_tracked(d, (W - w3) / 2, ty + 70, l3, f3, (255, 255, 255, int(235 * r2)), 3)
        p.stdin.write(im.convert("RGB").tobytes())
    p.stdin.close(); p.wait()
    return klaar(tmp, pad)


def maak_kaart(spec, base, fmt, uit):
    W, H = FORMATEN[fmt]; lay = LAYOUT_KAART[fmt]; fi = list(FORMATEN).index(fmt)
    kx, ky, Wv, Hv = lay["kaart"]
    tmp = os.path.join(base, "_tmp_" + spec["naam"].replace(" ", "_").replace("'", "") + "_kaart_" + fmt)
    os.makedirs(tmp, exist_ok=True)
    muziek, bpm = mr.kies_muziek(spec.get("muziek", "auto"), base)
    u = 2 * 60 / (bpm or 92)
    scenes = spec["scenes"]
    bron = os.path.join(base, spec["bron"]) if spec.get("bron") else None
    eenheden = []
    for sc in scenes:
        eenheden += [float(c.get("eenheden", 1)) for c in sc["clips"]] if sc.get("clips") else [2]
    grenzen = [0]
    for e in eenheden:
        grenzen.append(grenzen[-1] + e)
    F = [int(round(g * u * FPS)) for g in grenzen]
    foto_modus = not any(sc.get("clips") for sc in scenes)
    XH = int(round(XF * FPS / 2)) if foto_modus else 0
    segs, idx, scene_start = [], 0, []
    for si, sc in enumerate(scenes):
        scene_start.append(F[idx])
        for c in (sc["clips"] if sc.get("clips") else [sc]):
            a = F[idx] - (XH if idx > 0 else 0)
            n = F[idx + 1] + XH - a
            pad = os.path.join(tmp, f"seg{idx:02d}.mp4")
            if not os.path.exists(pad):
                if "start" in c:
                    clip_seg(os.path.join(base, c["bron"]) if c.get("bron") else bron, c, fi, Wv, Hv, n, pad)
                else:
                    if "still" in c:
                        png = os.path.join(tmp, f"still{idx}.png")
                        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{c['still']:.3f}", "-i", bron, "-frames:v", "1", png])
                        img = cv2.imread(png); cx = c["cx"][fi]; cy = 0.5
                        z0, z1, pan = 1.0, 1.06, (0, 0)
                        vf = f"{KLEUR_VIDEO},setsar=1,format=yuv420p"
                    else:
                        img = laad_foto(os.path.join(base, c["foto"]))
                        f_ = c.get("focus", 0.5); cx = f_[fi] if isinstance(f_, (list, tuple)) else f_
                        cy = c.get("hoogte", 0.5); cy = cy[fi] if isinstance(cy, (list, tuple)) else cy
                        z0, z1, pan = BEWEGING[c.get("beweging") or list(BEWEGING)[idx % 5]]
                        vf = f"format=yuv420p,{mr.GRADE if foto_modus else KLEUR_FOTO},setsar=1"
                    pijp(duw(img, cx, cy, Wv, Hv, n, z0, z1, pan), Wv, Hv, vf, pad)
            segs.append(pad); idx += 1
    scene_start.append(F[-1])
    Tb = F[-1] / FPS
    total = Tb - XE + EIND
    mr.W, mr.H = W, H
    p_bg, p_mk, p_kd = kaart_lagen(W, H, lay, tmp)
    eind = os.path.join(tmp, "eind_kaart.mp4")
    if not os.path.exists(eind):
        eindbeeld_kaart_mp4(W, H, lay, eind)
    ins = sum([["-i", s] for s in segs], [])
    m = len(segs)
    fc = ""
    if XH == 0:
        fc += "".join(f"[{k}:v]" for k in range(m)) + f"concat=n={m}:v=1:a=0,settb=AVTB,fps={FPS},format=yuv420p[b0];"
    else:
        fc += "".join(f"[{k}:v]settb=AVTB,fps={FPS},format=yuv420p[s{k}];" for k in range(m))
        prev = "s0"
        for k in range(1, m):
            nxt = f"x{k}" if k < m - 1 else "b0"
            fc += f"[{prev}][s{k}]xfade=transition=fade:duration={XF}:offset={(F[k] - XH) / FPS:.4f}[{nxt}];"
            prev = nxt
    lus = ["-loop", "1", "-framerate", str(FPS), "-t", f"{Tb + 1:.3f}", "-i"]
    ni = m
    ins += lus + [p_bg] + lus + [p_mk] + lus + [p_kd]
    vign = ",vignette=angle=PI/7" if spec.get("vignet") else ""
    fc += (f"[b0]format=yuv420p{vign}[bv];[{ni + 1}:v]format=gray[mk];[bv][mk]alphamerge[krt];"
           f"[{ni}:v]format=yuv420p[bg];[bg][krt]overlay={kx}:{ky}:eof_action=repeat:format=auto[k1];"
           f"[{ni + 2}:v]format=rgba[kd];[k1][kd]overlay=0:0:eof_action=pass:format=auto[k2];")
    ni += 3; cur = "k2"
    size = lay["tekst"]
    alle = [sc["tekst"] for sc in scenes if sc.get("tekst")]
    dd = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    while size > 40 and not all(dd.textlength(r, font=mr.font(size, 700 if k == 0 else 500)) <= W - 110
                                for regels in alle for k, r in enumerate(regels)):
        size -= 2
    for si, sc in enumerate(scenes):
        S, E = scene_start[si] / FPS, scene_start[si + 1] / FPS
        if si == 0 and spec.get("haak"):
            mov = os.path.join(tmp, "haak.mov")
            bh = haak_mov(spec["haak"], scene_start[1] - scene_start[0], W, mov, band_aan=False, gewicht=700, max_size=lay["haak"])
            ins += ["-i", mov]
            fc += f"[{cur}][{ni}:v]overlay=0:{lay['tekst_cy'] - bh // 2 - 6}:eof_action=pass:format=auto[h];"
            ni += 1; cur = "h"
        if sc.get("tekst"):
            png = os.path.join(tmp, f"tekst{si}.png")
            bh = tekst_png(sc["tekst"], W, size, png, bh=220, band=False, lijn=False, kleur2=(255, 255, 255), schaduw=0.0)
            y = lay["tekst_cy"] - bh // 2
            laatste = si == len(scenes) - 1
            ins += lus + [png]
            uitf = "" if laatste else f",fade=t=out:st={E - 0.42:.3f}:d=0.34:alpha=1"
            fc += (f"[{ni}:v]format=rgba,fade=t=in:st={S + 0.08:.3f}:d=0.36:alpha=1{uitf}[t{si}];"
                   f"[{cur}][t{si}]overlay=x=0:y='{y}+8*pow(1-min(1\\,max(0\\,(t-{S + 0.08:.3f})/0.5))\\,2)':"
                   f"eval=frame:eof_action=pass:format=auto[c{si}];")
            ni += 1; cur = f"c{si}"
    ins += ["-i", eind]
    fc += (f"[{ni}:v]settb=AVTB,fps={FPS},format=yuv420p[e];[{cur}]settb=AVTB,fps={FPS},format=yuv420p[bb];"
           f"[bb][e]xfade=transition=fade:duration={XE}:offset={Tb - XE:.4f},format=yuv420p[v];")
    ni += 1
    a_in, af = mr.audio_args(muziek, total, ni)
    tmp_uit = os.path.join(tmp, "uit.tmp.mp4")
    run(["ffmpeg", "-y", "-loglevel", "error", *ins, *a_in, "-filter_complex", fc + af, "-map", "[v]", "-map", "[a]",
         "-t", f"{total:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
         "-maxrate", "9M", "-bufsize", "18M", "-profile:v", "high", "-colorspace", "bt709", "-color_primaries", "bt709",
         "-color_trc", "bt709", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", tmp_uit])
    klaar(tmp_uit, uit)
    print(uit, f"{total:.1f} s", os.path.basename(muziek) if muziek else "geen muziek", flush=True)



def maak(specpad, uitmap):
    spec = json.load(open(specpad, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(specpad))
    os.makedirs(uitmap, exist_ok=True)
    for fmt in (spec.get("formaten") or list(FORMATEN)):
        functie = maak_kaart if spec.get("layout", "kaart") == "kaart" else maak_formaat
        functie(spec, base, fmt, os.path.join(uitmap, f"{spec['naam']} {fmt}.mp4"))


def strip(inp, uit, n=8):
    info = mr.probe(inp); tmp = tempfile.mkdtemp()
    tegels = []
    for k in range(n):
        t = info["dur"] * (k + 0.5) / n
        f = os.path.join(tmp, f"{k}.jpg")
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", inp, "-frames:v", "1", "-q:v", "3", f])
        im = cv2.imread(f); h = 760; im = cv2.resize(im, (int(im.shape[1] * h / im.shape[0]), h), interpolation=cv2.INTER_AREA)
        tegels.append(im)
    cv2.imwrite(uit, np.hstack(tegels), [cv2.IMWRITE_JPEG_QUALITY, 84])
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "maak":
        maak(sys.argv[2], sys.argv[3])
    elif len(sys.argv) >= 4 and sys.argv[1] == "strip":
        strip(sys.argv[2], sys.argv[3])
    elif not (len(sys.argv) >= 4 and sys.argv[1] == "paneel"):
        print(__doc__)


# ---------- layout "paneel": beeld en mensen bovenaan, licht infoblad eronder (logo, kop, drie troeven) ----------
# Groen alleen als accent. Tekst blijft boven de knop van de advertentie (Reels: vanaf ongeveer 73% van de hoogte).

LICHT, DONKER, GRIJS_T = (248, 247, 243), (26, 30, 27), (96, 102, 98)
LAYOUT_PANEEL = {
    "9x16": {"venster": 880, "blad": (844, 1404), "mx": 74, "logo": (896, 252), "kop_y": 1000, "kop_max": 62,
             "punt_y": 1192, "punt_h": 54, "punt_f": 33, "label_y": None, "sfeer": 1356},
    "4x5": {"venster": 770, "blad": (734, 1400), "mx": 72, "logo": (784, 252), "kop_y": 888, "kop_max": 62,
            "punt_y": 1078, "punt_h": 54, "punt_f": 33, "label_y": 1256, "sfeer": None},
}


def vinkje(d_px, kleur):
    """Rond groen bolletje met wit vinkje."""
    S = 4; n = d_px * S
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse([0, 0, n - 1, n - 1], fill=kleur + (255,))
    pts = [(0.27 * n, 0.52 * n), (0.44 * n, 0.68 * n), (0.74 * n, 0.34 * n)]
    d.line(pts, fill=(255, 255, 255, 255), width=int(0.105 * n), joint="curve")
    r = int(0.052 * n)
    for px, py in (pts[0], pts[2]):
        d.ellipse([px - r, py - r, px + r, py + r], fill=(255, 255, 255, 255))
    return im.resize((d_px, d_px), Image.LANCZOS)


def paneel_lagen(W, H, lay, kop, punten, tmp, eind=False):
    """Vaste laag (blad met schaduw, logo, kop, accent, label) en één strook per troef."""
    from PIL import ImageFilter
    groen = logo_groen(); mx = lay["mx"]; S = 2
    by0, by1 = lay["blad"]; r = 44
    laag = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sch = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sch.alpha_composite(rond((W, by1 - by0), r, (0, 0, 0, 105)), (0, by0 - 10))
    laag.alpha_composite(sch.filter(ImageFilter.GaussianBlur(20)))
    blad = rond((W * S, (by1 - by0) * S), r * S, LICHT + (255,)).resize((W, by1 - by0), Image.LANCZOS)
    laag.alpha_composite(blad, (0, by0))
    d = ImageDraw.Draw(laag)
    ly, lw = lay["logo"]
    if not eind:
        lg = Image.open(os.path.join(mr.ROOT, "logo-hd.png")).convert("RGBA")
        lg = lg.resize((lw, int(lg.height * lw / lg.width)), Image.LANCZOS)
        laag.alpha_composite(lg, (mx, ly))
        fu = mr.font(29, 600); tu = "mera-rd.be"; wu = mr.tracked_w(d, tu, fu, 1.5)
        mr.draw_tracked(d, W - mx - wu, ly + lg.height // 2 - 17, tu, fu, GRIJS_T + (255,), 1.5)
    # kop: eerste regel licht, tweede regel vet in het groen van het logo
    k1, k2 = kop[0].upper(), kop[1].upper()
    size = lay["kop_max"]
    while size > 40:
        f1, f2 = mr.font(size, 300), mr.font(size, 800)
        if max(mr.tracked_w(d, k1, f1, size * 0.02), mr.tracked_w(d, k2, f2, size * 0.01)) <= W - 2 * mx:
            break
        size -= 2
    f1, f2 = mr.font(size, 300), mr.font(size, 800)
    ky = lay["kop_y"]
    mr.draw_tracked(d, mx - 2, ky, k1, f1, DONKER + (255,), size * 0.02)
    mr.draw_tracked(d, mx - 2, ky + int(size * 1.16), k2, f2, groen + (255,), size * 0.01)
    ay = ky + int(size * 2.42) + 16
    d.rounded_rectangle([mx, ay, mx + 92, ay + 7], radius=3, fill=groen + (255,))
    if lay.get("label_y") and not eind:
        fl = mr.font(30, 600); tl = "Vraag uw gratis opmeting aan"; wl = d.textlength(tl, font=fl)
        yl = lay["label_y"]
        d.rounded_rectangle([mx, yl, mx + wl + 68, yl + 66], radius=16, fill=groen + (255,))
        d.text((mx + 34, yl + 13), tl, font=fl, fill=(255, 255, 255, 255))
    p_blad = os.path.join(tmp, "blad_eind.png" if eind else "blad.png"); laag.save(p_blad)
    stroken = []
    pf = lay["punt_f"]
    while pf > 26 and any(d.textlength(t, font=mr.font(pf, 500)) > W - 2 * mx - 58 for t in punten):
        pf -= 1
    fp = mr.font(pf, 500); ph = lay["punt_h"]; vk = vinkje(36, groen)
    for i, t in enumerate(punten):
        st = Image.new("RGBA", (W, ph), (0, 0, 0, 0)); ds = ImageDraw.Draw(st)
        st.alpha_composite(vk, (mx, (ph - 36) // 2))
        ds.text((mx + 56, (ph - pf) // 2 - 6), t, font=fp, fill=DONKER + (255,))
        p = os.path.join(tmp, f"punt{'e' if eind else ''}{i}.png"); st.save(p); stroken.append(p)
    return p_blad, stroken


def venster_beeld(c, base, bron, fi, Wv, Hv):
    """Eén stilstaand beeld voor het venster: uit een foto of uit een bronvideo (tijd), met dezelfde uitsnederegels als de video."""
    if c.get("foto"):
        img = laad_foto(os.path.join(base, c["foto"]))
    else:
        b = os.path.join(base, c["bron"]) if c.get("bron") else bron
        png = tempfile.mktemp(suffix=".png")
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{float(c['tijd']):.3f}", "-i", b, "-frames:v", "1", png])
        img = cv2.imread(png); os.remove(png)
    ih, iw = img.shape[:2]
    z = c.get("zoom", 1.0); z = z[fi] if isinstance(z, (list, tuple)) else z
    if iw / ih > Wv / Hv:
        ch = ih / z; cw = ch * Wv / Hv
        cx = c.get("cx", c.get("focus", 0.5)); cx = cx[fi] if isinstance(cx, (list, tuple)) else cx
        cy = c.get("hoogte", 0.5); cy = cy[fi] if isinstance(cy, (list, tuple)) else cy
        x0 = min(max(0, cx * iw - cw / 2), iw - cw); y0 = min(max(0, cy * ih - ch / 2), ih - ch)
    else:
        cw = iw / z; ch = cw * Hv / Wv
        cx = c.get("cx", c.get("focus", 0.5)); cx = cx[fi] if isinstance(cx, (list, tuple)) else cx
        x0 = min(max(0, cx * iw - cw / 2), iw - cw)
        y0 = c.get("y0"); y0 = y0[fi] if isinstance(y0, (list, tuple)) else y0
        if y0 is None:
            cy = c.get("hoogte", 0.5); cy = cy[fi] if isinstance(cy, (list, tuple)) else cy
            y0 = cy * ih - ch / 2
        y0 = min(max(0, y0), ih - ch)
        if c.get("onder"):
            y0 = max(0, min(y0, int(c["onder"]) - ch))
    x0, y0, cw, ch = int(x0), int(y0), int(cw), int(ch)
    uit = cv2.resize(img[y0:y0 + ch, x0:x0 + cw], (Wv, Hv), interpolation=cv2.INTER_AREA if cw > Wv else cv2.INTER_CUBIC)
    return uit


def beeld_paneel(spec, base, fmt, uit):
    """Eenmalige advertentieafbeelding (jpg) in de paneelstijl."""
    W, H = FORMATEN[fmt]; lay = LAYOUT_PANEEL[fmt]; fi = list(FORMATEN).index(fmt)
    tmp = tempfile.mkdtemp(prefix="beeld")
    Hv = lay["venster"]
    bron = os.path.join(base, spec["bron"]) if spec.get("bron") else None
    v = venster_beeld(spec["beeld"], base, bron, fi, W, Hv)
    v = cv2.convertScaleAbs(v, alpha=1.04, beta=-2)
    canvas = np.zeros((H, W, 3), np.uint8); canvas[:] = (15, 16, 14)
    canvas[:Hv] = v
    if lay["sfeer"]:
        sh = H - lay["sfeer"]
        sf = cv2.resize(v[Hv // 2:], (W, sh), interpolation=cv2.INTER_AREA)
        sf = cv2.GaussianBlur(sf, (0, 0), 30); sf = (sf * 0.55).astype(np.uint8)
        canvas[lay["sfeer"]:] = sf
    im = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)).convert("RGBA")
    p_blad, stroken = paneel_lagen(W, H, lay, spec["kop"], spec["punten"], tmp)
    im.alpha_composite(Image.open(p_blad))
    for i, p in enumerate(stroken):
        im.alpha_composite(Image.open(p), (0, lay["punt_y"] + i * lay["punt_h"]))
    im.convert("RGB").save(uit, quality=93, subsampling=0)
    shutil.rmtree(tmp, ignore_errors=True)
    print(uit, flush=True)


def eindbeeld_paneel_mp4(W, H, lay, tmp, pad):
    """Eindbeeld: groot origineel logo in het venster, oproep op het blad."""
    groen = logo_groen(); Hv = lay["venster"]
    p_blad, _ = paneel_lagen(W, H, lay, ["Vraag uw", "gratis opmeting aan."], [], tmp, eind=True)
    blad = Image.open(p_blad)
    basis = Image.new("RGBA", (W, H), (15, 16, 14, 255))
    basis.alpha_composite(Image.new("RGBA", (W, Hv), (255, 255, 255, 255)))
    lg = Image.open(os.path.join(mr.ROOT, "logo-hd.png")).convert("RGBA")
    lw = 640; lg = lg.resize((lw, int(lg.height * lw / lg.width)), Image.LANCZOS)
    mxc, myc = W // 2, (lay["blad"][0]) // 2 + 6
    mx = lay["mx"]
    size_ref = lay["kop_max"]
    yb = lay["kop_y"] + int(size_ref * 2.42) + 40
    f1, f2 = mr.font(34, 500), mr.font(40, 700)
    n = int(round(EIND * FPS))
    t_pad = pad + ".tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", *TUSSEN, t_pad], stdin=subprocess.PIPE)
    for i in range(n):
        t = i / FPS
        im = basis.copy()
        a = mr.smooth((t - 0.1) / 0.6)
        if a > 0:
            s_ = 1.04 - 0.04 * mr.ease((t - 0.1) / 1.4)
            l2 = lg.resize((int(lw * s_), int(lg.height * s_)), Image.LANCZOS)
            l2.putalpha(l2.getchannel("A").point(lambda v: int(v * a)))
            im.alpha_composite(l2, (mxc - l2.width // 2, myc - l2.height // 2))
        im.alpha_composite(blad)
        d = ImageDraw.Draw(im)
        r1 = mr.smooth((t - 0.6) / 0.5)
        if r1 > 0:
            d.text((mx, yb + (1 - r1) * 8), "Gratis, aan huis en zonder verplichtingen.", font=f1, fill=DONKER + (int(255 * r1),))
        r2 = mr.smooth((t - 0.9) / 0.5)
        if r2 > 0:
            d.text((mx, yb + 62), "mera-rd.be", font=f2, fill=groen + (int(255 * r2),))
        p.stdin.write(im.convert("RGB").tobytes())
    p.stdin.close(); p.wait()
    return klaar(t_pad, pad)


def maak_paneel(spec, base, fmt, uit):
    W, H = FORMATEN[fmt]; lay = LAYOUT_PANEEL[fmt]; fi = list(FORMATEN).index(fmt)
    Wv, Hv = W, lay["venster"]
    tmp = os.path.join(base, "_tmp_" + spec["naam"].replace(" ", "_").replace("'", "") + "_paneel_" + fmt)
    os.makedirs(tmp, exist_ok=True)
    muziek, bpm = mr.kies_muziek(spec.get("muziek", "auto"), base)
    u = 2 * 60 / (bpm or 92)
    scenes = spec["scenes"]
    bron = os.path.join(base, spec["bron"]) if spec.get("bron") else None
    eenheden = []
    for sc in scenes:
        eenheden += [float(c.get("eenheden", 1)) for c in sc["clips"]] if sc.get("clips") else [2]
    grenzen = [0]
    for e in eenheden:
        grenzen.append(grenzen[-1] + e)
    F = [int(round(g * u * FPS)) for g in grenzen]
    foto_modus = not any(sc.get("clips") for sc in scenes)
    XH = int(round(XF * FPS / 2)) if foto_modus else 0
    segs, idx = [], 0
    for sc in scenes:
        for c in (sc["clips"] if sc.get("clips") else [sc]):
            a = F[idx] - (XH if idx > 0 else 0)
            n = F[idx + 1] + XH - a
            pad = os.path.join(tmp, f"seg{idx:02d}.mp4")
            if not os.path.exists(pad):
                if "start" in c:
                    clip_seg(os.path.join(base, c["bron"]) if c.get("bron") else bron, c, fi, Wv, Hv, n, pad)
                else:
                    mr.W, mr.H = Wv, Hv
                    if "still" in c:
                        png = os.path.join(tmp, f"still{idx}.png")
                        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{c['still']:.3f}", "-i", bron, "-frames:v", "1", png])
                        img = cv2.imread(png); cx = c["cx"][fi]; cy = 0.5
                        z0, z1, pan = 1.0, 1.06, (0, 0)
                        vf = f"{KLEUR_VIDEO},setsar=1,format=yuv420p"
                    else:
                        img = laad_foto(os.path.join(base, c["foto"]))
                        f_ = c.get("focus", 0.5); cx = f_[fi] if isinstance(f_, (list, tuple)) else f_
                        cy = c.get("hoogte", 0.5); cy = cy[fi] if isinstance(cy, (list, tuple)) else cy
                        z0, z1, pan = BEWEGING[c.get("beweging") or list(BEWEGING)[idx % 5]]
                        vf = f"format=yuv420p,{KLEUR_FOTO},setsar=1"
                    pijp(duw(img, cx, cy, Wv, Hv, n, z0, z1, pan), Wv, Hv, vf, pad)
            segs.append(pad); idx += 1
    Tb = F[-1] / FPS
    total = Tb - XE + EIND
    mr.W, mr.H = W, H
    p_blad, stroken = paneel_lagen(W, H, lay, spec["kop"], spec["punten"], tmp)
    eind = os.path.join(tmp, "eind_paneel.mp4")
    if not os.path.exists(eind):
        eindbeeld_paneel_mp4(W, H, lay, tmp, eind)
    ins = sum([["-i", s] for s in segs], [])
    m = len(segs)
    fc = ""
    if XH == 0:
        fc += "".join(f"[{k}:v]" for k in range(m)) + f"concat=n={m}:v=1:a=0,settb=AVTB,fps={FPS},format=yuv420p[b0];"
    else:
        fc += "".join(f"[{k}:v]settb=AVTB,fps={FPS},format=yuv420p[s{k}];" for k in range(m))
        prev = "s0"
        for k in range(1, m):
            nxt = f"x{k}" if k < m - 1 else "b0"
            fc += f"[{prev}][s{k}]xfade=transition=fade:duration={XF}:offset={(F[k] - XH) / FPS:.4f}[{nxt}];"
            prev = nxt
    lus = ["-loop", "1", "-framerate", str(FPS), "-t", f"{Tb + 1:.3f}", "-i"]
    ni = m
    fc += f"color=c=0x0F100E:s={W}x{H}:r={FPS}:d={Tb + 1:.3f},format=yuv420p[cv];"
    if lay["sfeer"]:
        sh = H - lay["sfeer"]
        fc += (f"[b0]split[v0][v1];[v1]crop={Wv}:{Hv // 2}:0:{Hv // 2},scale={W // 4}:{sh // 4},gblur=sigma=9,"
               f"scale={W}:{sh}:flags=bilinear,eq=brightness=-0.16:saturation=0.85[sf];"
               f"[cv][v0]overlay=0:0:eof_action=repeat[k0];[k0][sf]overlay=0:{lay['sfeer']}:eof_action=repeat[k1];")
    else:
        fc += "[cv][b0]overlay=0:0:eof_action=repeat[k1];"
    ins += lus + [p_blad]
    fc += f"[{ni}:v]format=rgba[bl];[k1][bl]overlay=0:0:eof_action=pass:format=auto[k2];"
    ni += 1; cur = "k2"
    for i, p in enumerate(stroken):
        st = 0.35 + 0.28 * i
        y = lay["punt_y"] + i * lay["punt_h"]
        ins += lus + [p]
        fc += (f"[{ni}:v]format=rgba,fade=t=in:st={st:.2f}:d=0.4:alpha=1[p{i}];"
               f"[{cur}][p{i}]overlay=x='-16*pow(1-min(1\\,max(0\\,(t-{st:.2f})/0.5))\\,2)':y={y}:"
               f"eval=frame:eof_action=pass:format=auto[q{i}];")
        ni += 1; cur = f"q{i}"
    ins += ["-i", eind]
    fc += (f"[{ni}:v]settb=AVTB,fps={FPS},format=yuv420p[e];[{cur}]settb=AVTB,fps={FPS},format=yuv420p[bb];"
           f"[bb][e]xfade=transition=fade:duration={XE}:offset={Tb - XE:.4f},format=yuv420p[v];")
    ni += 1
    a_in, af = mr.audio_args(muziek, total, ni)
    tmp_uit = os.path.join(tmp, "uit.tmp.mp4")
    run(["ffmpeg", "-y", "-loglevel", "error", *ins, *a_in, "-filter_complex", fc + af, "-map", "[v]", "-map", "[a]",
         "-t", f"{total:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
         "-maxrate", "9M", "-bufsize", "18M", "-profile:v", "high", "-colorspace", "bt709", "-color_primaries", "bt709",
         "-color_trc", "bt709", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", tmp_uit])
    klaar(tmp_uit, uit)
    print(uit, f"{total:.1f} s", os.path.basename(muziek) if muziek else "geen muziek", flush=True)


def maak2(specpad, uitmap):
    """Video of afbeelding in de paneelstijl; spec met "beeld" = afbeelding, met "scenes" = video."""
    spec = json.load(open(specpad, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(specpad))
    os.makedirs(uitmap, exist_ok=True)
    for fmt in (spec.get("formaten") or list(FORMATEN)):
        if spec.get("beeld"):
            beeld_paneel(spec, base, fmt, os.path.join(uitmap, f"{spec['naam']} {fmt}.jpg"))
        else:
            maak_paneel(spec, base, fmt, os.path.join(uitmap, f"{spec['naam']} {fmt}.mp4"))


if __name__ == "__main__" and len(sys.argv) >= 4 and sys.argv[1] == "paneel":
    maak2(sys.argv[2], sys.argv[3])
