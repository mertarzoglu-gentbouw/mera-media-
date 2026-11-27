#!/usr/bin/env python3
"""Eigen, rechtenvrije achtergrondmuziek voor Mera-reels (volledig met code gemaakt).

  python3 tools/mera_muziek.py            -> muziek/mera-0N-<bpm>bpm.m4a

De bpm staat in de bestandsnaam: tools/mera_reel.py legt de knippen op de beat.
"""
import os, subprocess, wave
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve

SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RNG = np.random.default_rng(7)


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def lp(x, f, o=2):
    return sosfilt(butter(o, f, "lowpass", fs=SR, output="sos"), x)


def hp(x, f, o=2):
    return sosfilt(butter(o, f, "highpass", fs=SR, output="sos"), x)


def bp(x, lo, hi, o=2):
    return sosfilt(butter(o, [lo, hi], "bandpass", fs=SR, output="sos"), x)


def tt(d):
    return np.arange(int(d * SR)) / SR


def keys(m, d, vel=1.0, bright=1.0):
    """Warme elektrische piano."""
    t = tt(d + 0.8); f = hz(m)
    s = np.zeros_like(t)
    for k, a in [(1, 1.0), (2, 0.42 * bright), (3, 0.16 * bright), (4, 0.06 * bright)]:
        s += a * np.sin(2 * np.pi * f * k * (1 + 0.0004 * k) * t) * np.exp(-t * (1.3 + 1.1 * k))
    s += 0.10 * bright * np.sin(2 * np.pi * f * 7.1 * t) * np.exp(-t * 28)
    s *= np.minimum(t / 0.004, 1)
    rel = np.clip(1 - (t - d) / 0.25, 0, 1)
    return s * rel * vel


def pluck(m, d, vel=1.0):
    t = tt(d + 0.3); f = hz(m)
    s = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * (6 + 5 * k)) for k, a in [(1, 1), (2, .5), (3, .25), (5, .1)])
    return s * np.minimum(t / 0.002, 1) * vel


def piano(m, d, vel=1.0):
    """Zachte vleugelpiano: licht inharmonische boventonen, tweetraps uitsterven, hamertje."""
    t = tt(d + 2.2); f = hz(m)
    s = np.zeros_like(t)
    for k in range(1, 9):
        fk = k * f * np.sqrt(1 + 0.00035 * k * k)
        if fk > 9000:
            break
        a = (1 / k ** 1.25) * (0.9 if k == 1 else 1)
        r = 0.55 + 0.45 * k + f / 900
        s += a * np.sin(2 * np.pi * fk * t + RNG.uniform(0, 6.28)) * (0.72 * np.exp(-t * r) + 0.28 * np.exp(-t * r / 5))
    s += 0.05 * lp(RNG.standard_normal(len(t)), 2500) * np.exp(-t * 180)
    s *= np.minimum(t / 0.003, 1)
    s *= np.where(t > d, np.exp(-(t - d) * 6), 1.0)
    return lp(s, 5200) * vel


def strings(ms, d):
    t = tt(d + 1.4)
    s = np.zeros_like(t)
    vib = 1 + 0.0025 * np.sin(2 * np.pi * 5.1 * t) * np.minimum(t / 1.5, 1)
    for m in ms:
        for det in (-0.09, 0.0, 0.09):
            f = hz(m) * 2 ** (det / 12)
            ph = np.cumsum(2 * np.pi * f * vib / SR) + RNG.uniform(0, 6.28)
            for k in range(1, 12):
                s += (1 / k) * np.sin(k * ph) * (1 if k * f < 7000 else 0)
    env = np.minimum(t / 1.3, 1) ** 2 * np.clip(1 - (t - d) / 1.4, 0, 1)
    return lp(s * env, 2200, 4) / (len(ms) * 6)


def sub(m, d, vel=1.0):
    t = tt(d); f = hz(m)
    return np.sin(2 * np.pi * f * t) * np.minimum(t / 0.02, 1) * np.exp(-t * 1.3) * np.clip((d - t) / 0.1, 0, 1) * vel


def pad(ms, d):
    t = tt(d + 0.7)
    s = np.zeros_like(t)
    for m in ms:
        for det in (-0.07, 0.0, 0.07):
            f = hz(m) * 2 ** (det / 12)
            ph = RNG.uniform(0, 6.28)
            for k in range(1, 7):
                s += (1 / k ** 1.7) * np.sin(2 * np.pi * f * k * t + ph * k)
    env = np.minimum(t / 0.7, 1) * np.clip(1 - (t - d) / 0.7, 0, 1)
    return lp(s * env, 1600) / (len(ms) * 3)


def bass(m, d, vel=1.0):
    t = tt(d); f = hz(m)
    s = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(4 * np.pi * f * t)
    s = np.tanh(1.6 * s) * np.minimum(t / 0.006, 1) * np.exp(-t * 2.2) * np.clip((d - t) / 0.03, 0, 1)
    return s * vel


def kick(vel=1.0):
    t = tt(0.45)
    f = 44 + 80 * np.exp(-t * 32)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 8.5)
    s += 0.25 * hp(RNG.standard_normal(len(t)), 2000) * np.exp(-t * 300)
    return s * vel


def clap(vel=1.0):
    t = tt(0.35); n = RNG.standard_normal(len(t))
    e = np.exp(-t * 20)
    for o in (0.0, 0.011, 0.022):
        e += 0.6 * np.exp(-np.clip(t - o, 0, None) * 260) * (t >= o)
    return bp(n, 900, 5200) * e * 0.55 * vel


def rim(vel=1.0):
    t = tt(0.12)
    s = np.sin(2 * np.pi * 1700 * t) * np.exp(-t * 90) + 0.4 * bp(RNG.standard_normal(len(t)), 2000, 6000) * np.exp(-t * 120)
    return s * 0.45 * vel


def hat(vel=1.0, open_=False):
    t = tt(0.3 if open_ else 0.08)
    return hp(RNG.standard_normal(len(t)), 7500, 4) * np.exp(-t * (14 if open_ else 70)) * 0.32 * vel


def shaker(vel=1.0):
    t = tt(0.09)
    return bp(RNG.standard_normal(len(t)), 4000, 11000) * np.sin(np.pi * np.clip(t / 0.09, 0, 1)) ** 2 * 0.22 * vel


def reverb(x, sec=1.6, seed=1):
    r = np.random.default_rng(seed)
    t = tt(sec)
    ir = r.standard_normal(len(t)) * np.exp(-t / (sec / 4.5))
    ir = lp(ir, 5500); ir /= np.sqrt(np.sum(ir ** 2))
    return fftconvolve(x, ir)[:len(x)]


class Mix:
    def __init__(self, sec):
        self.n = int(sec * SR)
        self.bus = {k: np.zeros((2, self.n)) for k in ("dry", "wet", "pad", "drum")}

    def add(self, bus, sig, at, pan=0.0, gain=1.0):
        i = int(at * SR)
        if i >= self.n:
            return
        sig = sig[: self.n - i] * gain
        l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        self.bus[bus][0, i:i + len(sig)] += sig * l * 1.414
        self.bus[bus][1, i:i + len(sig)] += sig * r * 1.414

    def render(self, kicks, beat, rv_sec=1.6, rv_mix=0.28):
        duck = np.ones(self.n)
        t = tt(beat)
        shape = 1 - 0.55 * np.exp(-t * 9)
        for k in kicks:
            i = int(k * SR); j = min(self.n, i + len(shape))
            duck[i:j] = np.minimum(duck[i:j], shape[: j - i])
        wet = self.bus["wet"] + self.bus["pad"] * duck
        rv = np.vstack([reverb(wet[0], rv_sec, seed=1), reverb(wet[1], rv_sec, seed=2)])
        out = self.bus["dry"] * duck + self.bus["drum"] + 0.9 * self.bus["pad"] * duck + 0.6 * self.bus["wet"] * duck + rv_mix * rv
        out = np.vstack([hp(out[0], 30), hp(out[1], 30)])
        out = np.tanh(out / np.max(np.abs(out)) * 1.3) / np.tanh(1.3)
        return out * 0.89


def track(bpm, chords, bassroots, stijl, bars=16, intro=1):
    beat = 60 / bpm; bar = 4 * beat
    mx = Mix(bars * bar + 2)
    kicks = []
    for b in range(bars):
        t0 = b * bar
        ch = chords[b % len(chords)]; root = bassroots[b % len(bassroots)]
        drums = b >= intro and b < bars - 1
        mx.add("pad", pad(ch, bar), t0, 0, 0.55)
        if stijl == "warm":
            for pos, d, v in [(0, 1.4, 1.0), (1.5, 0.45, 0.6), (2.5, 1.2, 0.8), (3.5, 0.4, 0.5)]:
                for k, m in enumerate(ch):
                    mx.add("wet", keys(m + 12, d * beat, v * 0.32, 0.9), t0 + pos * beat + k * 0.006, -0.3 + 0.2 * k)
            for pos, d in [(0, 1.4), (1.5, 0.4), (2.5, 0.9), (3.5, 0.4)]:
                mx.add("dry", bass(root, d * beat, 0.9), t0 + pos * beat)
            if drums:
                for p in (0, 2.0) + ((2.75,) if b % 2 else ()):
                    mx.add("drum", kick(0.95), t0 + p * beat); kicks.append(t0 + p * beat)
                for p in (1, 3):
                    mx.add("drum", clap(0.85), t0 + p * beat, 0.05)
                for e in range(8):
                    mx.add("drum", hat(0.9 if e % 2 else 0.45), t0 + e * beat / 2 + (0.012 if e % 2 else 0), 0.25)
        elif stijl == "helder":
            arp = (ch + [m + 12 for m in ch])
            for s16 in range(16):
                m = arp[(s16 * 3) % len(arp)] + 12
                mx.add("wet", pluck(m, beat / 4, 0.33 if s16 % 4 == 0 else 0.22), t0 + s16 * beat / 4, 0.35 if s16 % 2 else -0.35)
            for s8 in range(8):
                mx.add("dry", bass(root + (12 if s8 % 4 == 3 else 0), beat / 2 * 0.9, 0.85), t0 + s8 * beat / 2)
            if drums:
                for p in range(4):
                    mx.add("drum", kick(0.9), t0 + p * beat); kicks.append(t0 + p * beat)
                for p in (1, 3):
                    mx.add("drum", clap(0.8), t0 + p * beat, -0.05)
                for e in range(8):
                    mx.add("drum", hat(1.0, open_=(e % 2 == 1)) if e % 2 else hat(0.35), t0 + e * beat / 2, 0.3)
                for s16 in range(16):
                    mx.add("drum", shaker(0.9 if s16 % 2 else 0.5), t0 + s16 * beat / 4, -0.4)
        elif stijl == "luxe":
            mx.add("pad", strings(ch, bar), t0, 0, 0.55)
            for k, m in enumerate(ch):
                mx.add("wet", piano(m, 2.6 * beat, 0.26), t0 + k * 0.018, -0.35 + 0.18 * k)
            hoog = [m + 12 for m in ch[1:]]
            patroon = [(1.0, hoog[0]), (1.5, hoog[1]), (2.0, hoog[2 % len(hoog)]), (3.0, hoog[1]), (3.5, hoog[-1])]
            for pos, m in patroon:
                mx.add("wet", piano(m, 0.9 * beat, 0.17), t0 + pos * beat, 0.3)
            if b >= intro:
                for pos in (0, 2):
                    mx.add("dry", sub(root, 1.8 * beat, 0.75), t0 + pos * beat)
                    kicks.append(t0 + pos * beat)
            if b >= 2 * intro + 1 and b < bars - 1:
                for s16 in range(8):
                    mx.add("drum", shaker(0.3 if s16 % 2 else 0.12), t0 + s16 * beat / 2 + (0.015 if s16 % 2 else 0), 0.35)
        elif stijl == "luxepuls":
            mx.add("pad", strings(ch, bar), t0, 0, 0.45)
            mx.add("wet", piano(ch[0], 1.8 * beat, 0.22), t0, -0.2)
            for e in range(8):
                if e % 2:
                    for k, m in enumerate(ch[1:4]):
                        mx.add("wet", piano(m + 12, 0.35 * beat, 0.09), t0 + e * beat / 2 + k * 0.008, -0.2 + 0.2 * k)
            for s8 in range(8):
                mx.add("dry", sub(root + (12 if s8 % 2 else 0), beat / 2 * 0.95, 0.6 if s8 % 2 else 0.8), t0 + s8 * beat / 2)
            if drums:
                for p in range(4):
                    mx.add("drum", kick(0.6), t0 + p * beat); kicks.append(t0 + p * beat)
                for p in (1, 3):
                    mx.add("drum", rim(0.5), t0 + p * beat, 0.12)
                for s16 in range(16):
                    mx.add("drum", shaker(0.4 if s16 % 4 == 2 else 0.15), t0 + s16 * beat / 4, -0.3)
        else:  # rustig
            for pos, d, v in [(0, 2.8, 1.0), (3, 0.9, 0.55)]:
                for k, m in enumerate(ch):
                    mx.add("wet", keys(m + 12, d * beat, v * 0.34, 0.7), t0 + pos * beat + k * 0.03, -0.25 + 0.17 * k)
            mel = [ch[-1] + 12, ch[-2] + 12, ch[-1] + 12, ch[1] + 24]
            for k, pos in enumerate((0.5, 1.5, 2.5, 3.25)):
                if b % 2:
                    mx.add("wet", keys(mel[k] + 12, 0.6 * beat, 0.16, 0.5), t0 + pos * beat, 0.3)
            mx.add("dry", bass(root, 2.8 * beat, 0.8), t0); mx.add("dry", bass(root + 7, 0.9 * beat, 0.5), t0 + 3 * beat)
            if drums:
                for p in (0, 2.5):
                    mx.add("drum", kick(0.7), t0 + p * beat); kicks.append(t0 + p * beat)
                for p in (1, 3):
                    mx.add("drum", rim(0.8), t0 + p * beat, 0.15)
                for s16 in range(16):
                    mx.add("drum", shaker(0.8 if s16 % 2 else 0.4), t0 + s16 * beat / 4 + (0.01 if s16 % 2 else 0), -0.3)
    if stijl.startswith("luxe"):
        return mx.render(kicks, beat, 2.8, 0.42)
    return mx.render(kicks, beat)


TRACKS = [
    ("mera-luxe-04", 76, "luxe",
     [[53, 57, 60, 64, 67], [52, 55, 59, 62], [50, 53, 57, 60, 64], [43, 55, 60, 62, 67]], [29, 28, 26, 31]),
    ("mera-luxe-05", 92, "luxepuls",
     [[45, 52, 55, 60, 64], [41, 48, 52, 55, 60], [48, 52, 55, 59, 62], [43, 50, 55, 59, 62]], [33, 29, 36, 31]),
    ("mera-01", 100, "warm",
     [[57, 60, 64, 67], [53, 57, 60, 64], [48, 52, 55, 62], [55, 59, 62, 69]], [33, 29, 36, 31]),
    ("mera-02", 112, "helder",
     [[48, 52, 55, 62], [47, 50, 55, 62], [45, 48, 52, 55], [41, 45, 48, 52]], [36, 35, 33, 29]),
    ("mera-03", 90, "rustig",
     [[50, 54, 57, 61], [47, 50, 54, 57], [43, 47, 50, 54], [45, 49, 52, 54]], [38, 35, 31, 33]),
]


def main(alleen=None):
    os.makedirs(os.path.join(ROOT, "muziek"), exist_ok=True)
    for naam, bpm, stijl, chords, roots in TRACKS:
        if alleen and alleen not in naam:
            continue
        st = track(bpm, chords, roots, stijl)
        wav = f"/tmp/{naam}.wav"
        with wave.open(wav, "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((st.T * 32767).astype(np.int16).tobytes())
        uit = os.path.join(ROOT, "muziek", f"{naam}-{bpm}bpm.m4a")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-af", "loudnorm=I=-14:TP=-1.5:LRA=9",
                        "-ar", "48000", "-c:a", "aac", "-b:a", "192k", uit], check=True)
        print(uit)


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else None)
