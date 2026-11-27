#!/usr/bin/env python3
"""Mera – reels met een luxe, rustige uitstraling (1080x1920, 30 fps, muziek op de beat).

  python3 tools/mera_reel.py analyse <map> sheet.jpg     contactsheet: video's met tijdstippen, foto's genummerd
  python3 tools/mera_reel.py maak spec.json reel.mp4      de reel
  python3 tools/mera_reel.py strip reel.mp4 strip.jpg     8 beelden uit de reel om te controleren
  python3 tools/mera_reel.py muziek in.mp4 uit.mp4        Mera-muziek onder een bestaande video

spec.json (paden relatief t.o.v. spec.json):
{"hook": "Realisaties",                     1 tot 3 woorden
 "sub": "Ramen en deuren op maat",          optioneel, max. 5 woorden
 "muziek": "auto",                          "auto" (eigen luxe Mera-tracks), pad (bpm in de naam) of "geen"
 "clips": [
   {"file": "a.mp4", "start": 3.2, "dur": 3, "text": "Plaatsing"},
   {"file": "b.jpg", "dur": 3, "beweging": "pan-rechts"}]}
Per clip optioneel: speed (0.5-4; 60 fps-beelden krijgen standaard 0.6 = vertraagd), focus (0 links … 1 rechts),
beweging (in, uit, pan-links, pan-rechts, omhoog; standaard afwisselend), fit "blur", stab false, zoom (0-0.12).
Stijl: dunne Montserrat met ruime letterafstand, filmische kleur, zachte overgangen, logo klein bovenaan, stijlvolle outro.
"""
import glob, json, math, os, re, shutil, subprocess, sys, tempfile, datetime
from PIL import Image, ImageDraw, ImageFilter, ImageOps

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mera_media as mm  # noqa: E402

W, H, FPS = 1080, 1920, 30
ROOT = mm.ROOT
LOGO_WIT = os.path.join(ROOT, "logo-wit-hd.png")
WIT, BG = (255, 255, 255), (12, 13, 12)
ACCENT = (126, 178, 96)          # lichter merkgroen voor dunne lijnen op donker beeld
CREME = (236, 232, 222)
OUTRO, XF = 3.8, 0.6             # outro-duur, duur van elke overvloeier
XH = int(round(XF * FPS / 2))    # halve overvloeier in frames
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p"]
GRADE = ("hqdn3d=1.2:1.2:4:4,"
         "eq=contrast=1.05:saturation=0.9,"
         "curves=all='0/0.025 0.22/0.2 0.6/0.62 0.88/0.865 1/0.965',"
         "colorbalance=rs=-0.02:bs=0.035:rm=0.01:bm=-0.01:rh=0.035:gh=0.01:bh=-0.03,"
         "unsharp=5:5:0.35:5:5:0,vignette=angle=PI/6,noise=alls=3:allf=t")
IMG = (".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp")
VID = (".mp4", ".mov", ".m4v", ".avi", ".mkv", ".3gp", ".mts")
BEWEGINGEN = ["in", "pan-rechts", "uit", "pan-links", "omhoog"]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("ffmpeg-fout:\n" + r.stderr[-2000:])
    return r


FILTERS = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
HAS = {k: f" {k} " in FILTERS for k in ("vidstabdetect", "zscale", "tonemap", "vignette", "colorbalance", "noise")}
for k, frag in [("colorbalance", r"colorbalance=[^,]*,"), ("vignette", r",vignette=[^,]*"), ("noise", r",noise=[^,]*")]:
    if not HAS[k]:
        GRADE = re.sub(frag, "", GRADE)


def probe(p):
    o = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", p],
                                  capture_output=True, text=True).stdout or "{}")
    v = next((s for s in o.get("streams", []) if s.get("codec_type") == "video"), None)
    if not v:
        return None
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        rot = int(sd.get("rotation", rot) or 0)
    rot = int(v.get("tags", {}).get("rotate", rot) or rot)
    if abs(rot) % 180 == 90:
        w, h = h, w
    dur = float(v.get("duration") or o.get("format", {}).get("duration") or 0)
    try:
        a, b = v.get("avg_frame_rate", "30/1").split("/"); fps = float(a) / float(b)
    except Exception:
        fps = 30.0
    return {"w": w, "h": h, "dur": dur, "fps": fps, "trc": v.get("color_transfer", "")}


def sdr(info):
    if info["trc"] in ("arib-std-b67", "smpte2084") and HAS["zscale"] and HAS["tonemap"]:
        return ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
                "zscale=t=bt709:m=bt709:r=tv,format=yuv420p,")
    return "format=yuv420p,"


def load_img(p):
    if p.lower().endswith((".heic", ".heif")):
        try:
            import pillow_heif
        except ImportError:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "pillow-heif"])
            import pillow_heif
        pillow_heif.register_heif_opener()
    return ImageOps.exif_transpose(Image.open(p)).convert("RGB")


def font(size, w):
    return mm.f(size, w)


def ease(x):
    return mm.ease(x)


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def tracked_w(d, tekst, ft, tr):
    return sum(d.textlength(c, font=ft) for c in tekst) + tr * max(0, len(tekst) - 1)


def draw_tracked(d, x, y, tekst, ft, kleur, tr, alphas=None):
    for k, c in enumerate(tekst):
        a = 1.0 if alphas is None else alphas[k]
        if a > 0:
            d.text((x, y), c, font=ft, fill=kleur[:3] + (int(kleur[3] * a),))
        x += d.textlength(c, font=ft) + tr


def met_schaduw(laag, kracht=0.55, blur=9):
    sch = Image.new("RGBA", laag.size, (0, 0, 0, 0))
    sch.putalpha(laag.getchannel("A").point(lambda v: int(v * kracht)))
    sch = sch.filter(ImageFilter.GaussianBlur(blur))
    sch.alpha_composite(laag)
    return sch


# ---------- tekstanimaties (RGBA-frames als .mov met alfa) ----------

def write_mov(frames_fn, n, size, path):
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s",
                          f"{size[0]}x{size[1]}", "-r", str(FPS), "-i", "-", "-c:v", "qtrle", path], stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(frames_fn(i / FPS).tobytes())
    p.stdin.close(); p.wait()


def zachte_band(h, maxa):
    band = Image.new("L", (1, h))
    for y in range(h):
        x = abs(y - h / 2) / (h / 2)
        band.putpixel((0, y), int(maxa * (0.5 + 0.5 * math.cos(math.pi * min(1, x)))))
    return band.resize((W, h))


def hook_mov(titel, sub, n, lead, path):
    """Titel in dunne letters met ruime spatiëring, letter per letter; groene lijn; ondertitel in kapitalen."""
    titel, sub = titel.upper(), (sub or "").upper()
    d0 = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    size = 104
    while size > 56:
        ft = font(size, 300); tr = size * 0.24
        if tracked_w(d0, titel, ft, tr) <= W - 160:
            break
        size -= 4
    ft = font(size, 300); tr = size * 0.24
    fs = font(31, 450); trs = 31 * 0.26
    tw = tracked_w(d0, titel, ft, tr)
    sw = tracked_w(d0, sub, fs, trs) if sub else 0
    bh = 1000
    band = zachte_band(bh, 120)
    cy = bh // 2 - 20
    dur = n / FPS
    uit = dur - lead - XF / 2 - 0.45

    def frame(t):
        t -= lead
        im = Image.new("RGBA", (W, bh), (0, 0, 0, 0))
        fo = 1 - smooth((t - uit) / 0.45) if t > uit else 1.0
        a = smooth(t / 0.6) * fo
        if a > 0:
            bg = Image.new("RGBA", (W, bh), (0, 0, 0, 255)); bg.putalpha(band.point(lambda v: int(v * a)))
            im.alpha_composite(bg)
        laag = Image.new("RGBA", (W, bh), (0, 0, 0, 0)); d = ImageDraw.Draw(laag)
        p = ease((t - 0.1) / 0.8)
        if p > 0:
            lw = int(96 * p)
            d.rectangle([(W - lw) // 2, cy - size // 2 - 46, (W + lw) // 2, cy - size // 2 - 43], fill=ACCENT + (int(255 * fo),))
        alphas = [smooth((t - 0.25 - 0.045 * k) / 0.55) * fo for k in range(len(titel))]
        rise = (1 - smooth((t - 0.25) / 0.9)) * 18
        draw_tracked(d, (W - tw) / 2, cy - size // 2 - 8 + rise, titel, ft, WIT + (255,), tr, alphas)
        if sub:
            q = smooth((t - 0.75) / 0.7) * fo
            if q > 0:
                draw_tracked(d, (W - sw) / 2, cy + size // 2 + 34 + (1 - q) * 10, sub, fs, CREME + (255,), trs, [q] * len(sub))
        im.alpha_composite(met_schaduw(laag, 0.5, 10))
        return im

    write_mov(frame, n, (W, bh), path)
    return 0, (H - bh) // 2 - 70


def lower_mov(tekst, n, lead, path):
    """Onderschrift linksonder: dunne groene lijn tekent zich, tekst in kapitalen komt rustig op."""
    tekst = tekst.upper()
    ft = font(40, 400); tr = 40 * 0.3
    d0 = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    tw = tracked_w(d0, tekst, ft, tr)
    bw, bh = int(tw) + 220, 220
    dur = n / FPS
    uit = dur - lead - XF / 2 - 0.4
    x, y = 84, 110

    def frame(t):
        t -= lead
        laag = Image.new("RGBA", (bw, bh), (0, 0, 0, 0)); d = ImageDraw.Draw(laag)
        fo = 1 - smooth((t - uit) / 0.4) if t > uit else 1.0
        p = ease((t - 0.2) / 0.7)
        if p > 0:
            d.rectangle([x, y - 30, x + int(64 * p), y - 28], fill=ACCENT + (int(255 * fo),))
        q = smooth((t - 0.45) / 0.7) * fo
        if q > 0:
            draw_tracked(d, x + (1 - q) * 14, y, tekst, ft, WIT + (255,), tr, [q] * len(tekst))
        return met_schaduw(laag, 0.6, 8)

    write_mov(frame, n, (bw, bh), path)
    return 0, 1250


def kader_png(path):
    """Vaste laag over de beelden: zacht verloop boven en onder + klein logo bovenaan in het midden."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = Image.new("L", (1, H))
    for y in range(H):
        top = max(0.0, 1 - y / 330) ** 1.6 * 70
        bot = max(0.0, (y - 1180) / (H - 1180)) ** 1.5 * 135
        g.putpixel((0, y), int(min(255, top + bot)))
    zw = Image.new("RGBA", (W, H), (0, 0, 0, 255)); zw.putalpha(g.resize((W, H))); im.alpha_composite(zw)
    lg = Image.open(LOGO_WIT).convert("RGBA")
    lw = 190; lg = lg.resize((lw, int(lg.height * lw / lg.width)), Image.LANCZOS)
    lg.putalpha(lg.getchannel("A").point(lambda v: int(v * 0.92)))
    laag = Image.new("RGBA", (W, H), (0, 0, 0, 0)); laag.alpha_composite(lg, ((W - lw) // 2, 120))
    im.alpha_composite(met_schaduw(laag, 0.45, 8))
    im.save(path)


def outro_mp4(path):
    lg = Image.open(LOGO_WIT).convert("RGBA")
    lw = 600; lg = lg.resize((lw, int(lg.height * lw / lg.width)), Image.LANCZOS)
    n = int(OUTRO * FPS)
    f1, f2, f3 = font(30, 400), font(25, 350), font(40, 300)
    l1, l2, l3 = "GRATIS OPMETING AAN HUIS", "ZONDER VERPLICHTINGEN", "mera-rd.be"
    d0 = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    w1, w2, w3 = tracked_w(d0, l1, f1, 9), tracked_w(d0, l2, f2, 8), tracked_w(d0, l3, f3, 6)
    ly = 760
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-vf", "noise=alls=2:allf=t" if HAS["noise"] else "null", *ENC, path],
                         stdin=subprocess.PIPE)
    hoeken = [(170, 520), (910, 520), (910, 1400), (170, 1400), (170, 520)]
    omtrek = 2 * ((910 - 170) + (1400 - 520))
    for i in range(n):
        t = i / FPS
        im = Image.new("RGBA", (W, H), BG + (255,)); d = ImageDraw.Draw(im)
        todo = omtrek * ease(t / 1.8)
        for a_, b_ in zip(hoeken, hoeken[1:]):  # dun raamkader, het motief uit de huisstijl
            l = abs(b_[0] - a_[0]) + abs(b_[1] - a_[1]); f_ = min(1, max(0, todo / l)); todo -= l
            if f_ > 0:
                d.line([a_, (a_[0] + (b_[0] - a_[0]) * f_, a_[1] + (b_[1] - a_[1]) * f_)], fill=(40, 44, 41), width=2)
        a = smooth((t - 0.2) / 0.9)
        if a > 0:
            s = 1.04 - 0.04 * ease((t - 0.2) / 1.6)
            l2_ = lg.resize((int(lw * s), int(lg.height * s)), Image.LANCZOS)
            l2_.putalpha(l2_.getchannel("A").point(lambda v: int(v * a)))
            im.alpha_composite(l2_, ((W - l2_.width) // 2, ly + (lg.height - l2_.height) // 2))
        d = ImageDraw.Draw(im)
        y = ly + lg.height + 100
        q = ease((t - 0.8) / 0.7)
        if q > 0:
            ll = int(80 * q); d.rectangle([(W - ll) // 2, y - 46, (W + ll) // 2, y - 44], fill=ACCENT)
        r = smooth((t - 1.0) / 0.7)
        if r > 0:
            draw_tracked(d, (W - w1) / 2, y, l1, f1, WIT + (int(255 * r),), 9)
            draw_tracked(d, (W - w2) / 2, y + 52, l2, f2, (170, 174, 170, int(255 * r)), 8)
        r2 = smooth((t - 1.4) / 0.7)
        if r2 > 0:
            draw_tracked(d, (W - w3) / 2, y + 150, l3, f3, ACCENT + (int(255 * r2),), 6)
        p.stdin.write(im.convert("RGB").tobytes())
    p.stdin.close(); p.wait()


# ---------- clips ----------

def beweging_pos(soort, x):
    """(zoom, fx, fy) voor voortgang x in [0,1]; fx/fy = positie van de uitsnede (0-1). Bijna lineair = rustig."""
    x = 0.75 * x + 0.25 * (0.5 - 0.5 * math.cos(math.pi * x))
    return {"in": (1 + 0.07 * x, 0.5, 0.5), "uit": (1.07 - 0.07 * x, 0.5, 0.5),
            "pan-rechts": (1.08, 0.15 + 0.7 * x, 0.5), "pan-links": (1.08, 0.85 - 0.7 * x, 0.5),
            "omhoog": (1.07, 0.5, 0.8 - 0.6 * x)}.get(soort, (1 + 0.07 * x, 0.5, 0.5))


def photo_frames(c, n, soort):
    im = load_img(c["file"]); iw, ih = im.size
    if c.get("fit") == "blur" and iw > ih:
        bg = ImageOps.fit(im, (W, H)).filter(ImageFilter.GaussianBlur(40)).point(lambda v: int(v * 0.75))
        fg = im.resize((W, int(ih * W / iw)), Image.LANCZOS)
        bg.paste(fg, (0, (H - fg.height) // 2)); im, iw, ih = bg, W, H
    focus = c.get("focus")
    zmax = 1.1
    s0 = max(W / iw, H / ih) * zmax
    big = im.resize((int(iw * s0) + 2, int(ih * s0) + 2), Image.LANCZOS)
    bw, bh = big.size
    for k in range(n):
        z, fx, fy = beweging_pos(soort, k / max(1, n - 1))
        if focus is not None and soort not in ("pan-links", "pan-rechts"):
            fx = float(focus)
        cw, ch = min(bw, W * zmax / z), min(bh, H * zmax / z)
        cx, cy = (bw - cw) * fx, (bh - ch) * fy
        sx = cw / W
        yield big.transform((W, H), Image.AFFINE, (sx, 0, cx, 0, sx, cy), Image.BICUBIC)


def cover_vf(w, h, focus, fit):
    if fit == "blur" and w > h:
        return (f"split[a][b];[a]scale={W//4}:{H//4}:force_original_aspect_ratio=increase,crop={W//4}:{H//4},"
                f"gblur=sigma=12,scale={W}:{H},eq=brightness=-0.08[bg];[b]scale={W}:-2[fg];[bg][fg]overlay=0:(H-h)/2")
    return (f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={W}:{H}:(iw-{W})*{focus}:(ih-{H})/2")


def push_vf(dur, zoom):
    if zoom <= 0:
        return f"scale={W}:{H}"
    return (f"scale=w='2*trunc({W}*(1+{zoom}*t/{dur:.3f})/2)':h='2*trunc({H}*(1+{zoom}*t/{dur:.3f})/2)':"
            f"eval=frame:flags=bicubic,crop={W}:{H}")


def video_seg(c, n, tmp, i):
    src = c["file"]; info = probe(src)
    if not info:
        raise SystemExit(f"Geen video: {src}")
    sp = max(0.25, float(c.get("speed", 0.6 if info["fps"] >= 49 else 1)))
    dur = n / FPS
    start = float(c.get("start", 0))
    if info["dur"] and start + dur * sp > info["dur"]:
        start = max(0.0, info["dur"] - dur * sp - 0.05)
    fit, focus = c.get("fit", "crop"), float(c.get("focus", 0.5))
    zoom = float(c.get("zoom", 0.045 if fit != "blur" else 0))
    pre = sdr(info) + "scale=-2:'min(1920,ih)':flags=lanczos,"
    inp = ["-ss", f"{start:.3f}", "-t", f"{dur * sp + 0.3:.3f}", "-i", src]
    stab = ""
    if c.get("stab", True) and HAS["vidstabdetect"]:
        trf = os.path.join(tmp, f"s{i}.trf")
        r = subprocess.run(["ffmpeg", "-y", *inp, "-vf", pre + f"vidstabdetect=shakiness=6:accuracy=12:result={trf}",
                            "-f", "null", "-"], capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(trf):
            stab = f"vidstabtransform=input={trf}:smoothing=24:optzoom=1:zoomspeed=0.2:interpol=bicubic,"
    vf = (pre + stab + cover_vf(info["w"], info["h"], focus, fit) + f",setpts=PTS/{sp},fps={FPS}," +
          push_vf(dur, zoom) + "," + GRADE + ",setsar=1")
    return inp, vf


def segment(c, n, tmp, i, overlays, soort):
    out = os.path.join(tmp, f"seg{i:02d}.mp4")
    ins = []
    if c["file"].lower().endswith(IMG):
        src = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
        fc = f"[0:v]format=yuv420p,{GRADE},setsar=1[v0]"
        feeder = photo_frames(c, n, soort)
    else:
        src, vf = video_seg(c, n, tmp, i)
        fc = f"[0:v]{vf}[v0]"
        feeder = None
    for k, (mov, x, y) in enumerate(overlays):
        ins += ["-i", mov]
        fc += f";[v{k}][{k + 1}:v]overlay={x}:{y}:eof_action=pass:format=auto[v{k + 1}]"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *src, *ins, "-filter_complex", fc, "-map", f"[v{len(overlays)}]",
           "-frames:v", str(n), "-r", str(FPS), *ENC, "-an", out]
    if feeder is None:
        run(cmd)
    else:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        for fr in feeder:
            p.stdin.write(fr.tobytes())
        p.stdin.close(); err = p.stderr.read().decode(); p.wait()
        if p.returncode:
            raise SystemExit(err[-2000:])
    return out


# ---------- muziek ----------

def kies_muziek(m, base):
    if m in (None, "", "geen"):
        return None, None
    if m == "auto":
        alle = sorted(glob.glob(os.path.join(ROOT, "muziek", "*.m4a")))
        tracks = [t for t in alle if "luxe" in os.path.basename(t)] or alle
        if not tracks:
            return None, None
        pad = tracks[datetime.date.today().toordinal() % len(tracks)]
    else:
        pad = m if os.path.isabs(m) else os.path.join(base, m)
    b = re.search(r"(\d{2,3})\s*bpm", os.path.basename(pad), re.I)
    return pad, (int(b.group(1)) if b else None)


def audio_args(pad, total, idx):
    if not pad:
        return ["-f", "lavfi", "-t", f"{total:.3f}", "-i", "anullsrc=r=48000:cl=stereo"], f"[{idx}:a]anull[a]"
    af = (f"[{idx}:a]atrim=0:{total:.3f},asetpts=N/SR/TB,afade=t=in:st=0:d=0.2,"
          f"afade=t=out:st={max(0, total - 2.6):.3f}:d=2.6,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]")
    return ["-stream_loop", "-1", "-i", pad], af


def finish_args(out):
    return ["-maxrate", "20M", "-bufsize", "40M", "-profile:v", "high", "-colorspace", "bt709", "-color_primaries", "bt709",
            "-color_trc", "bt709", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", out]


# ---------- hoofdfuncties ----------

def maak(specpad, uit):
    spec = json.load(open(specpad, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(specpad))
    tmp = tempfile.mkdtemp(prefix="reel")
    muziek, bpm = kies_muziek(spec.get("muziek", "auto"), base)
    clips = spec["clips"]
    for c in clips:
        c["file"] = c["file"] if os.path.isabs(c["file"]) else os.path.join(base, c["file"])
    # beeldwissels op de beat (per 2 tellen, minimaal 4 tellen); de overvloeier ligt rond de tel
    tijden, t = [], 0.0
    for c in clips:
        d = float(c.get("dur", 3.0))
        if bpm:
            u = 2 * 60 / bpm
            d = max(2, round(d / u)) * u
        t += d; tijden.append(t)
    F = [0] + [int(round(x * FPS)) for x in tijden]
    segs = []
    for i, c in enumerate(clips):
        a = F[i] - (XH if i > 0 else 0)
        n = F[i + 1] + XH - a
        lead = (XH if i > 0 else 0) / FPS
        soort = c.get("beweging") or BEWEGINGEN[i % len(BEWEGINGEN)]
        ovs = []
        if i == 0 and spec.get("hook"):
            mov = os.path.join(tmp, "hook.mov"); x, y = hook_mov(spec["hook"], spec.get("sub", ""), n, lead, mov)
            ovs.append((mov, x, y))
        elif c.get("text"):
            mov = os.path.join(tmp, f"t{i}.mov"); x, y = lower_mov(c["text"], n, lead, mov)
            ovs.append((mov, x, y))
        segs.append(segment(c, n, tmp, i, ovs, soort))
        print(f"clip {i + 1}/{len(clips)} klaar", flush=True)
    outro = os.path.join(tmp, "outro.mp4"); outro_mp4(outro)
    kd = os.path.join(tmp, "kader.png"); kader_png(kd)
    m = len(segs)
    ins = sum([["-i", s] for s in segs], []) + ["-i", outro, "-loop", "1", "-i", kd]
    total = (F[-1] - XH) / FPS + OUTRO
    a_in, af = audio_args(muziek, total, m + 2)
    fc = "".join(f"[{k}:v]settb=AVTB,fps={FPS},format=yuv420p[s{k}];" for k in range(m))
    prev = "s0"
    for k in range(1, m):
        fc += f"[{prev}][s{k}]xfade=transition=fade:duration={XF}:offset={(F[k] - XH) / FPS:.4f}[x{k}];"
        prev = f"x{k}"
    fc += (f"[{m + 1}:v]format=rgba,fade=t=in:st=0:d=0.5:alpha=1[kd];[{prev}][kd]overlay=0:0:shortest=1[body];"
           f"[{m}:v]settb=AVTB,fps={FPS},format=yuv420p[o];"
           f"[body][o]xfade=transition=fade:duration={XF}:offset={(F[-1] - XH) / FPS:.4f},format=yuv420p[v];" + af)
    run(["ffmpeg", "-y", "-loglevel", "error", *ins, *a_in, "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
         "-t", f"{total:.3f}", "-r", str(FPS), *ENC, *finish_args(uit)])
    shutil.rmtree(tmp, ignore_errors=True)
    print(uit, f"{total:.1f} s", f"muziek: {os.path.basename(muziek) if muziek else 'geen'}")


def muziek(inp, uit, m="auto"):
    pad, _ = kies_muziek(m, os.getcwd())
    total = probe(inp)["dur"]
    a_in, af = audio_args(pad, total, 1)
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", inp, *a_in, "-filter_complex", af, "-map", "0:v", "-map", "[a]",
         "-c:v", "copy", "-t", f"{total:.3f}", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", uit])
    print(uit)


def analyse(map_, uit):
    files = sorted(f for f in glob.glob(os.path.join(map_, "*")) if f.lower().endswith(VID + IMG))
    fotos = [f for f in files if f.lower().endswith(IMG)]
    vids = [f for f in files if f.lower().endswith(VID)]
    rijen = []
    lab = font(17, 600)
    for f in vids:
        info = probe(f)
        if not info:
            continue
        rij = Image.new("RGB", (6 * 180 + 20, 360), (20, 20, 20)); d = ImageDraw.Draw(rij)
        for k in range(6):
            t = info["dur"] * (k + 0.5) / 6
            fr = os.path.join(tempfile.gettempdir(), "fr.jpg")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", f, "-frames:v", "1",
                            "-vf", "scale=180:320:force_original_aspect_ratio=decrease", fr])
            if os.path.exists(fr):
                rij.paste(Image.open(fr), (10 + k * 180, 30)); d.text((14 + k * 180, 334), f"{t:.1f}s", font=lab, fill="yellow")
        d.text((10, 6), f"{os.path.basename(f)}  {info['dur']:.1f}s  {info['fps']:.0f}fps  "
                        f"{'staand' if info['h'] > info['w'] else 'liggend'}", font=lab, fill="white")
        rijen.append(rij)
    for s in range(0, len(fotos), 6):
        rij = Image.new("RGB", (6 * 180 + 20, 360), (20, 20, 20)); d = ImageDraw.Draw(rij)
        for k, f in enumerate(fotos[s:s + 6]):
            im = load_img(f); im.thumbnail((176, 300)); rij.paste(im, (10 + k * 180, 24))
            d.text((10 + k * 180, 330), f"{s + k}: {os.path.basename(f)[:20]}", font=font(13, 600), fill="yellow")
        rijen.append(rij)
    if not rijen:
        raise SystemExit("Geen beelden gevonden")
    sheet = Image.new("RGB", (rijen[0].width, 360 * len(rijen)))
    for k, r in enumerate(rijen):
        sheet.paste(r, (0, 360 * k))
    sheet.save(uit, quality=85)
    print(uit, f"{len(vids)} video's, {len(fotos)} foto's")
    for k, f in enumerate(fotos):
        print(k, os.path.basename(f))


def strip(inp, uit):
    info = probe(inp); n = 8
    rij = Image.new("RGB", (n * 216, 384))
    for k in range(n):
        t = info["dur"] * (k + 0.5) / n
        fr = os.path.join(tempfile.gettempdir(), "st.jpg")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", inp, "-frames:v", "1", "-vf", "scale=216:384", fr])
        rij.paste(Image.open(fr), (k * 216, 0))
    rij.save(uit, quality=85); print(uit)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    {"maak": lambda: maak(a[1], a[2]), "analyse": lambda: analyse(a[1], a[2]), "strip": lambda: strip(a[1], a[2]),
     "muziek": lambda: muziek(a[1], a[2], *(a[3:4] or ["auto"]))}[a[0]]()
