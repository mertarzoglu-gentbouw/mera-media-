#!/usr/bin/env python3
"""Mera – advertentievideo's voor Meta (Facebook en Instagram) in 9:16 en 4:5.

  python3 mera_ad.py maak spec.json uitmap        maakt <naam> 9x16.mp4 en <naam> 4x5.mp4
  python3 mera_ad.py strip video.mp4 strip.jpg    8 beelden ter controle

Huisstijl uit tools/mera_reel.py (Montserrat, merkgroen, origineel logo, eigen Mera-muziek).
Verschil met een gewone reel: sterke haak in de eerste seconden, ondertitels die zonder geluid
leesbaar zijn, tekst binnen de veilige zone van Reels en Stories, eindbeeld met de oproep.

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


def haak_mov(regels, n, W, pad):
    """Haak in kapitalen met ruime spatiëring, letter per letter; al leesbaar vanaf het eerste beeld."""
    regels = [r.upper() for r in regels]
    d0 = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    size = 96
    while size > 56:
        ft = mr.font(size, 500); tr = size * 0.13
        if max(mr.tracked_w(d0, r, ft, tr) for r in regels) <= W - 150:
            break
        size -= 4
    ft = mr.font(size, 500); tr = size * 0.13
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
        bg = Image.new("RGBA", (W, bh), (0, 0, 0, 255)); bg.putalpha(band.point(lambda v: int(v * a))); im.alpha_composite(bg)
        laag = Image.new("RGBA", (W, bh), (0, 0, 0, 0)); d = ImageDraw.Draw(laag)
        lw = int(96 * mr.ease((t + 0.1) / 0.6))
        d.rectangle([(W - lw) // 2, y0 - 40, (W + lw) // 2, y0 - 37], fill=mr.ACCENT + (int(255 * fo),))
        for j, r in enumerate(regels):
            tw = mr.tracked_w(d, r, ft, tr)
            st = 0.5 * j
            alphas = [mr.smooth((t - st - 0.026 * k + 0.16) / 0.38) * fo for k in range(len(r))]
            rise = (1 - mr.smooth((t - st + 0.15) / 0.7)) * 14
            mr.draw_tracked(d, (W - tw) / 2, y0 + j * lh + rise, r, ft, (255, 255, 255, 255), tr, alphas)
        im.alpha_composite(mr.met_schaduw(laag, 0.55, 10))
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
        vf = f"{snij},scale={Wz}:{Hz}:flags=lanczos,crop={W}:{H}:{(Wz - W) // 2}:{int((Hz - H) * cy)}"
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
    balk = spec.get("balk")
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


def maak(specpad, uitmap):
    spec = json.load(open(specpad, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(specpad))
    os.makedirs(uitmap, exist_ok=True)
    for fmt in (spec.get("formaten") or list(FORMATEN)):
        maak_formaat(spec, base, fmt, os.path.join(uitmap, f"{spec['naam']} {fmt}.mp4"))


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
    else:
        print(__doc__)
