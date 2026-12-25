"""Which trail is on which train, for a check by eye: the first, a middle and the last box of every trail that lasted 1 s or more or ever owned a number.
trail_sheet.py CLIP OUT.jpg [--model w8a8] [--dir results/r3]. The box is drawn from the saved trail (bottom, middle, height), in the setup frame's pixels."""
import argparse, csv
from common import *

a = argparse.ArgumentParser(); a.add_argument("clip"); a.add_argument("out"); a.add_argument("--model", default="w8a8"); a.add_argument("--dir", default="results/r2"); a = a.parse_args()
c = load_config(a.clip); W, H = c["size"]; reg = Registrar(setup_frame(c), c.get("mask")); T = c.get("arrival_t", 0); rd = lambda s: list(csv.DictReader(open(ROOT / f"{a.dir}/eta/{a.clip}.{a.model}{s}.csv")))
num = {e["trail"] for e in rd("") if e["shown"] == "1"}; tr = {}
for g in rd(".trails"): tr.setdefault(g["trail"], []).append(g)
sheet = []
for k, g in tr.items():
    if k not in num and float(g[-1]["t"]) - float(g[0]["t"]) < 1: continue
    row = []
    for b in (g[0], g[len(g) // 2], g[-1]):
        t = float(b["t"]); im = setup_frame(dict(path=c["path"], setup_t=t + 0.001)); M, _, _ = reg(im)
        if M is not None: im = cv2.warpAffine(im, M, (W, H))
        h = float(b["height"]); y = float(b["bottom"] or H); x = float(b["x"]); s = max(150.0, 1.3 * h); x0, y0 = int(np.clip(x - 1.2 * s, 0, max(0, W - 2.4 * s))), int(np.clip(y - 1.3 * s, 0, max(0, H - 1.6 * s)))
        cv2.line(im, (int(x - h / 2), int(y)), (int(x + h / 2), int(y)), (0, 255, 255), 2); cv2.line(im, (int(x), int(y)), (int(x), int(y - h)), (0, 255, 255), 2)
        v = cv2.resize(im[y0:y0 + int(1.6 * s), x0:x0 + int(2.4 * s)], (480, 320), interpolation=cv2.INTER_CUBIC)
        cv2.putText(v, f"{a.clip} #{k} t={t:.1f} {T - t:.1f} s out {'NUMBER' if k in num else ''}", (6, 20), 0, .55, (0, 0, 255), 2); row.append(v)
    sheet.append(np.hstack(row))
cv2.imwrite(a.out, np.vstack(sheet[:12]) if sheet else np.zeros((320, 1440, 3), np.uint8)); print(a.clip, len(sheet), "trails, with a number:", sorted(num))
