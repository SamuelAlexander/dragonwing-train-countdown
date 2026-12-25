"""Stills around the arrival with the line drawn, to read the true arrival by eye. arrival_strip.py CLIP T0 T1 OUT [FPS]"""
import sys
from common import *
c = load_config(sys.argv[1]); t0, t1 = float(sys.argv[2]), float(sys.argv[3])
ref = setup_frame(c); reg = Registrar(ref, c.get("mask"))
ends = [[np.interp(c["line_y"], *np.array(sorted(c[r], key=lambda q: q[1]))[:, ::-1].T), c["line_y"]] for r in ("rail_left", "rail_right")]
F = list(frames(c["path"], float(sys.argv[5]) if len(sys.argv) > 5 else 10, t0, t1)); tiles = []
for t, im in F:
    M, inl, res = reg(im); im = im.copy()
    if M is not None:
        a, b = warp(invert(M), ends); d = (b - a) * 0.6
        cv2.line(im, tuple(int(v) for v in a - d), tuple(int(v) for v in b + d), (0, 255, 255), 3)
        cx, cy = (a + b) / 2
    s = c.get("strip", 460); x = int(np.clip(cx - s / 2, 0, im.shape[1] - s)); y = int(np.clip(cy - s * 0.6, 0, im.shape[0] - s))
    v = cv2.resize(im[y:y + s, x:x + s], (300, 300)); cv2.putText(v, f"{t:.1f}s", (6, 24), 0, .8, (0, 255, 255), 2); tiles.append(v)
while len(tiles) % 5: tiles.append(np.zeros_like(tiles[0]))
cv2.imwrite(sys.argv[4], np.vstack([np.hstack(tiles[i:i + 5]) for i in range(0, len(tiles), 5)]))
