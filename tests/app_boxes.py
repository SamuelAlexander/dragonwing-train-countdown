"""(a) The app's boxes (IMSDK) against the saved ones (scripts/detect.py), same clip, same frames, same int8 model. A consistency check of the pipeline, not an accuracy test.
python tests/app_boxes.py > results/app/boxes.txt      reads results/app/runs/CLIP/boxes.csv (app/server.py --fps 3 --no-page --record) and results/detect/CLIP.w8a8*.csv; writes results/app/boxes.csv, one row per saved box"""
import csv, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parent.parent; THR = 0.4


def iou(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0]); h = min(a[3], b[3]) - max(a[1], b[1]); i = max(w, 0) * max(h, 0)
    return i / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i)


def load(files, cls=None):
    d = {}; frames = set()
    for f in files:
        for r in csv.DictReader(open(f)):
            k = round(float(r["t"]) * 3); frames.add(k)
            if r["view"] != "none" and (cls is None or r["class"] == cls): d.setdefault((k, r["view"]), []).append((float(r["score"]), [float(r[c]) for c in ("x1", "y1", "x2", "y2")]))
    return d, frames


def pair(A, B, keys):
    """For every box of A from THR up: the best overlap with any box of B (from 0.05 up) in the same frame and view."""
    out = []
    for k in keys:
        for s, b in A.get(k, []):
            if s >= THR: o = max(((iou(b, q), t) for t, q in B.get(k, [])), default=(0, None)); out.append((k, s, b, *o))
    return out


names = sys.argv[1:] or sorted(p.parent.name for p in (R / "results/app/runs").glob("*/boxes.csv")); rows = []; tot = []
print(f"share of train boxes from score {THR} with a partner at IoU 0.5 or more in the same frame and view (partner's score 0.05 or more), and the partner's score minus the box's own")
print(f"{'clip':10s} frames | saved boxes  found by the app  also {THR}+   median IoU   score diff median, 5%..95% | app boxes  found in saved | saved box outside the picture, not found")
for n in names:
    old, fo = load([R / f"results/detect/{n}.w8a8{p}.csv" for p in ("", ".c320")]); new, fn = load([R / f"results/app/runs/{n}/boxes.csv"], "train"); both = fo & fn
    keys = sorted({k for k in set(old) | set(new) if k[0] in both}); a, b = pair(old, new, keys), pair(new, old, keys); hit = [r for r in a if r[3] >= .5]; d = np.array([r[4] - r[1] for r in hit])
    W, H = (1080, 1920) if n == "red15524" else (1920, 1080); out = [r for r in a if r[3] < .5 and (r[2][0] < 0 or r[2][1] < 0 or r[2][2] > W or r[2][3] > H)]
    rows += [dict(clip=n, t=round(r[0][0] / 3, 3), view=r[0][1], score=r[1], iou=round(r[3], 3), app_score=r[4] if r[4] is not None else "", box=" ".join(map(str, r[2]))) for r in a]; tot.append((a, b))
    print(f"{n:10s} {len(both):4d}   | {len(a):5d}  {len(hit):5d} {100 * len(hit) / max(len(a), 1):5.1f} %   {sum(r[4] >= THR for r in hit):5d}       {np.median([r[3] for r in hit]):.3f}      {np.median(d):+.3f}, {np.percentile(d, 5):+.3f}..{np.percentile(d, 95):+.3f}    | {len(b):5d}  {sum(r[3] >= .5 for r in b):5d}         | {len(out)}")
for v in ("full", "c640", "c320", ""):
    a = [r for t in tot for r in t[0] if v in ("", r[0][1])]; b = [r for t in tot for r in t[1] if v in ("", r[0][1])]; h = [r for r in a if r[3] >= .5]; d = np.array([r[4] - r[1] for r in h])
    print(f"{v or 'ALL':10s}        | {len(a):5d}  {len(h):5d} {100 * len(h) / len(a):5.1f} %   {sum(r[4] >= THR for r in h):5d}       {np.median([r[3] for r in h]):.3f}      {np.median(d):+.3f}, {np.percentile(d, 5):+.3f}..{np.percentile(d, 95):+.3f}    | {len(b):5d}  {sum(r[3] >= .5 for r in b):5d}   mean |score diff| {np.abs(d).mean():.3f}")
with open(R / "results/app/boxes.csv", "w", newline="") as f: w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
