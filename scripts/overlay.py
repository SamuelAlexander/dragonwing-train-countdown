"""Rails, arrival line and gauge fit drawn on the setup frame, far part enlarged. overlay.py OUT.jpg CLIP..."""
import sys
from common import *
T = []
for n in sys.argv[2:]:
    c = load_config(n); im = setup_frame(c); L, R = np.array(c["rail_left"]), np.array(c["rail_right"]); H, W = im.shape[:2]
    far = np.vstack([L[L[:, 1].argmin()], R[R[:, 1].argmin()]]).mean(0); row = []
    for w in (W, W // 4, W // 12):
        h = w * 9 // 16; x = int(np.clip(far[0] - w / 2, 0, W - w)); y = int(np.clip(far[1] - h * .3, 0, H - h)); s = 640 / w
        v = cv2.resize(im[y:y + h, x:x + w], (640, 360), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
        if v.mean() < 80: v = np.clip(v * (100 / v.mean()), 0, 255).astype(np.uint8)
        for P, col in ((L, (255, 255, 0)), (R, (80, 80, 255))):
            for p in P: cv2.circle(v, (int((p[0] - x + .5) * s * 16), int((p[1] - y + .5) * s * 16)), 24, col, -1, cv2.LINE_AA, 4)
        a = [((np.interp(c["line_y"], Q[Q[:, 1].argsort()][:, 1], Q[Q[:, 1].argsort()][:, 0]) - x) * s, (c["line_y"] - y) * s) for Q in (L, R)]
        cv2.line(v, *[tuple(int(q) for q in p) for p in a], (0, 255, 255), 2); row.append(v)
    cv2.putText(row[0], n, (8, 26), 0, .9, (0, 255, 255), 2); T.append(np.hstack(row))
cv2.imwrite(sys.argv[1], np.vstack(T))
