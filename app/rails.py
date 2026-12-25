"""The marked track as the page and the engine need it: the fitted rails, the zone round them, a starting guess for the vanishing point. No GStreamer."""
import sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "scripts"))
from eta import with_far_errors  # noqa: E402  (frozen)

ZONE_GAUGES = 1.5                 # either side of the centre line


def marked(trk, c):
    """Rows of the stretch that was clicked, far to near."""
    return trk.y_clicked, min(max(p[1] for p in c["rail_left"]), max(p[1] for p in c["rail_right"]))


def rail_lines(trk, c, n=40):
    """The fitted rails, drawn back over the picture: {left, right, centre}, points from far to near."""
    y = np.linspace(*marked(trk, c), n); g, m = np.interp(y, trk.y, trk.g), np.interp(y, trk.y, trk.mid)
    return {k: np.c_[m + s * g, y].round(2).tolist() for k, s in (("left", -.5), ("right", .5), ("centre", 0))}


def zone(trk, c, n=24):
    """Outline of the track zone: 1.5 gauges either side of the centre line, over the marked stretch."""
    y = np.linspace(*marked(trk, c), n); g, m = np.interp(y, trk.y, trk.g), np.interp(y, trk.y, trk.mid); w = ZONE_GAUGES * g
    return np.r_[np.c_[m - w, y], np.c_[m + w, y][::-1]].round(2).tolist()


def in_zone(trk, c, x, y):
    """Is this foot point in the zone? Setup pixels."""
    a, b = marked(trk, c)
    return bool(a <= y <= b and abs(x - np.interp(y, trk.y, trk.mid)) <= ZONE_GAUGES * np.interp(y, trk.y, trk.g))


def vanishing(rail_left, rail_right):
    """Where the marked rails would meet: the row where their gap shrinks to nothing, and the centre line carried on to it. Only a guess on a bend, so the page lets the user move it."""
    L, R = (np.array(sorted(r, key=lambda p: p[1]), float) for r in (rail_left, rail_right)); lo, hi = max(L[0, 1], R[0, 1]), min(L[-1, 1], R[-1, 1])
    y = np.linspace(lo, hi, 40); l, r = np.interp(y, L[:, 1], L[:, 0]), np.interp(y, R[:, 1], R[:, 0])
    k, b = np.polyfit(y, r - l, 1); top = min(-b / k, lo) if k > 0 else lo
    far = y <= lo + (hi - lo) / 3; s, q = np.polyfit(y[far], ((l + r) / 2)[far], 1); return [round(float(s * top + q), 1), round(float(top), 1)]


def check(c, size):
    """Raise ValueError with words a user understands when the clicks can't be used."""
    for k, name in (("rail_left", "left"), ("rail_right", "right")):
        if len(c.get(k, [])) < 4: raise ValueError(f"Click at least 4 points up the {name} rail.")
    ys = lambda k: [p[1] for p in c[k]]; lo, hi = max(min(ys("rail_left")), min(ys("rail_right"))), min(max(ys("rail_left")), max(ys("rail_right")))
    if not c.get("line_y"): raise ValueError("Click the arrival line.")
    if hi - lo < 40: raise ValueError("The two rails must be marked over the same stretch.")
    if not lo < c["line_y"] <= hi: raise ValueError("The arrival line must lie on the marked rails.")
    if not .5 <= c["gauge_m"] <= 2: raise ValueError("The gauge must be between 0.5 and 2 m.")
    try: return with_far_errors(dict(c, size=size))
    except (AssertionError, IndexError, np.linalg.LinAlgError, ValueError): raise ValueError("These rails can't be used. Check that left and right are not swapped, and that the gap between them widens toward the camera.")
