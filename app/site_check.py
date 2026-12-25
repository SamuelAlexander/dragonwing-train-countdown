"""How many seconds of warning could a camera position give, on paper? Distance along the marked track, from the farthest point where a train is still big enough
to be detected (or the end of the marked rails, if nearer) to the arrival line, divided by the line speed.

    python app/site_check.py CONFIG --speed 80 --need 20 --hfov 65          or   --known ROW METRES   (a point on the track that far from the line)
    python app/site_check.py --against-truth                                 error against the simulated clips' true distances -> results/app/site_check.txt"""
import csv, json, os, re, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "scripts"))
from eta import Track  # noqa: E402  (frozen)

LIMIT_PX, TRAIN_M = 30, 3.7
LATER_S = 6.0                                    # from the moment a train is LIMIT_PX tall to the first number: the slowest of the 8 simulated counting clips took 5.8 s (delays())


def delays():
    """For each simulated counting clip: seconds from the point this check starts at (a train LIMIT_PX tall) to the first number the board gave. Negative: the number came sooner."""
    lens = {n: float(h) for n, h in re.findall(r"^(sim_c\d)\s+([\d.]+)", (ROOT / "results/app/site_check.txt").read_text(), re.M)}
    speed = {r["clip"]: float(r["speed_kmh"]) for r in csv.DictReader(open(ROOT / "results/r3/footage_sim.csv"))}
    return {r["clip"]: site(json.loads((ROOT / f"configs/{r['clip']}.json").read_text()), (1920, 1080), speed[r["clip"]], None, lens[r["clip"]])["seconds"] - float(r["first_number_s"])
            for r in csv.DictReader(open(ROOT / "results/r3/score.counting.w8a8.csv"))}


def meters(trk, y):
    """Along the track from row y to the arrival line; negative on the camera's side of it."""
    return (np.interp(y, trk.y, trk.lam) - 1) * trk.line_m


def lens_from_distance(c, row, dist):
    """The lens angle at which that row lies `dist` meters from the line."""
    lo, hi = 3.0, 150.0; f = lambda h: meters(Track(dict(c, hfov_deg=h)), row)                  # a wider lens puts the same picture nearer
    if not f(hi) < dist < f(lo): raise ValueError("That distance does not fit the marked rails. Check the point and the meters.")
    for _ in range(40): mid = (lo + hi) / 2; lo, hi = (mid, hi) if f(mid) > dist else (lo, mid)
    return (lo + hi) / 2


def site(c, size, speed_kmh, need_s, hfov=None, known=None):
    """The check as numbers. `known`: (row in the picture, meters to the line along the track)."""
    if not speed_kmh or speed_kmh <= 0: raise ValueError("Enter the line speed.")
    c = dict(c, size=tuple(size))
    if known: hfov = lens_from_distance(c, *known)
    if not hfov or not 3 <= hfov <= 150: raise ValueError("Enter the lens angle (3 to 150 degrees) or a known distance.")
    trk = Track(dict(c, hfov_deg=hfov)); up = trk.lam > 1; lam, y = trk.lam[up], trk.y[up]
    tall = TRAIN_M * trk.px_per_m / trk.depth_at(lam); ok = (tall >= LIMIT_PX) & (y >= trk.y_clicked); end = float(np.interp(trk.y_clicked, trk.y, trk.lam)); height = float(TRAIN_M * trk.px_per_m / trk.depth_at(np.array([end]))[0])
    far = float(y[ok].min()) if ok.any() else float(c["line_y"]); d = max(0.0, float(meters(trk, far))); s = d / (speed_kmh / 3.6); gap = LATER_S
    return dict(meters=round(d, 1), seconds=round(s, 1), need_s=need_s, enough=bool(need_s is not None and s >= need_s), first_number_later_s=round(gap, 1), seconds_with_number=round(max(0.0, s - gap), 1),
                enough_with_number=bool(need_s is not None and s - gap >= need_s), hfov_deg=round(hfov, 1), row=round(far, 1), limited_by="the end of the marked rails" if height >= LIMIT_PX else "the size of the train", speed_kmh=speed_kmh)


def against_truth():
    out = ["Distances along the track by app/site_check.py against the simulated clips' true ones (truth.json, `rails`). The rails in configs/sim_*.json come from the 3D scene, not from clicks: this checks the geometry, and hand-clicked rails will do worse.",
           "At every true point beyond the line: |error| in % of the true distance, median and largest. Then the farthest distance the site check would give, against the true distance at that row.",
           "clip   true lens | with the true lens angle     | one known distance (the point nearest 100 m) | lens guessed 60 deg | farthest: ours, true, error"]
    base = Path(os.environ.get("TRAIN_SIM", ROOT / "clips_sim")); E = []
    for f in sorted(base.glob("*/s1_*.truth.json")):
        t = json.loads(f.read_text()); n = "sim_" + f.parent.name.lower(); p = ROOT / f"configs/{n}.json"
        if not p.exists(): continue
        c = json.loads(p.read_text()); size = t["size"]; hf = float(np.degrees(2 * np.arctan(size[0] / 2 / t["camera"]["focal_px"]))); D0 = t["line_distance_m"]
        pts = [((a["px"][1] + b["px"][1]) / 2 - .5, a["distance_m"] - D0) for a, b in zip(t["rails"]["left"], t["rails"]["right"]) if a["distance_m"] > D0 + 5]
        y, d = map(np.array, zip(*pts)); k = int(np.argmin(abs(d - 100)))
        err = lambda h: np.abs(meters(Track(dict(c, size=size, hfov_deg=h)), y) / d - 1) * 100
        a, b, g = err(hf), err(lens_from_distance(dict(c, size=size), y[k], d[k])), err(60.0)
        s = site(c, size, 100, 20, hf); o = np.argsort(y); true = float(np.interp(s["row"], y[o], d[o])); E.append((np.median(a), a.max(), np.median(b), b.max(), abs(s["meters"] / true - 1) * 100))
        out.append(f"{n} {hf:6.1f}    | {np.median(a):5.2f} %  {a.max():5.2f} %            | {np.median(b):5.2f} %  {b.max():5.2f} %                          | {np.median(g):5.1f} %             | {s['meters']:6.1f} m  {true:6.1f} m  {100 * (s['meters'] / true - 1):+5.2f} %  ({s['limited_by']})")
    E = np.array(E); out.append(f"{len(E)} clips: largest error with the true lens {E[:, 1].max():.2f} %, with one known distance {E[:, 3].max():.2f} %, of the farthest distance {E[:, 4].max():.2f} %")
    return "\n".join(out)


if __name__ == "__main__":
    import argparse
    a = argparse.ArgumentParser(); a.add_argument("config", nargs="?"); a.add_argument("--speed", type=float); a.add_argument("--need", type=float); a.add_argument("--hfov", type=float); a.add_argument("--known", type=float, nargs=2)
    a.add_argument("--size", type=int, nargs=2, default=(1920, 1080)); a.add_argument("--against-truth", action="store_true"); a = a.parse_args()
    if a.against_truth: s = against_truth(); (ROOT / "results/app/site_check.txt").write_text("$ python app/site_check.py --against-truth\n" + s + "\n"); print(s); d = delays(); t = "First number after a train is 30 px tall, s: " + ", ".join(f"{k} {v:+.1f}" for k, v in d.items()) + f"; slowest {max(d.values()):.1f} s"; print(t); open(ROOT / "results/app/site_check.txt", "a").write(t + "\n"); sys.exit()
    print(json.dumps(site(json.loads((ROOT / f"configs/{a.config}.json").read_text()), a.size, a.speed, a.need, a.hfov, a.known), indent=1))
