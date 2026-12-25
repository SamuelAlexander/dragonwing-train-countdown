"""Regions of setup frames, enlarged, with pixel rulers, to mark rails by eye.
rulers.py OUT.jpg PNG:x,y,w[:every] ...   (4:3 regions, two per row; a config name after = draws its rails)"""
import sys
import cv2, numpy as np
T = []
for a in sys.argv[2:]:
    p = a.split(":"); im = cv2.imread(p[0]); x, y, w = (int(v) for v in p[1].split(",")); h = w * 3 // 4; s = 960 / w
    e = int(p[2]) if len(p) > 2 else max(5, int(round(w / 12 / 5)) * 5)
    v = np.zeros((720, 960, 3), np.uint8); c = im[y:y + h, x:x + w]; m = c.mean()
    if m < 90: c = np.clip(255 * (c / 255.0) ** (np.log(.42) / np.log(m / 255)), 0, 255).astype(np.uint8)   # dark clips
    c = cv2.resize(c, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC); v[:c.shape[0], :c.shape[1]] = c[:720, :960]
    for q in range(x - x % -e, x + w, e):
        X = int((q - x + .5) * s); cv2.line(v, (X, 16), (X, 26), (255, 255, 0), 1); cv2.putText(v, str(q), (X - 14, 12), 0, .42, (255, 255, 0), 1)
    for q in range(y - y % -e, y + h, e):
        Y = int((q - y + .5) * s); cv2.line(v, (34, Y), (960, Y), (0, 255, 255) if q % (5 * e) == 0 else (0, 150, 150), 1); cv2.putText(v, str(q), (2, Y + 4), 0, .42, (0, 255, 255), 1)
    T.append(v)
if len(T) % 2: T.append(np.zeros_like(T[0]))
cv2.imwrite(sys.argv[1], np.vstack([np.hstack(T[i:i + 2]) for i in range(0, len(T), 2)]))
