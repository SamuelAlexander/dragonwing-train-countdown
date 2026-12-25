"""(b) The forecast from the app's boxes against the saved one (results/r2/eta, results/r3/eta: detect.py's boxes, frames registered at full size), on the same clips and frames.
A consistency check of a new pipeline, not a new accuracy test: these clips are used up, and nothing was tuned on this. python tests/app_forecast.py > results/app/forecast.txt
Reads results/app/runs/CLIP/eta.csv (app/server.py --fps 3 --no-page --record); writes results/app/forecast.csv, one row per frame that shows a number in either."""
import csv, json
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parent.parent; rows, L = [], []; read = lambda p: {round(float(r["t"]) * 3): r for r in csv.DictReader(open(p))}
print("`likely` of the app minus the saved run's, seconds, on frames where both show a number; then frames where only one does; only before the arrival set in the config")
print(f"{'clip':9s} registration  | both  median diff  median |diff|  90 %  largest |diff| | only the app  only the saved run | first number, s in the clip: app, saved")
for d in sorted((R / "results/app/runs").iterdir()):
    n = d.name; old = next((R / f"results/{v}/eta/{n}.w8a8.csv" for v in ("r3", "r2") if (R / f"results/{v}/eta/{n}.w8a8.csv").exists()), None)
    if not old or not (d / "eta.csv").exists(): continue
    T = json.loads((R / f"configs/{n}.json").read_text())["arrival_t"]; up = lambda q: {k: float(r["likely"]) for k, r in q.items() if r["shown"] == "1" and k / 3 < T}; A, B = up(read(d / "eta.csv")), up(read(old))
    x = np.array([A[k] - B[k] for k in sorted(set(A) & set(B))]); run = json.loads((d / "run.json").read_text()); L.append((n, x, len(set(A) - set(B)), len(set(B) - set(A))))
    rows += [dict(clip=n, t=round(k / 3, 3), app=A.get(k, ""), saved=B.get(k, ""), diff=round(A[k] - B[k], 3) if k in A and k in B else "") for k in sorted(set(A) | set(B))]
    q = (f"{np.median(x):+11.2f}  {np.median(abs(x)):13.2f}  {np.percentile(abs(x), 90):4.2f}  {abs(x).max():14.2f}" if len(x) else f"{'-':>11s}  {'-':>13s}  {'-':>4s}  {'-':>14s}")
    print(f"{n:9s} {run['registration']:13s} | {len(x):4d}  {q} | {L[-1][2]:12d}  {L[-1][3]:18d} | {min(A, default=np.nan) / 3:.2f}, {min(B, default=np.nan) / 3:.2f}")
for name, g in (("simulated", [q for q in L if q[0].startswith("sim")]), ("real", [q for q in L if not q[0].startswith("sim")]), ("all", L)):
    x = np.concatenate([q[1] for q in g]); print(f"{name:9s} {len(g):2d} clips      | {len(x):4d}  {np.median(x):+11.2f}  {np.median(abs(x)):13.2f}  {np.percentile(abs(x), 90):4.2f}  {abs(x).max():14.2f} | {sum(q[2] for q in g):12d}  {sum(q[3] for q in g):18d}")
with open(R / "results/app/forecast.csv", "w", newline="") as f: w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
