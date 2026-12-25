"""The simulated clips' list for the last test, from the truth files only (no detector): sim_list.py DIR -> results/r3/footage_sim.csv
Checks results/r3/marks.md for the counting set: camera 5 m or more up, no farther to the side than high, whole train box 30 px or higher at 10 s, steady speed."""
import csv, json, sys
from pathlib import Path

R = Path(__file__).resolve().parent.parent; D = Path(sys.argv[1]); out = []
for d in sorted(p for p in D.iterdir() if p.is_dir()):
    t = json.loads((d / f"s1_{d.name}.truth.json").read_text()); n = f"sim_{d.name.lower()}"; c = json.loads((R / f"configs/{n}.json").read_text()); T = t["arrival_in_clip_s"]; k = t["camera"]
    assert abs(c["arrival_t"] - T) < 1e-6 and t["synthetic"] and c["synthetic"]
    def box(s):
        r = min(t["rows"], key=lambda r: abs(r["clip_t"] - (T - s))); return round(r["train_box"][3] - r["train_box"][1], 1) if r["train_box"] else 0
    h, x = k["height_above_rail_m"], k["beside_track_centre_m"]; v = [r["speed_mps"] for r in t["rows"]]; seen = t["first_visible_in_clip_s"]
    ok = h >= 5 and x <= h and box(10) >= 30 and max(v) - min(v) < 1e-3; g = "counting" if d.name[0] == "C" else "limits"
    if g == "counting": assert ok, d.name
    out.append(dict(clip=n, file=c["file"], source=c["source"], credit_and_license="SYNTHETIC, rendered by us", visible_by_s=seen, arrival_s=T, approach_s=round(T - seen, 2), group=g, meets_gate1="yes" if g == "counting" else "no: limits set",
                    height_m=h, side_m=x, speed_kmh=round(v[0] * 3.6), speed_end_kmh=round(v[-1] * 3.6), train_height_m=t["train"]["height_above_rail_m"], train_width_m=t["train"]["width_m"], box_15s_px=box(15), box_10s_px=box(10), box_5s_px=box(5)))
with open(R / "results/r3/footage_sim.csv", "w", newline="") as f: w = csv.DictWriter(f, out[0], lineterminator="\n"); w.writeheader(); w.writerows(out)
for o in out: print(*[o[k] for k in "clip group height_m side_m speed_kmh speed_end_kmh train_height_m train_width_m approach_s box_15s_px box_10s_px box_5s_px".split()])
