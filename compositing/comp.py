import cv2, numpy as np, json, sys, subprocess
vid, prod, trk, out = sys.argv[1:5]
only = [int(x) for x in sys.argv[5].split(',')] if len(sys.argv) > 5 else None
W, H = 1920, 1080
# ---------- product layer in reference-frame coordinates ----------
P = cv2.imread(prod, -1).astype(np.float32) / 255
BOTTLE_H, BOTTLE_PX = 232, 1130          # target bottle height in px  /  bottle height in cutout
k = BOTTLE_H / BOTTLE_PX
ph, pw = int(P.shape[0] * k), int(P.shape[1] * k)
P = cv2.resize(P, (pw, ph), interpolation=cv2.INTER_AREA)
CX, BASE = 1622, 938                      # centre x, base line (on the counter, just behind the bell)
x0, y0 = CX - pw // 2, BASE - ph + 3
rgb, a = P[:, :, :3].copy(), P[:, :, 3].copy()
# grade: warm tungsten, lower exposure and saturation, light from above
hsv = cv2.cvtColor(rgb, cv2.COLOR_BGR2HSV); hsv[:, :, 1] *= 0.90; rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
rgb = rgb * np.array([0.70, 0.84, 0.97], np.float32)            # BGR warm
ramp = np.linspace(1.0, 0.62, ph, dtype=np.float32)[:, None, None]  # top lit, base in shade
rgb = rgb * ramp * 0.86
rgb = 0.025 + rgb * 0.97                                         # lift blacks to the plate's
rgb = np.clip(rgb, 0, 1) ** 1.05
rgb = cv2.GaussianBlur(rgb, (0, 0), 0.75); a = cv2.GaussianBlur(a, (0, 0), 0.6)
def canvas(c=1): return np.zeros((H, W, c), np.float32) if c > 1 else np.zeros((H, W), np.float32)
L_rgb, L_a = canvas(3), canvas()
L_rgb[y0:y0+ph, x0:x0+pw] = rgb * a[:, :, None]; L_a[y0:y0+ph, x0:x0+pw] = a
# contact shadow + soft occlusion from the base silhouette
foot = canvas()
for c in range(pw):
    ys = np.nonzero(a[:, c] > 0.5)[0]
    if len(ys) and ys.max() > ph * 0.75: foot[y0 + ys.max() - 3:y0 + ys.max() + 3, x0 + c] = 1
sh = 0.75 * cv2.GaussianBlur(foot, (0, 0), 3) / max(cv2.GaussianBlur(foot, (0, 0), 3).max(), 1e-6)
amb = cv2.dilate(foot, np.ones((9, 15), np.uint8)); sh = np.clip(sh + 0.35 * cv2.GaussianBlur(amb, (0, 0), 9), 0, 0.8)
sh[:BASE-45] = 0
# reflection in the steel: flipped, squashed, blurred, fading
fl = cv2.flip(np.dstack([rgb * a[:, :, None], a]), 0)
rh = int(ph * 0.55); fl = cv2.resize(fl, (pw, rh))
fade = np.clip(1 - np.arange(rh) / 26.0, 0, 1)[:, None] * 0.22
R_rgb, R_a = canvas(3), canvas()
yb = BASE + 1; R_rgb[yb:yb+rh, x0:x0+pw] = fl[:, :, :3] * fade[:, :, None]; R_a[yb:yb+rh, x0:x0+pw] = fl[:, :, 3] * fade
R_rgb, R_a = cv2.GaussianBlur(R_rgb, (0, 0), 2.5), cv2.GaussianBlur(R_a, (0, 0), 2.5)
# ---------- per-frame ----------
T = {int(k): np.array(v) for k, v in json.load(open(trk)).items()}
FIRST, LAST = min(T), max(T)
def M(i): return T[min(max(i, FIRST), LAST)]
def warp(img, A): return cv2.warpAffine(img, A[:2], (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
COVER_FROM, CARD = 234, 258
cap = cv2.VideoCapture(vid)
clean = None; bbox = (x0 - 20, y0 - 20, x0 + pw + 20, BASE + 40)
enc = None if only else subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', '50', '-i', '-',
        '-i', vid, '-map', '0:v', '-map', '1:a?', '-c:v', 'libx264', '-crf', '12', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-c:a', 'copy', out], stdin=subprocess.PIPE)
rng = np.random.default_rng(7); i = -1
while True:
    ok, f = cap.read(); i += 1
    if not ok: break
    if i == COVER_FROM - 4: clean = f.astype(np.float32)
    if FIRST + 10 <= i < CARD and (only is None or i in only):
        # motion blur: sample the move across half a frame
        A0, A1 = M(i - 1), M(i)
        disp = np.linalg.norm((A1 - A0) @ [CX, BASE - 110, 1])
        n = int(np.clip(disp / 1.5, 1, 9))
        acc_c, acc_a, acc_s, acc_rc, acc_ra = 0, 0, 0, 0, 0
        for t in (np.linspace(-0.25, 0.25, n) if n > 1 else [0]):
            A = A1 + t * (A1 - A0)
            acc_c = acc_c + warp(L_rgb, A); acc_a = acc_a + warp(L_a, A); acc_s = acc_s + warp(sh, A)
            acc_rc = acc_rc + warp(R_rgb, A); acc_ra = acc_ra + warp(R_a, A)
        c, al, s, rc, ra = acc_c / n, acc_a / n, acc_s / n, acc_rc / n, acc_ra / n
        hold = np.ones((H, W), np.float32)
        if i >= COVER_FROM and clean is not None:
            d = np.abs(f.astype(np.float32) - clean).max(2)
            d = cv2.GaussianBlur(d, (0, 0), 1.2)
            m = np.clip((d - 12) / 16, 0, 1)
            m = cv2.dilate(m, np.ones((5, 5), np.uint8))
            hold = 1 - cv2.GaussianBlur(m, (0, 0), 1.5)
        g = f.astype(np.float32) / 255
        g = g * (1 - (s * hold)[:, :, None])
        g = g * (1 - (ra * hold)[:, :, None]) + rc * hold[:, :, None]
        al = al * hold
        grain = rng.normal(0, 0.012, (H, W, 1)).astype(np.float32)
        g = g * (1 - al[:, :, None]) + (c * hold[:, :, None] + grain * al[:, :, None])
        f = np.clip(g * 255 + 0.5, 0, 255).astype(np.uint8)
    if only:
        if i in only: cv2.imwrite(f'{out}_{i}.png', f)
        if i >= max(only): break
    else: enc.stdin.write(f.tobytes())
if enc: enc.stdin.close(); enc.wait()
