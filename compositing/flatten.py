# Re-seat the six-pack for a near counter-level camera: flatten its bottom "V" (shot from above)
import cv2, numpy as np, sys
src, out = sys.argv[1], sys.argv[2]
p = cv2.imread(src, -1); a = p[:, :, 3]; h, w = a.shape
ANCHOR, SPLIT = 380, 852            # rows above ANCHOR untouched; columns >= SPLIT are the single bottle
bot = np.array([np.nonzero(a[:, x] > 128)[0].max() if (a[:, x] > 128).any() else h - 1 for x in range(w)], np.float32)
bot = cv2.GaussianBlur(bot[None], (0, 0), 6)[0]
cx = int(np.argmax(bot[:SPLIT])); yc = bot[cx]           # front corner of the pack
LDROP, RDROP = 55.0, 35.0                                # residual V depth at a ~5 deg camera
tgt = bot.copy()
for x in range(SPLIT):
    if x <= cx: tgt[x] = yc - LDROP * (cx - x) / cx
    else: tgt[x] = yc - RDROP * (x - cx) / (SPLIT - cx)
ramp = np.clip((SPLIT + 12 - np.arange(w)) / 12.0, 0, 1)    # blend to no change at the bottle
tgt = bot + (tgt - bot) * ramp
yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
f = (bot - ANCHOR) / np.maximum(tgt - ANCHOR, 1)
mapy = np.where(yy > ANCHOR, ANCHOR + (yy - ANCHOR) * f[None, :], yy).astype(np.float32)
o = cv2.remap(p, xx, mapy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
cv2.imwrite(out, o)
print('front corner', cx, yc, 'left', bot[15], '->', tgt[15], 'right', bot[SPLIT-5], '->', tgt[SPLIT-5])
