# Product track from direct measurements on the counter:
#  - height: the counter's bright front edge, measured right under the pack in every frame
#  - horizontal: bell (front depth) and back-counter motion, weighted to the pack's depth
#  - scale and roll: back track (wide, stable)
# then smoothed over the source's distinct pictures (it repeats each picture twice during the move).
import cv2, numpy as np, json, sys
vid, tr2, wide, out = sys.argv[1:5]
d = json.load(open(tr2)); Tf = {int(k): np.array(v) for k, v in d['front'].items()}; Tb = {int(k): np.array(v) for k, v in d['back'].items()}
T0 = {int(k): np.array(v) for k, v in json.load(open(wide)).items()}
REF, CARD = 150, 262
ANCHOR = np.array([1631.0, 955.0])     # pack front corner (reference frame)
EDGE_X, EDGE_Y = 1640, 962.5           # front edge right under it (reference frame)
BELL = np.array([1380.0, 930.0]); W_FRONT = 0.6
K_EDGE = float(sys.argv[5]) if len(sys.argv) > 5 else 0.0
cap = cv2.VideoCapture(vid); fr = []
while True:
    ok, f = cap.read()
    if not ok: break
    fr.append(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32))
def sc(M): return np.sqrt(abs(np.linalg.det(M[:2, :2])))
def ang(M): return np.arctan2(M[1, 0], M[0, 0])
lo = min(Tb); hi = CARD
raw = {}
for i in range(lo, hi + 1):
    B = Tb[i]; s = sc(B); r = ang(B)
    xb = (B @ [*ANCHOR, 1])[0]
    bell = (Tf[i] if i in Tf else B) @ [*BELL, 1]
    xf = bell[0] + s * (ANCHOR[0] - BELL[0])
    x = W_FRONT * xf + (1 - W_FRONT) * xb
    # height: bell base (front of the counter, same surface) carried to the pack with the back track's scale/roll
    dxp, dyp = ANCHOR[0] - BELL[0], ANCHOR[1] - BELL[1]
    y = bell[1] + s * (np.sin(r) * dxp + np.cos(r) * dyp)
    # parallax between the bell's spot and the pack's spot grows with the pull-back (fitted on the front edge)
    y += K_EDGE * (s - 1.0)
    raw[i] = (x, y, s, r)
# entry frames (before the tracks start): continue with the wide track's motion
f0 = lo; C0 = None
def mat(x, y, s, r):
    c, sn = s * np.cos(r), s * np.sin(r)
    tx = x - (c * ANCHOR[0] - sn * ANCHOR[1]); ty = y - (sn * ANCHOR[0] + c * ANCHOR[1])
    return np.array([[c, -sn, tx], [sn, c, ty], [0, 0, 1.0]])
# distinct pictures: the background actually moved since the previous frame
md = {i: float(np.abs(fr[i] - fr[i - 1])[::4, ::4].mean()) for i in range(lo, hi + 2)}
pics = [lo]
for i in range(lo + 1, hi + 1):
    if md[i] > 1.4 * max(min(md[i - 1], md[i + 1]), 0.3) and md[i] > 0.9: pics.append(i)
X = np.array([raw[i] for i in pics])
# robust smoothing over pictures: median of 3 then gaussian
Xm = X.copy()
for j in range(1, len(X) - 1): Xm[j] = np.median(X[j - 1:j + 2], axis=0)
idx = np.arange(len(X)); Y = np.empty_like(Xm)
for j in range(len(X)):
    sig = 1.2 if pics[j] < 140 else 3.0
    w = np.exp(-0.5 * ((idx - j) / sig) ** 2); w /= w.sum(); Y[j] = w @ Xm
S = dict(zip(pics, Y)); T = {}; cur = lo
for i in range(lo, hi + 1):
    if i in S: cur = i
    T[i] = mat(*S[cur])
C = T[lo] @ np.linalg.inv(T0[lo])
for i in range(min(T0), lo): T[i] = C @ T0[i]
json.dump({k: v.tolist() for k, v in sorted(T.items())}, open(out, 'w'))
print('pictures', len(pics), 'of', hi - lo + 1)
