"""Camera motion of a clip against its setup frame, one 2x3 transform per video frame, smoothed. steady.py CLIP T0 T1 [FPS] -> results/steady/CLIP.npz"""
import sys
from concurrent.futures import ThreadPoolExecutor
from common import *

name, t0, t1 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]); fps = float(sys.argv[4]) if len(sys.argv) > 4 else 30
c = load_config(name); ref = setup_frame(c); cut = np.linspace(t0, t1, 4)
def part(i):
    reg = Registrar(ref, c.get("mask")); n0, n1 = round(cut[i] * fps), round(cut[i + 1] * fps)
    return [(t, *reg(im)) for t, im in frames(c["path"], fps, n0 / fps, n1 / fps)]
with ThreadPoolExecutor(3) as e: R = [r for p in e.map(part, range(3)) for r in p]
t = np.array([r[0] for r in R]); M = np.array([r[1] if r[1] is not None and r[2] >= 25 else np.full((2, 3), np.nan) for r in R])
S = M.copy(); k = np.hanning(17)[1:-1]; k /= k.sum()                       # about a quarter of a second each way
for i in range(2):
    for j in range(3):
        v = M[:, i, j]; ok = ~np.isnan(v); v = np.interp(t, t[ok], v[ok]); S[:, i, j] = np.convolve(np.pad(v, 7, "edge"), k, "valid")
(ROOT / "results/steady").mkdir(exist_ok=True); np.savez(ROOT / f"results/steady/{name}.npz", t=t, M=S, raw=M, inliers=[r[2] for r in R])
H, W = ref.shape[:2]; P = np.array([warp(m, [[0, 0], [W, 0], [W, H], [0, H]]) for m in S]); d = np.linalg.norm(warp(M[0], [[950, 600]]) - warp(S[0], [[950, 600]]))
print(len(t), "frames; picture always covers x", P[:, [0, 3], 0].max().round(), "to", P[:, [1, 2], 0].min().round(), " y", P[:, [0, 1], 1].max().round(), "to", P[:, [2, 3], 1].min().round())
print("raw against smooth at the track, px: median, max", np.round([f(np.linalg.norm([warp(a, [[1080, 690]])[0] - warp(b, [[1080, 690]])[0] for a, b in zip(M, S)], axis=1)) for f in (np.nanmedian, np.nanmax)], 2))
