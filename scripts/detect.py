"""Run YOLOX on the full frame and on native-resolution crops round the vanishing point; save every train box.
detect.py CLIP [--fps 3] [--model float|w8a8] [--start s] [--end s] [--npu] -> results/detect/CLIP.MODEL.csv"""
import argparse, csv, time
import numpy as np
from common import *

a = argparse.ArgumentParser()
a.add_argument("clip"); a.add_argument("--fps", type=float, default=3); a.add_argument("--model", default="float")
a.add_argument("--start", type=float, default=0); a.add_argument("--end", type=float)
a.add_argument("--part", default="", help="suffix for a time slice, joined later by join_parts.py")
a.add_argument("--models", default=str(Path.home() / "Projects/dragonwing-fall-detection/models"))
a.add_argument("--crops", help="e.g. 320: these square crops only, no full frame (added to a saved run by its part file)")
a.add_argument("--npu", action="store_true", help="on the board: run on the NPU")
a = a.parse_args()
c = load_config(a.clip); net = Yolox(f"{a.models}/yolox_{a.model}/yolox.tflite", npu=a.npu)
(ROOT / "results/detect").mkdir(exist_ok=True)
ref = setup_frame(c)
H, W = ref.shape[:2]
reg = Registrar(ref, c.get("mask"))
out = ROOT / f"results/detect/{a.clip}.{a.model}{a.part}.csv"
t0 = time.time(); n = 0; lost = 0
with open(out, "w", newline="") as f:
    w = csv.writer(f); w.writerow("t view x1 y1 x2 y2 score reg_inliers reg_resid m00 m01 m02 m10 m11 m12".split())
    for t, im in frames(c["path"], a.fps, a.start, a.end):
        M, inl, res = reg(im)
        if M is None or inl < 25:
            lost += 1; continue
        vx, vy = warp(invert(M), [c["vp"]])[0]
        head = [round(t, 3)]; tail = [inl, round(res, 2)] + [round(v, 5) for v in M.ravel()]; got = 0
        views = [] if a.crops else [("full", 0, 0, im)]
        for size in [int(v) for v in a.crops.split(",")] if a.crops else c.get("crops", [640]):
            x = int(np.clip(vx - size / 2, 0, W - size)); y = int(np.clip(vy - size * 0.4, 0, H - size))
            views.append((f"c{size}", x, y, im[y:y + size, x:x + size]))
        for name, x, y, v in views:
            for b in net(v):
                w.writerow(head + [name] + [round(float(q), 2) for q in (b[0] + x, b[1] + y, b[2] + x, b[3] + y)] + [round(float(b[4]), 3)] + tail); got = 1
        if not got:
            w.writerow(head + ["none", "", "", "", "", 0] + tail)
        n += 1
print(f"{a.clip} {a.model}: {n} frames, {lost} not registered, {time.time()-t0:.0f} s -> {out.relative_to(ROOT)}")
