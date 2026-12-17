import cv2, numpy as np, sys
src, out = sys.argv[1], sys.argv[2]
im = cv2.imread(src, cv2.IMREAD_COLOR)
h, w = im.shape[:2]
print(w, h)
# background = near-white connected to border
dist = 255 - im.min(axis=2).astype(np.int16)  # how far from white
cand = (dist < 40).astype(np.uint8)
mask = np.zeros((h+2, w+2), np.uint8)
ff = cand.copy()
for x in range(0, w, 5):
    for y in (0, h-1):
        if ff[y, x] == 1: cv2.floodFill(ff, mask, (x, y), 2)
for y in range(0, h, 5):
    for x in (0, w-1):
        if ff[y, x] == 1: cv2.floodFill(ff, mask, (x, y), 2)
bg = (ff == 2).astype(np.uint8)
fg = 1 - bg
# keep the largest components only (pack + bottle)
n, lab, st, _ = cv2.connectedComponentsWithStats(fg)
keep = np.zeros_like(fg)
for i in range(1, n):
    if st[i, cv2.CC_STAT_AREA] > 20000: keep[lab == i] = 1
# fill interior holes
cnts, _ = cv2.findContours(keep, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
keep = np.zeros_like(keep); cv2.drawContours(keep, cnts, -1, 1, -1)
# eat the grey AI halo, then soften the edge
keep = cv2.erode(keep, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
a = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 1.6)
a = np.clip((a - 0.5) * 2.2 + 0.5, 0, 1)
x, y, bw, bh = cv2.boundingRect(keep)
pad = 6
rgba = np.dstack([im, (a * 255).astype(np.uint8)])[y-pad:y+bh+pad, x-pad:x+bw+pad]
cv2.imwrite(out, rgba)
print('crop', x, y, bw, bh)
