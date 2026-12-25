"""Where the camera stands, from the two marked rails: camera.py CLIP... [--roll DEG] -> height above the rails, distance to the side, and the rule of results/r3/marks.md.
At one row, both rails are equally far away, so their width there is gauge * (y - y0) / height, and the track's centre moves sideways by (side / height) px per row.
--roll: the picture's tilt, clockwise positive, read by eye from something upright; it is taken out first."""
import argparse
from common import *

a = argparse.ArgumentParser(); a.add_argument("clips", nargs="+"); a.add_argument("--roll", type=float, default=0); a = a.parse_args()
for n in a.clips:
    c = json.loads((ROOT / "configs" / f"{n}.json").read_text()); g = c["gauge_m"]; q = np.radians(-a.roll); R = np.array([[np.cos(q), -np.sin(q)], [np.sin(q), np.cos(q)]])
    L, r = (np.array(sorted((np.array(c[k], float) @ R.T).tolist(), key=lambda p: p[1])) for k in ("rail_left", "rail_right"))
    top, end = max(L[0, 1], r[0, 1]), min(L[-1, 1], r[-1, 1]); y = np.linspace((top + end) / 2, end, 40)            # the half nearest to the camera
    xl, xr = np.interp(y, *L.T[::-1]), np.interp(y, *r.T[::-1]); k, b = np.polyfit(y, xr - xl, 1); s = np.polyfit(y, (xl + xr) / 2, 1)[0]; h = g / k
    ok = h >= 5 and abs(s) <= 1; near = not ok and h >= 4 and abs(s) <= 1.2
    print(f"{n:12s} {h:5.1f} m up, {abs(s) * h:5.1f} m to the side (slope {s:+.2f}), rails meet at row {-b / k:.0f}: {'inside the rule' if ok else 'near miss' if near else 'outside the rule'}")
