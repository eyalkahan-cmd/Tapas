# Split the cutout into pack and bottle, move the bottle back (up) so it stands on the counter, not on its edge.
# The pack itself is left exactly as photographed (no warp).
import cv2, numpy as np, sys
src, out, dy = sys.argv[1], sys.argv[2], int(sys.argv[3])
p = cv2.imread(src, -1).astype(np.float32); h, w = p.shape[:2]
SPLIT = 856
pack = p.copy(); pack[:, SPLIT:] = 0
bott = np.zeros_like(p); bott[:, SPLIT:] = p[:, SPLIT:]
bott = np.roll(bott, -dy, axis=0); bott[h - dy:] = 0
a = bott[:, :, 3:4] / 255
o = bott[:, :, :3] * a + pack[:, :, :3] * (pack[:, :, 3:4] / 255) * (1 - a)
oa = bott[:, :, 3:4] + pack[:, :, 3:4] * (1 - a)
o = np.where(oa > 0, o / np.maximum(oa / 255, 1e-6), 0)
cv2.imwrite(out, np.dstack([o, oa]).clip(0, 255).astype(np.uint8))
