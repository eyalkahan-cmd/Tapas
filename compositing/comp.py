# Plant the product cutout on the counter of the JUDE shot.
# Writes only an RGBA layer and lets ffmpeg overlay it, so every pixel outside the products
# (and the whole logo card) stays exactly as in the source.
import cv2, numpy as np, json, sys, subprocess
vid, prod, trk, out = sys.argv[1:5]
only = [int(x) for x in sys.argv[5].split(',')] if len(sys.argv) > 5 else None
W, H = 1920, 1080
# ---------- placement (reference frame 150) ----------
BOTTLE_H, BOTTLE_PX = 220, 1130          # bottle height on screen / in the cutout
CORNER_SRC = (615, 1231)                 # pack's front bottom corner in the cutout
CORNER_DST = (1631, 955)                 # ... on the counter, just behind the front edge
P = cv2.imread(prod, -1).astype(np.float32) / 255
k = BOTTLE_H / BOTTLE_PX
ph, pw = round(P.shape[0] * k), round(P.shape[1] * k)
P = cv2.resize(P, (pw, ph), interpolation=cv2.INTER_AREA)
x0, y0 = round(CORNER_DST[0] - CORNER_SRC[0] * k), round(CORNER_DST[1] - CORNER_SRC[1] * k)
rgb, a = P[:, :, :3].copy(), P[:, :, 3].copy()
# grade: warm tungsten, lower exposure, light from above
hsv = cv2.cvtColor(rgb, cv2.COLOR_BGR2HSV); hsv[:, :, 1] *= 0.90; rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
rgb = rgb * np.array([0.70, 0.84, 0.97], np.float32)
rgb = rgb * np.linspace(1.0, 0.62, ph, dtype=np.float32)[:, None, None] * 0.86
rgb = np.clip(0.025 + rgb * 0.97, 0, 1) ** 1.05
rgb = cv2.GaussianBlur(rgb, (0, 0), 0.75); a = cv2.GaussianBlur(a, (0, 0), 0.6)
def canvas(c=1): return np.zeros((H, W, c) if c > 1 else (H, W), np.float32)
L_rgb, L_a = canvas(3), canvas()
L_rgb[y0:y0+ph, x0:x0+pw] = rgb * a[:, :, None]; L_a[y0:y0+ph, x0:x0+pw] = a
# contact shadow along each column's base + soft occlusion
foot = canvas()
for c in range(pw):
    ys = np.nonzero(a[:, c] > 0.5)[0]
    if len(ys) and ys.max() > ph * 0.7: foot[y0 + ys.max() - 3:y0 + ys.max() + 3, x0 + c] = 1
sh = cv2.GaussianBlur(foot, (0, 0), 3); sh = 0.75 * sh / max(sh.max(), 1e-6)
amb = cv2.dilate(foot, np.ones((9, 15), np.uint8)); sh = np.clip(sh + 0.35 * cv2.GaussianBlur(amb, (0, 0), 9), 0, 0.8)
sh *= (1 - L_a)                                       # no shadow on the products themselves
# reflection in the steel, per column below its base, fading
R_rgb, R_a = canvas(3), canvas()
for c in range(pw):
    ys = np.nonzero(a[:, c] > 0.5)[0]
    if not len(ys) or ys.max() < ph * 0.7: continue
    b = ys.max(); n = min(26, b)
    seg = np.arange(n); src_rows = b - (seg * 1.8).astype(int).clip(0, b)
    f = (1 - seg / 26.0) * 0.22
    R_rgb[y0 + b + 1:y0 + b + 1 + n, x0 + c] = rgb[src_rows, c] * (a[src_rows, c] * f)[:, None]
    R_a[y0 + b + 1:y0 + b + 1 + n, x0 + c] = a[src_rows, c] * f
R_rgb, R_a = cv2.GaussianBlur(R_rgb, (0, 0), 2.5), cv2.GaussianBlur(R_a, (0, 0), 2.5)
# one premultiplied layer: shadow, then reflection, then product
def over(C, A, c2, a2): return c2 + C * (1 - a2)[:, :, None], a2 + A * (1 - a2)
C0, A0 = canvas(3), sh.copy()
C0, A0 = over(C0, A0, R_rgb, R_a)
C0, A0 = over(C0, A0, L_rgb, L_a)
# ---------- per frame ----------
T = {int(kk): np.array(v) for kk, v in json.load(open(trk)).items()}
FIRST, LAST = min(T), max(T)
def M(i): return T[min(max(i, FIRST), LAST)]
def warp(img, A): return cv2.warpAffine(img, A[:2], (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
COVER_FROM, CARD = 234, 258
anchor = np.array([CORNER_DST[0], CORNER_DST[1] - 110, 1.0])
cap = cv2.VideoCapture(vid); clean = None
enc = None if only else subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-i', vid,
    '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{W}x{H}', '-r', '50', '-i', '-',
    '-filter_complex', '[1:v]scale=out_color_matrix=bt709:out_range=tv,format=yuva420p[l];[0:v][l]overlay=format=yuv420:shortest=1[v]', '-map', '[v]', '-map', '0:a?',
    '-c:v', 'libx264', '-crf', '12', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-c:a', 'copy', out], stdin=subprocess.PIPE)
rng = np.random.default_rng(7); i = -1
while True:
    ok, f = cap.read(); i += 1
    if not ok: break
    if i == COVER_FROM - 4: clean = f.astype(np.float32)
    C = A = None
    if FIRST <= i < CARD and (only is None or i in only):
        # the source repeats each picture twice: take the motion over two frames, so every frame gets the same blur
        A1 = M(i); vel = (M(i + 1) - M(i - 1)) / 2.0
        n = int(np.clip(np.linalg.norm(vel @ anchor) / 1.2, 1, 11))
        ts = np.linspace(-0.5, 0.5, n) if n > 1 else [0.0]
        C = sum(warp(C0, A1 + t * vel) for t in ts) / len(ts)
        A = sum(warp(A0, A1 + t * vel) for t in ts) / len(ts)
        if i >= COVER_FROM and clean is not None:
            # only large, solid changes (the cloche rim, the logo's white) hide the products; noise does not
            d = np.abs(cv2.GaussianBlur(f.astype(np.float32), (0, 0), 2.5) - cv2.GaussianBlur(clean, (0, 0), 2.5)).max(2)
            m = (d > 35).astype(np.uint8)
            m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
            m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))).astype(np.float32)
            soft = np.clip((d - 20) / 30, 0, 1)                    # follows the rim's soft (out-of-focus) edge
            m = np.maximum(m * soft, cv2.erode(m, np.ones((9, 9), np.uint8)))
            # the cloche: the logo's white plus its dark rim. The rim is invisible to the difference over the dark
            # counter, so measure its thickness where it crosses bright things and cover out to its outer edge.
            gf = cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (0, 0), 2).astype(np.float32)
            gc = cv2.GaussianBlur(cv2.cvtColor(clean.astype(np.uint8), cv2.COLOR_BGR2GRAY), (0, 0), 2).astype(np.float32)
            white = ((gf > 205) & (gc < 185)).astype(np.uint8)
            white = cv2.morphologyEx(white, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
            n, lab, st, _ = cv2.connectedComponentsWithStats(white)
            white = np.isin(lab, [j for j in range(1, n) if st[j, cv2.CC_STAT_AREA] > 8000]).astype(np.uint8)
            if white.any():
                dist = cv2.distanceTransform(1 - white, cv2.DIST_L2, 5)
                dark = ((gc - gf) > 40) & (gc > 110) & (white == 0) & (dist < 120)   # rim over bright background
                width = (np.percentile(dist[dark], 85) if dark.sum() > 200 else 45) + 6
                cover = np.clip((width - dist) / 10, 0, 1)
                m = np.maximum(m, cover)
            hold = 1 - cv2.GaussianBlur(m, (0, 0), 2.0)
            C, A = C * hold[:, :, None], A * hold
        Cg = C + rng.normal(0, 0.012, (H, W, 1)).astype(np.float32) * (A > 0.2)[:, :, None] * A[:, :, None]
        un = np.where(A[:, :, None] > 1e-4, Cg / np.maximum(A, 1e-4)[:, :, None], 0)
        layer = np.dstack([un[:, :, ::-1], A]).clip(0, 1)
        layer = (layer * 255 + 0.5).astype(np.uint8)
    else:
        layer = np.zeros((H, W, 4), np.uint8)
    if only:
        if i in only:
            g = f.astype(np.float32) / 255; L = layer.astype(np.float32) / 255
            g = g * (1 - L[:, :, 3:]) + L[:, :, 2::-1] * L[:, :, 3:]
            cv2.imwrite(f'{out}_{i}.png', (g * 255).astype(np.uint8))
        if i >= max(only): break
    else: enc.stdin.write(layer.tobytes())
if enc: enc.stdin.close(); enc.wait()
