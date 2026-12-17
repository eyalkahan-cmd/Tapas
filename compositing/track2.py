# Two depth tracks: FRONT (bell, front of the counter) and BACK (back counter right behind the products).
# The product track is a blend of the two by depth.
import cv2, numpy as np, json, sys
vid, out = sys.argv[1], sys.argv[2]
REF, LO, HI = 150, 56, 262
cap = cv2.VideoCapture(vid); fr = []
while True:
    ok, f = cap.read()
    if not ok: break
    fr.append(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY))
def to3(A): return np.vstack([A, [0, 0, 1]])
def track(roi, lo, hi):
    roi = np.array(roi, np.float32); T = {REF: np.eye(3)}
    def step(a, b, Ta):
        poly = cv2.perspectiveTransform(roi[None], Ta)[0].astype(np.int32)
        m = np.zeros_like(fr[a]); cv2.fillPoly(m, [poly], 255)
        p = cv2.goodFeaturesToTrack(fr[a], 400, 0.003, 4, mask=m, blockSize=5)
        if p is None or len(p) < 12: return Ta, 0
        q, st, _ = cv2.calcOpticalFlowPyrLK(fr[a], fr[b], p, None, winSize=(31, 31), maxLevel=5)
        r, st2, _ = cv2.calcOpticalFlowPyrLK(fr[b], fr[a], q, None, winSize=(31, 31), maxLevel=5)
        good = (st[:, 0] == 1) & (st2[:, 0] == 1) & (np.linalg.norm((r - p)[:, 0], axis=1) < 0.7)
        if good.sum() < 10: return Ta, 0
        A, inl = cv2.estimateAffinePartial2D(p[good], q[good], method=cv2.RANSAC, ransacReprojThreshold=1.5)
        return to3(A) @ Ta, int(inl.sum())
    for a in range(REF, hi): T[a + 1], _ = step(a, a + 1, T[a])
    for a in range(REF, lo, -1): T[a - 1], _ = step(a, a - 1, T[a])
    return T
FRONT = [[1290, 850], [1470, 850], [1470, 995], [1290, 995]]      # bell and the counter around it
BACK = [[1440, 770], [1900, 770], [1900, 912], [1440, 912]]        # back counter panel, plate bottoms, pot base
Tf = track(FRONT, LO, 130)        # after ~2.6 s the hand covers the bell; the camera is still by then
Tb = track(BACK, LO, HI)
P = np.array([1631, 930, 1.0])
for i in range(LO, 131, 8):
    print(i, 'front', (Tf[i] @ P)[:2].round(1), 'back', (Tb[i] @ P)[:2].round(1), 'gap', ((Tf[i] - Tb[i]) @ P)[:2].round(1))
json.dump({'front': {k: v.tolist() for k, v in Tf.items()}, 'back': {k: v.tolist() for k, v in Tb.items()}}, open(out, 'w'))
