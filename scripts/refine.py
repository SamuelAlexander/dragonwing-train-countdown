"""Snap clicked rails to the rail itself, below a pixel. refine.py CLIP... -> configs/CLIP.json (rail_* replaced, clicks kept)
For each row the brightness across the rail, averaged along it, is compared with a narrow bar of the rail's own width; the
best match within a tenth of the gauge of the click wins. Rows without a clear match are dropped. Always look at the overlay."""
import sys
from common import *


def snap(gray, pts, other, sign, n=28):
    p = np.array(sorted(pts, key=lambda q: q[1]), float); o = np.array(sorted(other, key=lambda q: q[1]), float); out = []
    y0, y1 = p[0, 1], p[-1, 1]; k = np.linspace(0, 1, n) ** 1.6
    for y in y0 + k * (y1 - y0):
        x = np.interp(y, p[:, 1], p[:, 0]); g = abs(np.interp(y, o[:, 1], o[:, 0]) - x)
        s = np.interp(y + 2, p[:, 1], p[:, 0]) - np.interp(y - 2, p[:, 1], p[:, 0]); s /= (min(y + 2, y1) - max(y - 2, y0)) or 1
        w = float(np.clip(0.18 * g, 2.0, 14)); r = np.arange(-2 * w, 2 * w + .01, 0.25); half = float(np.clip(0.05 * g, 1.0, 9))
        run = np.linspace(-1, 1, 13) * min(6, max(2, 0.06 * g))                  # rows averaged, along the rail's direction
        X = (x + r)[None] + (run * s)[:, None]; Y = np.repeat((y + run)[:, None], len(r), 1)
        v = np.median(cv2.remap(gray, X.astype(np.float32), Y.astype(np.float32), cv2.INTER_LINEAR), 0)
        q = np.array([v[np.abs(r - c) <= half].mean() - v[(np.abs(r - c) > half) & (np.abs(r - c) <= 2.2 * half)].mean() for c in r]) * sign
        q[np.abs(r) > w] = -1e9; i = int(q.argmax())
        if q[i] < 4 or i in (0, len(r) - 1) or abs(abs(r[i]) - w) < 0.3: continue
        d = q[i - 1] - 2 * q[i] + q[i + 1]; out.append([x + r[i] + (0.125 * (q[i - 1] - q[i + 1]) / d if d and abs(d) < 1e6 else 0), y])
    out = np.array(out)
    if len(out) < 8: return None, len(out)
    for _ in range(3):                                                        # drop rows that leave a smooth curve
        f = np.polyfit(out[:, 1], out[:, 0], 5 if len(out) > 14 else 3); e = out[:, 0] - np.polyval(f, out[:, 1]); m = max(0.4, 1.4826 * np.median(np.abs(e)))
        out = out[np.abs(e) < 3 * m]
    return np.round(out, 2).tolist(), len(out)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        f = ROOT / "configs" / f"{name}.json"; c = json.loads(f.read_text()); c2 = load_config(name)
        L, R = c.get("click_left", c["rail_left"]), c.get("click_right", c["rail_right"]); im = setup_frame(c2)
        gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32); s = {"bright": 1, "dark": -1}[c.get("rail_look", "bright")]
        d = np.diff(np.array(sorted(L, key=lambda q: q[1]), float), axis=0); flat = c.get("search") != "sideways" and np.median(np.abs(d[:, 0]) / np.abs(d[:, 1])) > 1.5
        if flat:                                                              # nearly level rails: search up and down instead
            sw = lambda P: [[q[1], q[0]] for q in P]
            a, na = snap(gray.T.copy(), sw(L), sw(R), s); b, nb = snap(gray.T.copy(), sw(R), sw(L), s)
            a, b = (sorted(sw(P), key=lambda q: q[1]) if P else None for P in (a, b))
        else:
            a, na = snap(gray, L, R, s); b, nb = snap(gray, R, L, s)
        print(name, "searched", "vertically" if flat else "sideways", "kept", na, nb)
        c["click_left"], c["click_right"] = L, R
        if a: c["rail_left"] = a
        if b: c["rail_right"] = b
        f.write_text(json.dumps(c, indent=1))
