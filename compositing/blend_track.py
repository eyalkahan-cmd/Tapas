# Product track = similarity fitted to points on the counter around the products:
# front points (bell base, front edge) from the FRONT track, back-edge points from the BACK track.
import cv2, numpy as np, json, sys
src, out = sys.argv[1], sys.argv[2]
d = json.load(open(src)); Tf = {int(k): np.array(v) for k, v in d['front'].items()}; Tb = {int(k): np.array(v) for k, v in d['back'].items()}
front_pts = np.array([[1335, 942], [1425, 942], [1380, 905], [1560, 968], [1640, 962], [1720, 956]], np.float32)
back_pts = np.array([[1480, 908], [1580, 908], [1680, 908], [1780, 906], [1860, 905]], np.float32)
src_pts = np.vstack([front_pts, back_pts])
T = {}
for i in sorted(Tb):
    if i in Tf:
        dst = np.vstack([cv2.transform(front_pts[None], Tf[i][:2])[0], cv2.transform(back_pts[None], Tb[i][:2])[0]])
        A, _ = cv2.estimateAffinePartial2D(src_pts, dst, method=cv2.LMEDS)
        T[i] = np.vstack([A, [0, 0, 1]])
    else:
        T[i] = Tb[i]
# hand-over from the fit to the back track before the front track ends (camera nearly still there)
for i in range(110, 131):
    w = (i - 110) / 20.0; w = w * w * (3 - 2 * w)
    T[i] = (1 - w) * T[i] + w * Tb[i]
# before the front/back tracks start, continue with the relative motion of the wide first-pass track,
# so the products slide in from the frame edge instead of popping in
if len(sys.argv) > 3:
    T0 = {int(k): np.array(v) for k, v in json.load(open(sys.argv[3])).items()}
    f0 = min(T); C = T[f0] @ np.linalg.inv(T0[f0])
    for i in range(min(T0), f0): T[i] = C @ T0[i]
json.dump({k: v.tolist() for k, v in sorted(T.items())}, open(out, 'w'))
P = np.array([1631, 900, 1.0]); tr = np.array([(T[i] @ P)[:2] for i in sorted(T)])
acc = np.linalg.norm(np.diff(tr[::2], 2, axis=0), axis=1)   # every other frame (source repeats pictures)
print('frames', min(T), max(T), 'acceleration px: median %.2f p95 %.2f max %.2f' % (np.median(acc), np.percentile(acc, 95), acc.max()))
