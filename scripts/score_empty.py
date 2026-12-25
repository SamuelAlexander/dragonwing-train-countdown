"""Track with no arriving train, by results/empty/marks.md: every number shown is a false number. score_empty.py [--dir results/empty] [--model w8a8] -> DIR/score.MODEL.csv, .txt, .json
Frames with a number less than 2 s apart are one false alarm. Boxes on the marked track without a number are counted apart."""
import argparse, csv, json, math
from pathlib import Path

a = argparse.ArgumentParser(); a.add_argument("--dir", default="results/empty"); a.add_argument("--model", default="w8a8"); a = a.parse_args(); R = Path(__file__).resolve().parent.parent
rd = lambda p: list(csv.DictReader(open(p))); S = [r for r in rd(R / a.dir / "stretches.csv") if r["counts"] == "yes"]; inside = {l.split()[0] for l in open(R / a.dir / "camera.txt") if l.rstrip().endswith(": inside the rule")}; out = []
for r in S:
    n = r["clip"]; sec = float(r["to_s"]) - float(r["from_s"]); E = rd(R / a.dir / f"eta/{n}.{a.model}.csv"); T = rd(R / a.dir / f"eta/{n}.{a.model}.trails.csv")
    t = sorted(float(e["t"]) for e in E if e["shown"] == "1"); al = [x for i, x in enumerate(t) if i == 0 or x - t[i - 1] >= 2]
    frames = {round(float(d["t"]) * 3) for d in rd(R / f"results/detect/{n}.{a.model}.csv")}
    out.append(dict(clip=n, kind=r["kind"], view=r["view"], seconds=round(sec, 1), frames=len(frames), inside_rule="yes" if n in inside else "no", frames_with_a_box_on_the_track=len({x["t"] for x in T}), false_numbers=len(t), false_alarms=len(al), at_s=";".join(f"{x:.1f}" for x in al)))
L = ["\t".join(out[0])] + ["\t".join(str(v) for v in o.values()) for o in out]; J = {}
for name, g in [("all", out)] + [(k, [o for o in out if o["kind"] == k]) for k in ("empty", "elsewhere", "leaving")] + [("inside the camera rule", [o for o in out if o["inside_rule"] == "yes"])]:
    m = sum(o["seconds"] for o in g) / 60; f = sum(o["false_alarms"] for o in g); v = len({o["view"] for o in g})
    J[name] = dict(stretches=len(g), minutes=f"{m:.1f} min", views=v, false_alarms=f, stretches_with_one=f"{sum(o['false_alarms'] > 0 for o in g)} of {len(g)}", up_to_per_minute=round(3 / m, 2) if not f and m else None)
    L.append(f"{name}: {len(g)} stretches, {v} views, {m:.1f} min, false alarms {f} on {J[name]['stretches_with_one']}" + (f", can't rule out up to {3 / m:.2f} a minute (95 %)" if not f and m else ""))
A = J["all"]; m = sum(o["seconds"] for o in out) / 60; L.append("mark (no false number, 5 minutes and 8 views or more): " + ("MISSED" if A["false_alarms"] else "met" if m >= 5 and A["views"] >= 8 else "too little to say"))
p = R / a.dir / f"score.{a.model}"
with open(f"{p}.csv", "w", newline="") as f: w = csv.DictWriter(f, out[0], lineterminator="\n"); w.writeheader(); w.writerows(out)
Path(f"{p}.txt").write_text("\n".join(L) + "\n"); Path(f"{p}.json").write_text(json.dumps(J, indent=1) + "\n"); print("\n".join(L))
