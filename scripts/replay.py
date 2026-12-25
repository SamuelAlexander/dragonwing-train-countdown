"""Forecast from saved detections, as if live. replay.py CLIP [--model w8a8] [--thr 0.4] -> results/r2/eta/CLIP.MODEL.csv
Round 1 used pick() below, one box per frame; round 2 follows every box on the rails (eta.Follow). pick() stays for the scorer's round 1 columns and the hero."""
import argparse, csv, collections
from common import *
from eta import Track, Forecast, Follow, with_far_errors

def edges(M, b, size):
    """Bottom, left and right of a box in setup pixels; None where the picture cuts the box off."""
    p = warp(M, [[(b[0] + b[2]) / 2, b[3]], [b[0], b[3]], [b[2], b[3]]])
    return p[0, 1] if b[3] < size[1] - 4 else None, p[1, 0] if b[0] > 4 else None, p[2, 0] if b[2] < size[0] - 4 else None


def pick(rows, c, thr, size=(1920, 1080), trk=None):
    """The train on the marked track: best box in the 640 crop if it ends inside the crop, otherwise in the full frame."""
    M = np.array([[float(rows[0][f"m{i}{j}"]) for j in range(3)] for i in range(2)])
    vx, vy = warp(invert(M), [c["vp"]])[0]; best = {}; x = np.clip(vx - 320, 0, size[0] - 640); y = np.clip(vy - 256, 0, size[1] - 640)
    for r in rows:
        if r["view"] not in ("c640", "full") or float(r["score"]) < thr: continue
        b = [float(r[k]) for k in ("x1", "y1", "x2", "y2")]
        if r["view"] == "c640" and not (b[2] < x + 634 and b[3] < y + 634): continue
        if trk is not None and not trk.holds(*edges(M, b, size)): continue
        if float(r["score"]) > best.get(r["view"], (0,))[0]: best[r["view"]] = (float(r["score"]), b)
    for v in ("c640", "full"):
        if v in best: return M, v, *best[v]
    return M, None, 0, None


def candidates(rows, c, thr, size, trk, views=("c320", "c640", "full")):
    """Every box on the marked track, in setup pixels. A crop's box counts only if it ends well inside that crop."""
    M = np.array([[float(rows[0][f"m{i}{j}"]) for j in range(3)] for i in range(2)]); vx, vy = warp(invert(M), [c["vp"]])[0]; out = []
    for r in rows:
        v = r["view"]
        if v not in views or float(r["score"]) < thr: continue
        x1, y1, x2, y2 = b = [float(r[k]) for k in ("x1", "y1", "x2", "y2")]; X0 = Y0 = 0; X1, Y1 = size
        if v[0] == "c":
            n = int(v[1:]); X0 = int(np.clip(vx - n / 2, 0, size[0] - n)); Y0 = int(np.clip(vy - n * 0.4, 0, size[1] - n)); X1, Y1 = X0 + n, Y0 + n
            m = 0.1 * n                                                                     # a cut-off train's box stops short of the border, by up to 8% of the crop
            if x2 > X1 - m or y2 > Y1 - m or (x1 < X0 + m and X0 > 0) or (y1 < Y0 + m and Y0 > 0): continue
        bot, left, right = edges(M, b, size)
        if not trk.holds(bot, left, right): continue
        p = warp(M, [[(x1 + x2) / 2, y1], [(x1 + x2) / 2, y2]])
        out.append(dict(score=float(r["score"]), scale={"c320": 0.75, "c640": 1.0, "full": 2.0}[v], view=v, bottom=bot, left=left, right=right, mid=p[1, 0],
                        top=p[0, 1] if y1 > 4 else None, height=p[1, 1] - p[0, 1], box=b))
    return out


def load(clip, model, need=("", ".c320")):
    """Saved boxes per frame, from the full frame and 640 crop (first file) and the 320 crop (second). Both must cover the same frames with the same
    alignment, or the run stops: a view that is missing must never pass as the full version."""
    fr, keys = {}, []
    for part in need:
        one = {}
        for r in csv.DictReader(open(ROOT / f"results/detect/{clip}.{model}{part}.csv")): one.setdefault(round(float(r["t"]) * 3), []).append(r)
        keys.append({k: tuple(v[0][m] for m in ("m00", "m01", "m02", "m10", "m11", "m12")) for k, v in one.items()})
        for k, v in one.items(): fr.setdefault(k, []).extend(v)
    if len(keys) == 2 and keys[0] != keys[1]:
        bad = set(keys[0]) ^ set(keys[1]); raise SystemExit(f"{clip} {model}: the views differ, frames {sorted(bad)[:8]} or their alignment")
    return {k / 3: fr[k] for k in sorted(fr)}

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("clip"); a.add_argument("--model", default="float"); a.add_argument("--thr", type=float, default=0.4)
    a.add_argument("--views", default="c320,c640,full"); a.add_argument("--out", default="results/r2/eta"); a.add_argument("-q", action="store_true"); a = a.parse_args()
    c = load_config(a.clip); trk = with_far_errors(c); T = c.get("arrival_t", 1e9); fo = Follow(trk, c["vp"][1]); out = []; seen = []; (ROOT / a.out).mkdir(parents=True, exist_ok=True)
    for t, rows in load(a.clip, a.model).items():
        if t >= T: break
        got = fo(t, candidates(rows, c, a.thr, c["size"], trk, a.views.split(",")))
        seen += [dict(t=round(t, 3), trail=r["id"], score=r["b"]["score"], view=r["b"]["view"], bottom=r["b"]["bottom"], x=round(r["b"]["mid"]), height=round(r["b"]["height"], 1)) for r in fo.trails if r["t"] == t]
        if not got: continue
        r, f = got; b = r["b"]; out.append(dict(t=round(t, 3), true=round(T - t, 2), **{k: round(float(v), 3) for k, v in f.items() if k != "shown"}, shown=int(f["shown"]), trail=r["id"], view=b["view"], score=b["score"],
                                                bottom=round(b["bottom"], 1) if b["bottom"] is not None else "", height=round(b["height"], 1)))
        if not a.q: print("  true %5.1f  likely %5.1f (%5.1f..%5.1f)  earliest %5.1f  err %+5.1f  moves %6.1f  #%d %s %.2f %s" % (T - t, f["likely"], f["lo"], f["hi"], f["early"], f["likely"] - (T - t), f["moves"], r["id"], b["view"], b["score"], "shown" if f["shown"] else "-"))
    keys = "t true likely lo hi early nu moves shown trail view score bottom height".split()
    with open(ROOT / a.out / f"{a.clip}.{a.model}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, keys); w.writeheader(); w.writerows(out)
    with open(ROOT / a.out / f"{a.clip}.{a.model}.trails.csv", "w", newline="") as f:              # every box followed, for the lead time and for checks by eye
        w = csv.DictWriter(f, "t trail score view bottom x height".split()); w.writeheader(); w.writerows(seen)
