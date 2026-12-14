"""Foto's voor de website: verticale lijnen recht, licht optimaliseren, uitsnede, export.
Originelen worden nooit overschreven; er wordt niets geretoucheerd."""
import cv2, numpy as np, sys, json, os

def verticalen(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    g = cv2.GaussianBlur(g, (0, 0), 1.2)
    lsd = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD)
    lines = lsd.detect(g)[0]
    H, W = g.shape
    out = []
    if lines is None: return out
    for x1, y1, x2, y2 in np.asarray(lines).reshape(-1, 4):
        dy = y2 - y1; dx = x2 - x1
        L = np.hypot(dx, dy)
        if L < 0.07 * H or abs(dy) < 1: continue
        s = dx / dy
        if abs(s) > 0.22: continue
        cy = (y1 + y2) / 2; cx = (x1 + x2) / 2
        x_mid = cx + s * (H / 2 - cy)      # x op halve hoogte
        out.append((x_mid, s, L))
    return out

def fit(v, W):
    a = np.array(v)
    if len(a) < 6: return 0.0, 0.0, len(a)
    x = a[:, 0] - W / 2; s = a[:, 1]; w = a[:, 2]
    k, r = 0.0, np.median(s)
    for _ in range(8):
        res = s - (k * x + r)
        sd = max(1e-4, 1.4826 * np.median(np.abs(res - np.median(res))))
        m = np.abs(res) < 2.5 * sd
        if m.sum() < 6: break
        A = np.stack([x[m], np.ones(m.sum())], 1) * w[m, None]
        k, r = np.linalg.lstsq(A, s[m] * w[m], rcond=None)[0]
    return float(k), float(r), int(len(a))

def corrigeer(img, k, r, sterkte=1.0):
    H, W = img.shape[:2]
    k *= sterkte; r *= sterkte
    def lijn(x0):
        s = k * (x0 - W / 2) + r
        return (x0 + s * (0 - H / 2), 0), (x0 + s * (H - H / 2), H)
    xl, xr = 0.12 * W, 0.88 * W
    (a, b), (c, d) = lijn(xl), lijn(xr)
    src = np.float32([a, b, c, d])
    dst = np.float32([(xl, 0), (xl, H), (xr, 0), (xr, H)])
    M = cv2.getPerspectiveTransform(src, dst)
    return cv2.warpPerspective(img, M, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 0, 255)), M

def geldig_kader(M, W, H):
    # grootste as-uitgelijnde rechthoek binnen het vervormde beeld (benadering via hoekpunten)
    pts = cv2.perspectiveTransform(np.float32([[[0, 0]], [[W, 0]], [[W, H]], [[0, H]]]), M)[:, 0]
    x0 = max(pts[0][0], pts[3][0], 0); x1 = min(pts[1][0], pts[2][0], W)
    y0 = max(pts[0][1], pts[1][1], 0); y1 = min(pts[2][1], pts[3][1], H)
    return int(np.ceil(x0)) + 2, int(np.ceil(y0)) + 2, int(np.floor(x1)) - 2, int(np.floor(y1)) - 2

def licht(img, schaduw=0.0, sterkte=1.0):
    # zachte niveaus: 0,3%-99,7% per helderheid, kleur blijft; optioneel schaduwen iets ophalen
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    L = lab[:, :, 0]
    lo, hi = np.percentile(L, [0.3, 99.7])
    lo = lo * sterkte; hi = 255 - (255 - hi) * sterkte
    x = np.arange(256, dtype=np.float32)
    y = np.clip((x - lo) / max(1, hi - lo), 0, 1)
    if schaduw > 0:
        y = y + schaduw * y * (1 - y) ** 2 * 1.6
    lut = np.clip(y * 255, 0, 255).astype(np.uint8)
    lab[:, :, 0] = cv2.LUT(L, lut)
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)

def export(img, pad, maxb=2000, maxkb=500):
    H, W = img.shape[:2]
    if W > maxb:
        img = cv2.resize(img, (maxb, round(H * maxb / W)), interpolation=cv2.INTER_AREA)
    for q in (88, 85, 82, 79, 76, 72):
        cv2.imwrite(pad, img, [cv2.IMWRITE_JPEG_QUALITY, q, cv2.IMWRITE_JPEG_PROGRESSIVE, 1, cv2.IMWRITE_JPEG_OPTIMIZE, 1])
        if os.path.getsize(pad) <= maxkb * 1024: break
    return q, os.path.getsize(pad) // 1024, img.shape[1], img.shape[0]

if __name__ == '__main__':
    for f in sys.argv[1:]:
        img = cv2.imread(f); H, W = img.shape[:2]
        k, r, n = fit(verticalen(img), W)
        print(os.path.basename(f), 'lijnen', n, 'k=%.6f r=%.4f' % (k, r), 'helling links %.2f° rechts %.2f°' % (np.degrees(np.arctan(k * (-W / 2) + r)), np.degrees(np.arctan(k * (W / 2) + r))))
