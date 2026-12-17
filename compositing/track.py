import cv2, numpy as np, json, sys
vid, out = sys.argv[1], sys.argv[2]
REF, LO, HI = 150, 40, 262
S = 0.5
cap = cv2.VideoCapture(vid); fr = []
while True:
    ok, f = cap.read()
    if not ok: break
    fr.append(cv2.cvtColor(cv2.resize(f, None, fx=S, fy=S, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY))
print('frames', len(fr))
H, W = fr[0].shape
# ROI in reference (full-res coords): counter band from the bell to the pot
roi = np.array([[1080, 780], [1920, 780], [1920, 1010], [1080, 1010]], np.float32) * S
def to3(A): return np.vstack([A, [0, 0, 1]])
T = {REF: np.eye(3)}
def step(a, b, Ta):
    poly = cv2.perspectiveTransform(roi[None], Ta)[0].astype(np.int32)
    m = np.zeros_like(fr[a]); cv2.fillPoly(m, [poly], 255)
    p = cv2.goodFeaturesToTrack(fr[a], 600, 0.005, 5, mask=m)
    q, st, _ = cv2.calcOpticalFlowPyrLK(fr[a], fr[b], p, None, winSize=(25, 25), maxLevel=4)
    r, st2, _ = cv2.calcOpticalFlowPyrLK(fr[b], fr[a], q, None, winSize=(25, 25), maxLevel=4)
    good = (st[:, 0] == 1) & (st2[:, 0] == 1) & (np.linalg.norm((r - p)[:, 0], axis=1) < 0.5)
    if good.sum() < 30:
        print('weak', a, b, int(good.sum())); return Ta, 0, 0
    A, inl = cv2.estimateAffinePartial2D(p[good], q[good], method=cv2.RANSAC, ransacReprojThreshold=1.0)
    return to3(A) @ Ta, int(good.sum()), int(inl.sum())
for a in range(REF, HI):
    T[a + 1], n, k = step(a, a + 1, T[a])
    if k < 40: print('inl', a, n, k)
for a in range(REF, LO, -1):
    T[a - 1], n, k = step(a, a - 1, T[a])
    if k < 40: print('inl', a, n, k)
# convert to full-res: X_full = Sinv * T * S
Sm = np.diag([S, S, 1]); Si = np.diag([1 / S, 1 / S, 1])
res = {k: (Si @ v @ Sm).tolist() for k, v in sorted(T.items())}
json.dump(res, open(out, 'w'))
for k in (40, 60, 80, 100, 125, 150, 200, 240, 262):
    M = np.array(res[k]); print(k, 'scale %.3f' % np.sqrt(abs(np.linalg.det(M[:2, :2]))), 'pt', (M @ [1378, 940, 1])[:2].round(1))
