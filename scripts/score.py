"""Round 2 score, by results/r2/marks.md. score.py [--model w8a8] [--list results/footage.csv] [--name seen] -> results/r2/score.NAME.MODEL.csv
(The round 1 scorer is in git at 44d6a4f; its output stays in results/score.*.)
Which trails are the arriving train is confirmed by eye from scripts/trail_sheet.py and written to results/r2/trains.NAME.MODEL.csv (clip, trails "1;4", from_s:
the first moment the box is really on it). Without that file the owner of the last number is assumed and the score says UNCHECKED.
Error at 15, 10, 5 s: the number on the one frame nearest that moment, on the full 3-a-second grid. No number of the arriving train there = a miss, infinite in the
median. Every number of another trail is a false number. Lead: the arriving train's first box after which it is seen in at least half of the frames, number or not.
Pass or fail uses unrounded values; only the table is rounded.
The last test (results/r3/marks.md): --dir results/r3 --group GROUP scores one group of the list and prints its marks, at 10 s before arrival, or at 5 s for the
group "short". It adds the earliest time at 5 s and the height of the arriving train's box."""
import argparse, csv, math
from common import *

a = argparse.ArgumentParser(); a.add_argument("--model", default="w8a8"); a.add_argument("--list", default="results/footage.csv"); a.add_argument("--name", default="seen")
a.add_argument("--dir", default="results/r2"); a.add_argument("--group"); a = a.parse_args(); out = []
rd = lambda p: list(csv.DictReader(open(p)))
eye = ROOT / f"{a.dir}/trains.{a.name}.{a.model}.csv"; EYE = {r["clip"]: r for r in rd(eye)} if eye.exists() else None
for r in rd(ROOT / a.list):
    if a.group and r["group"] != a.group: continue
    n = r["clip"]; T = load_config(n)["arrival_t"]; E = {round(float(e["t"]) * 3): e for e in rd(ROOT / f"{a.dir}/eta/{n}.{a.model}.csv") if e["shown"] == "1"}
    G = rd(ROOT / f"{a.dir}/eta/{n}.{a.model}.trails.csv"); t0 = 0.0
    if EYE is None: own = {E[max(E)]["trail"]} if E else set()
    else: own = set(EYE[n]["trails"].split(";")) - {""}; t0 = float(EYE[n]["from_s"] or 0)
    k0 = {round(float(g["t"]) * 3) for g in G if g["trail"] in own and float(g["t"]) >= t0 - 0.01}
    grid = range(int(np.ceil(T * 3))); hit = np.array([k in k0 for k in grid]); ok = [k for k in grid if hit[k] and hit[k:].mean() >= 0.5]
    row = dict(clip=n, scored=r["meets_gate1"].split(":")[0], lead_s=T - ok[0] / 3 if ok else 0.0, first_number_s=max((T - k / 3 for k, e in E.items() if e["trail"] in own), default=None),
               false_numbers=sum(e["trail"] not in own for e in E.values()))
    for at in (15, 10, 5):
        k = round((T - at) * 3); e = E.get(k); e = e if e and e["trail"] in own else None
        row[f"err_{at}"] = float(e["likely"]) - (T - k / 3) if e else None
        if at == 10 or a.group and at == 5: row[f"early_{at}"] = float(e["early"]) - (T - k / 3) if e else None
        if a.group: row[f"height_{at}"] = max((float(g["height"]) for g in G if g["trail"] in own and round(float(g["t"]) * 3) == k), default=None)
    late = sum(float(e["early"]) > T - k / 3 for k, e in E.items() if e["trail"] in own); row["early_too_late"] = f"{late} of {sum(e['trail'] in own for e in E.values())}"; out.append(row)
show = lambda v: "" if v is None else round(v, 2) if isinstance(v, float) else v
L = ["\t".join(out[0])] + ["\t".join(str(show(v)) for v in r.values()) for r in out] + ([] if EYE else ["UNCHECKED: the arriving train's trails were not confirmed by eye"])
for name, g in (("scored", [r for r in out if r["scored"] == "yes"]), ("all in the list", out)):
    if not g: continue
    m = [float(np.median([np.inf if r[f"err_{k}"] is None else abs(r[f"err_{k}"]) for r in g])) for k in (15, 10, 5)]
    L.append(f"{name}: {len(g)} clips | median error at 15/10/5 s {m[0]:.2f}/{m[1]:.2f}/{m[2]:.2f} | number at 10 s {sum(r['err_10'] is not None for r in g)} | "
             f"earliest holds at 10 s {sum(r['early_10'] is not None and r['early_10'] <= 0 for r in g)} | lead 15 s or more {sum(r['lead_s'] >= 15 for r in g)} | clips with false numbers {sum(r['false_numbers'] > 0 for r in g)}")
if a.group and a.group not in ("outside", "limits") and out:                                                  # these two are reported clip by clip, no marks
    at = 5 if a.group == "short" else 10; n = len(out); need = lambda s: math.ceil(s * n - 1e-9); med = float(np.median([np.inf if r[f"err_{at}"] is None else abs(r[f"err_{at}"]) for r in out]))
    b = sum(r[f"early_{at}"] is not None and r[f"early_{at}"] <= 0 for r in out); f = sum(r["false_numbers"] > 0 for r in out); d = sum(r["lead_s"] >= 15 for r in out); w = lambda ok: "met" if ok else "MISSED"
    L += [f"group {a.group}, {n} clips, judged {at} s before arrival" + (" - fewer than six, too few to say how often it holds" if n < 6 else ""), f"A median error {med:.2f} s, mark 2.0: {w(med <= 2)}",
          f"B earliest time holds on {b} of {n}, mark {need(.9)}: {w(b >= need(.9))}", f"C clips with false numbers {f}, mark 0: {w(f == 0)}"] + ([f"D seen 15 s or more before on {d} of {n}, mark {need(.8)}: {w(d >= need(.8))}"] if at == 10 else [])
p = ROOT / f"{a.dir}/score.{a.name}.{a.model}"
with open(f"{p}.csv", "w", newline="") as f: w = csv.DictWriter(f, out[0].keys()); w.writeheader(); w.writerows([{k: show(v) for k, v in r.items()} for r in out])
Path(f"{p}.txt").write_text("\n".join(L) + "\n"); print("\n".join(L))
