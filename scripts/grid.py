"""A crop of one frame with a pixel grid, to read the rails by eye: grid.py CLIPFILE T X0 Y0 X1 Y1 SCALE STEP OUT.png (all in the clip's own pixels)."""
import sys
from common import *
p, t = sys.argv[1], float(sys.argv[2]); x0, y0, x1, y1 = map(int, sys.argv[3:7]); k, step = float(sys.argv[7]), int(sys.argv[8]); f = setup_frame(dict(path=p, setup_t=t))
c = cv2.resize(f[y0:y1, x0:x1], None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
for v, o, n in ((x0, 0, x1), (y0, 1, y1)):
    for g in range((v // step + 1) * step, n, step):
        q = int((g - v) * k); a, b = ((q, 0), (q, c.shape[0])) if o == 0 else ((0, q), (c.shape[1], q))
        cv2.line(c, a, b, (0, 255, 255), 1); cv2.putText(c, str(g), (q + 2, 12) if o == 0 else (2, q - 2), 0, .42, (0, 0, 255), 1, cv2.LINE_AA)
cv2.imwrite(sys.argv[9], c)
