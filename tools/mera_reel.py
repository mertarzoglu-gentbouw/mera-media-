#!/usr/bin/env python3
"""Mera – professionele reels van werfbeelden (1080x1920, 30 fps, met muziek op de beat).

  python3 tools/mera_reel.py analyse <map> sheet.jpg     contactsheet: per clip 6 beelden met tijdstip
  python3 tools/mera_reel.py maak spec.json reel.mp4      de reel
  python3 tools/mera_reel.py strip reel.mp4 strip.jpg     8 beelden uit de reel om te controleren
  python3 tools/mera_reel.py muziek in.mp4 uit.mp4        Mera-muziek onder een bestaande video

spec.json (paden relatief t.o.v. spec.json):
{"hook": "Werfupdate",                      1 tot 3 woorden
 "sub": "Schuifraam in Gentbrugge",         optioneel, max. 5 woorden
 "muziek": "auto",                          "auto", pad naar mp3/m4a/wav (bpm in de naam, bv. x-100bpm.mp3) of "geen"
 "clips": [
   {"file": "a.mp4", "start": 3.2, "dur": 2.5, "text": "Plaatsing"},
   {"file": "b.mp4", "start": 0, "dur": 2, "speed": 2, "focus": 0.3},
   {"file": "c.jpg", "dur": 2.5, "text": "Afwerking"}]}
Per clip optioneel: speed (1-4, trage beweging versnellen), focus (0 links … 1 rechts, uitsnede bij liggende beelden),
fit "blur" (liggend beeld volledig tonen op wazige achtergrond), stab false (geen stabilisatie), zoom (0-0.12, standaard 0.05).
"""
import glob, json, math, os, re, shutil, subprocess, sys, tempfile, datetime
from PIL import Image, ImageDraw, ImageFilter, ImageOps

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mera_media as mm  # noqa: E402

W, H, FPS = 1080, 1920, 30
ROOT = mm.ROOT
LOGO_WIT = os.path.join(ROOT, "logo-wit-hd.png")
GROEN, WIT, BG = (23, 83, 0), (255, 255, 255), (14, 16, 15)
LICHTGROEN, SUB = (120, 200, 90), (225, 235, 220)
OUTRO, XF = 3.6, 0.5
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p"]
GRADE = ("hqdn3d=1.5:1.5:5:5,eq=contrast=1.06:saturation=1.04:gamma=0.98,vibrance=intensity=0.12,"
         "curves=all='0/0 0.07/0.05 0.5/0.5 0.93/0.95 1/1',unsharp=5:5:0.45:5:5:0,vignette=angle=PI/7")
IMG = (".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp")
VID = (".mp4", ".mov", ".m4v", ".avi", ".mkv", ".3gp", ".mts")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("ffmpeg-fout:\n" + r.stderr[-2000:])
    return r


FILTERS = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
HAS = {k: f" {k} " in FILTERS for k in ("vidstabdetect", "zscale", "tonemap", "vibrance", "vignette")}
if not HAS["vibrance"]:
    GRADE = GRADE.replace("vibrance=intensity=0.12,", "")
if not HAS["vignette"]:
    GRADE = GRADE.replace(",vignette=angle=PI/7", "")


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
    return {"w": w, "h": h, "dur": dur, "trc": v.get("color_transfer", ""), "pix": v.get("pix_fmt", "")}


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


def alpha_mul(im, a):
    if a >= 1:
        return im
    im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * max(0, a))))
    return im


# ---------- tekstanimaties (RGBA-frames, uitgevoerd als .mov met alfa) ----------

def write_mov(frames_fn, n, size, path):
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s",
                          f"{size[0]}x{size[1]}", "-r", str(FPS), "-i", "-", "-c:v", "qtrle", path], stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(frames_fn(i / FPS).tobytes())
    p.stdin.close(); p.wait()


def gradient_band(h, maxa=150):
    band = Image.new("L", (1, h))
    for y in range(h):
        x = abs(y - h / 2) / (h / 2)
        band.putpixel((0, y), int(maxa * (0.5 + 0.5 * math.cos(math.pi * min(1, x)))))
    return band.resize((W, h))


def hook_mov(titel, sub, dur, path):
    """Grote titel midden in beeld: groene lijn schuift in, titel komt omhoog, sub volgt; vervaagt op het einde."""
    tmp = Image.new("RGBA", (W, 10)); d0 = ImageDraw.Draw(tmp)
    ft, regels, size = mm.titel_font(d0, titel.upper(), W - 180, 360, start=150, minimum=84)
    fs = font(44, 600)
    th = int(len(regels) * size * 1.0)
    bh = th + (90 if sub else 0) + 420
    band = gradient_band(bh, 165)
    lw = max(d0.textlength(r, font=ft) for r in regels)
    x0 = (W - lw) / 2
    uit = max(0.0, dur - 0.3)

    def frame(t):
        im = Image.new("RGBA", (W, bh), (0, 0, 0, 0))
        fo = 1 - ease((t - uit) / 0.3) if t > uit else 1
        a = ease(t / 0.35) * fo
        bg = Image.new("RGBA", (W, bh), (0, 0, 0, 255)); bg.putalpha(band.point(lambda v: int(v * a)))
        im.alpha_composite(bg)
        d = ImageDraw.Draw(im)
        y = 210
        p = ease((t - 0.05) / 0.45)
        if p > 0:
            ll = int(lw * 0.62 * p)
            d.rectangle([x0 + lw - ll, y - 34, x0 + lw, y - 22], fill=GROEN + (int(255 * fo),))
        for k, r in enumerate(regels):
            q = ease((t - 0.15 - 0.1 * k) / 0.5)
            if q > 0:
                rx = (W - d.textlength(r, font=ft)) / 2
                laag = Image.new("RGBA", (W, bh), (0, 0, 0, 0)); dl = ImageDraw.Draw(laag)
                dl.text((rx + 3, y + k * size + (1 - q) * 70 + 4), r, font=ft, fill=(0, 0, 0, 110))
                laag = laag.filter(ImageFilter.GaussianBlur(5))
                dl = ImageDraw.Draw(laag)
                dl.text((rx, y + k * size + (1 - q) * 70), r, font=ft, fill=WIT + (255,))
                im.alpha_composite(alpha_mul(laag, q * fo))
        if sub:
            q = ease((t - 0.45) / 0.45)
            if q > 0:
                d = ImageDraw.Draw(im)
                sx = (W - d.textlength(sub, font=fs)) / 2
                d.text((sx, y + th + 28 + (1 - q) * 30), sub, font=fs, fill=SUB + (int(255 * q * fo),))
        return im

    write_mov(frame, int(round(dur * FPS)) + 1, (W, bh), path)
    return (H - bh) // 2 - 80


def lower_mov(tekst, dur, path):
    """Onderschrift links: groene balk groeit, tekst schuift in op een donker paneel."""
    ft = font(54, 750)
    tekst = tekst.upper()
    d0 = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    sp = 3
    tw = sum(d0.textlength(c, font=ft) + sp for c in tekst) - sp
    ph, pw = 116, int(tw) + 92
    bw, bh = pw + 140, ph + 60
    uit = max(0.0, dur - 0.28)

    def frame(t):
        im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        fo = 1 - ease((t - uit) / 0.28) if t > uit else 1
        p = ease((t - 0.1) / 0.3)
        q = ease((t - 0.22) / 0.4)
        x, y = 70, 30
        if q > 0:
            pan = Image.new("RGBA", (bw, bh), (0, 0, 0, 0)); dp = ImageDraw.Draw(pan)
            dp.rounded_rectangle([x, y, x + int(pw * (0.6 + 0.4 * q)), y + ph], 10, fill=(10, 12, 11, int(170 * q * fo)))
            im.alpha_composite(pan)
            d = ImageDraw.Draw(im)
            cx = x + 44 - (1 - q) * 40
            for c in tekst:
                d.text((cx, y + 24), c, font=ft, fill=WIT + (int(255 * q * fo),))
                cx += d.textlength(c, font=ft) + sp
        if p > 0:
            d = ImageDraw.Draw(im)
            hh = int(ph * p)
            d.rectangle([x, y + (ph - hh) // 2, x + 11, y + (ph + hh) // 2], fill=GROEN + (int(255 * fo),))
        return im

    write_mov(frame, int(round(dur * FPS)) + 1, (bw, bh), path)
    return 0, 1290


def logo_png(path, breedte=240):
    lg = Image.open(LOGO_WIT).convert("RGBA")
    lg = lg.resize((breedte, int(lg.height * breedte / lg.width)), Image.LANCZOS)
    pad = 30
    im = Image.new("RGBA", (lg.width + 2 * pad, lg.height + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", lg.size, (0, 0, 0, 0)); sh.putalpha(lg.getchannel("A").point(lambda v: int(v * 0.55)))
    im.alpha_composite(sh, (pad + 2, pad + 3)); im = im.filter(ImageFilter.GaussianBlur(7))
    im.alpha_composite(lg, (pad, pad))
    im.save(path)
    return 64 - pad, 190 - pad


def outro_mp4(path):
    lg = Image.open(LOGO_WIT).convert("RGBA")
    lw = 640; lg = lg.resize((lw, int(lg.height * lw / lg.width)), Image.LANCZOS)
    n = int(OUTRO * FPS)
    f1, f2 = font(48, 650), font(36, 450)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", *ENC, path], stdin=subprocess.PIPE)
    for i in range(n):
        t = i / FPS
        im = Image.new("RGBA", (W, H), BG + (255,)); d = ImageDraw.Draw(im)
        mm.raam(d, 150, 430, 930, 1430, kleur=(24, 28, 26), frac=ease(t / 1.6))
        d = ImageDraw.Draw(im)
        a = ease((t - 0.15) / 0.6)
        s = 0.94 + 0.06 * a
        l2 = lg.resize((int(lg.width * s), int(lg.height * s)), Image.LANCZOS)
        im.alpha_composite(alpha_mul(l2, a), ((W - l2.width) // 2, 700 - (l2.height - lg.height) // 2))
        d = ImageDraw.Draw(im)
        y = 700 + lg.height + 110
        q = ease((t - 0.6) / 0.5)
        if q > 0:
            ll = int(110 * q); d.rectangle([(W - ll) // 2, y - 40, (W + ll) // 2, y - 32], fill=GROEN)
            for k, (txt, ft, col) in enumerate([("Gratis opmeting aan huis", f1, WIT), ("zonder verplichtingen", f2, (190, 196, 192))]):
                c = tuple(int(cc * q + b * (1 - q)) for cc, b in zip(col, BG))
                d.text(((W - d.textlength(txt, font=ft)) / 2, y + k * 64 + (1 - q) * 20), txt, font=ft, fill=c)
        r = ease((t - 1.0) / 0.5)
        if r > 0:
            ft = font(60, 800); txt = "mera-rd.be"
            c = tuple(int(cc * r + b * (1 - r)) for cc, b in zip(LICHTGROEN, BG))
            d.text(((W - d.textlength(txt, font=ft)) / 2, y + 190), txt, font=ft, fill=c)
        p.stdin.write(im.convert("RGB").tobytes())
    p.stdin.close(); p.wait()


# ---------- clips ----------

def cover_vf(w, h, focus, fit, extra=1.0):
    """Vul 9:16. Liggend: uitsnede op focus, of volledig beeld op wazige achtergrond."""
    if fit == "blur" and w > h:
        return (f"split[a][b];[a]scale={W//4}:{H//4}:force_original_aspect_ratio=increase,crop={W//4}:{H//4},"
                f"gblur=sigma=12,scale={W}:{H},eq=brightness=-0.08[bg];[b]scale={W}:-2[fg];[bg][fg]overlay=0:(H-h)/2")
    tw, th = int(W * extra) // 2 * 2, int(H * extra) // 2 * 2
    return (f"scale={tw}:{th}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={tw}:{th}:(iw-{tw})*{focus}:(ih-{th})/2")


def push_vf(dur, zoom):
    if zoom <= 0:
        return f"scale={W}:{H}"
    return (f"scale=w='2*trunc({W}*(1+{zoom}*t/{dur:.3f})/2)':h='2*trunc({H}*(1+{zoom}*t/{dur:.3f})/2)':"
            f"eval=frame:flags=bicubic,crop={W}:{H}")


def video_seg(c, n, tmp, i):
    src = c["file"]; info = probe(src)
    if not info:
        raise SystemExit(f"Geen video: {src}")
    sp = max(0.25, float(c.get("speed", 1)))
    dur = n / FPS
    start = float(c.get("start", 0))
    if info["dur"] and start + dur * sp > info["dur"]:
        start = max(0.0, info["dur"] - dur * sp - 0.05)
    fit, focus = c.get("fit", "crop"), float(c.get("focus", 0.5))
    zoom = float(c.get("zoom", 0.05 if fit != "blur" else 0))
    pre = sdr(info) + f"scale=-2:'min(1920,ih)':flags=lanczos,"
    inp = ["-ss", f"{start:.3f}", "-t", f"{dur * sp + 0.2:.3f}", "-i", src]
    stab = ""
    if c.get("stab", True) and HAS["vidstabdetect"]:
        trf = os.path.join(tmp, f"s{i}.trf")
        r = subprocess.run(["ffmpeg", "-y", *inp, "-vf", pre + f"vidstabdetect=shakiness=6:accuracy=12:result={trf}",
                            "-f", "null", "-"], capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(trf):
            stab = f"vidstabtransform=input={trf}:smoothing=18:optzoom=1:zoomspeed=0.2:interpol=bicubic,"
    vf = (pre + stab + cover_vf(info["w"], info["h"], focus, fit) + f",setpts=PTS/{sp},fps={FPS}," +
          push_vf(dur, zoom) + "," + GRADE + ",setsar=1")
    return inp, vf


def photo_frames(c, n):
    im = load_img(c["file"]); iw, ih = im.size
    fit, focus = c.get("fit", "crop"), float(c.get("focus", 0.5))
    zoom = float(c.get("zoom", 0.08))
    if fit == "blur" and iw > ih:
        bg = ImageOps.fit(im, (W, H)).filter(ImageFilter.GaussianBlur(40)).point(lambda v: int(v * 0.8))
        fg = im.resize((W, int(ih * W / iw)), Image.LANCZOS)
        base = bg.copy(); base.paste(fg, (0, (H - fg.height) // 2)); im, iw, ih = base, W, H
    s0 = max(W / iw, H / ih) * 1.0
    big = im.resize((int(iw * s0 * (1 + zoom) + 2), int(ih * s0 * (1 + zoom) + 2)), Image.LANCZOS)
    bw, bh = big.size
    for k in range(n):
        z = 1 + zoom * k / max(1, n - 1)
        cw, ch = W * (1 + zoom) / z, H * (1 + zoom) / z
        cx = (bw - cw) * focus; cy = (bh - ch) / 2
        sx = cw / W
        yield big.transform((W, H), Image.AFFINE, (sx, 0, cx, 0, sx, cy), Image.BICUBIC)


def segment(c, n, tmp, i, overlays):
    out = os.path.join(tmp, f"seg{i:02d}.mp4")
    ins, fc = [], ""
    if c["file"].lower().endswith(IMG):
        src = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
        fc = f"[0:v]format=yuv420p,{GRADE},setsar=1[v0]"
        feeder = photo_frames(c, n)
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
        tracks = sorted(glob.glob(os.path.join(ROOT, "muziek", "*.m4a")))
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
    af = (f"[{idx}:a]atrim=0:{total:.3f},asetpts=N/SR/TB,afade=t=in:st=0:d=0.15,"
          f"afade=t=out:st={max(0, total - 2.2):.3f}:d=2.2,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]")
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
    # knippen op de beat (per 2 tellen, minimaal 4 tellen)
    tijden, t = [], 0.0
    for c in clips:
        d = float(c.get("dur", 2.5))
        if bpm:
            u = 2 * 60 / bpm
            d = max(2, round(d / u)) * u
        t += d; tijden.append(t)
    grenzen = [0] + [int(round(x * FPS)) for x in tijden]
    segs = []
    for i, c in enumerate(clips):
        n = grenzen[i + 1] - grenzen[i]
        ovs = []
        if i == 0 and spec.get("hook"):
            mov = os.path.join(tmp, "hook.mov"); y = hook_mov(spec["hook"], spec.get("sub", ""), n / FPS, mov)
            ovs.append((mov, 0, y))
        elif c.get("text"):
            mov = os.path.join(tmp, f"t{i}.mov"); x, y = lower_mov(c["text"], n / FPS, mov)
            ovs.append((mov, x, y))
        segs.append(segment(c, n, tmp, i, ovs))
        print(f"clip {i + 1}/{len(clips)} klaar", flush=True)
    outro = os.path.join(tmp, "outro.mp4"); outro_mp4(outro)
    lg = os.path.join(tmp, "logo.png"); lx, ly = logo_png(lg)
    body = grenzen[-1] / FPS
    total = body + OUTRO - XF
    n = len(segs)
    ins = sum([["-i", s] for s in segs], []) + ["-i", outro, "-loop", "1", "-i", lg]
    a_in, af = audio_args(muziek, total, n + 2)
    fc = ("".join(f"[{k}:v]" for k in range(n)) + f"concat=n={n}:v=1:a=0,settb=AVTB,fps={FPS}[body];"
          f"[{n + 1}:v]format=rgba,fade=t=in:st=0:d=0.4:alpha=1[lg];[body][lg]overlay={lx}:{ly}:shortest=1[bl];"
          f"[{n}:v]settb=AVTB,fps={FPS},format=yuv420p[o];"
          f"[bl][o]xfade=transition=fade:duration={XF}:offset={body - XF:.3f},format=yuv420p[v];" + af)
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
    rijen = []
    for f in files:
        rij = Image.new("RGB", (6 * 180 + 20, 360), (20, 20, 20)); d = ImageDraw.Draw(rij)
        if f.lower().endswith(IMG):
            im = load_img(f); im.thumbnail((180, 320)); rij.paste(im, (10, 30))
            d.text((10, 6), f"{os.path.basename(f)}  foto {im.size[0]}x{im.size[1]}", font=font(18, 600), fill="white")
        else:
            info = probe(f)
            if not info:
                continue
            ts = [info["dur"] * (k + 0.5) / 6 for k in range(6)]
            for k, t in enumerate(ts):
                fr = os.path.join(tempfile.gettempdir(), "fr.jpg")
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", f, "-frames:v", "1",
                                "-vf", "scale=180:320:force_original_aspect_ratio=decrease", fr])
                if os.path.exists(fr):
                    im = Image.open(fr); rij.paste(im, (10 + k * 180, 30)); d.text((14 + k * 180, 330), f"{t:.1f}s", font=font(18, 600), fill="yellow")
            d.text((10, 6), f"{os.path.basename(f)}  {info['dur']:.1f}s  {'staand' if info['h'] > info['w'] else 'liggend'}",
                   font=font(18, 600), fill="white")
        rijen.append(rij)
    if not rijen:
        raise SystemExit("Geen beelden gevonden")
    sheet = Image.new("RGB", (rijen[0].width, 360 * len(rijen)))
    for k, r in enumerate(rijen):
        sheet.paste(r, (0, 360 * k))
    sheet.save(uit, quality=85); print(uit, len(rijen), "bestanden")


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
