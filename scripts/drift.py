"""Camera drift before the arrival: how far the background moves against the setup frame, and how well registration removes it.
drift.py CLIP... -> results/gate1/drift_CLIP.csv rows (12 frames from first visible to arrival, by seeking). Uses no detection and no forecast."""
import csv, sys
from common import *

LIST = os.environ.get("DRIFT_LIST", "results/footage.csv"); OUT = os.environ.get("DRIFT_OUT", "results/gate1")   # new clips: results/r2/footage_new.csv, results/r2
SEEN = {r["clip"]: float(r["visible_by_s"]) for r in csv.DictReader(open(ROOT / LIST))}
for name in sys.argv[1:]:
    c = load_config(name); W, H = c["size"]; ref = setup_frame(c); reg = Registrar(ref, c.get("mask")); out = []
    y = c["line_y"]; lx = np.mean([np.interp(y, *np.array(sorted(c[r], key=lambda q: q[1]))[:, ::-1].T) for r in ("rail_left", "rail_right")])
    P = np.array([[W / 2, H / 2], c["vp"], [lx, y]], float)
    for t in np.linspace(SEEN[name], c["arrival_t"], 12):
        im = setup_frame(dict(path=c["path"], setup_t=round(float(t), 2)))
        M, inl, res = reg(im)
        d = np.linalg.norm(warp(invert(M), P) - P, axis=1) / W * 100 if M is not None and inl >= 25 else [np.nan] * 3
        s = np.hypot(M[0, 0], M[1, 0]) if M is not None else np.nan
        out.append([name, round(float(t), 2), inl, round(res, 2), *[round(float(v), 2) for v in d], round(float(s), 4)])
    with open(ROOT / f"{OUT}/drift_{name}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow("clip t inliers resid_px centre_pct vp_pct line_pct scale".split()); w.writerows(out)
    a = np.array([r[2:] for r in out], float)
    print(f"{name:10s} {len(out)} frames, lost {int(np.isnan(a[:, 2]).sum())}, inliers min {int(a[:, 0].min())}, resid max {np.nanmax(a[:, 1]):.2f} px, "
          f"max drift % of width: centre {np.nanmax(a[:, 2]):.2f} vp {np.nanmax(a[:, 3]):.2f} line {np.nanmax(a[:, 4]):.2f}, scale {np.nanmin(a[:, 5]):.3f}..{np.nanmax(a[:, 5]):.3f}", flush=True)
