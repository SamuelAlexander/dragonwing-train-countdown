"""One picture of the frozen run: forecast against real time to arrival, per clip, and what the basni box was on. results_chart.py -> media/round1.png"""
import csv
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from common import *
from eta import Track
from replay import pick

names = {"cn": "St. Catharines (tuning clip)", "steam": "Steam train", "te0244": "2TE25KM-0244, bend", "nyc": "New York subway, bend", "srt4414": "Thai freight train",
         "te0213": "2TE25KM-0213, bend", "basni": "Basni", "2es5": "2ES5, dusk", "keynsham": "Keynsham (camera zooms)", "zavodskaya": "Zavodskaya (camera zooms)"}
note = {"srt4414": "starts from the station", "basni": "box is on the parked freight train", "2es5": "no number: train not detected in time", "te0213": "detected 10 s out, number 7 s out"}
sc = {r["clip"]: r for r in csv.DictReader(open(ROOT / "results/score.float.csv"))}
f, ax = plt.subplots(3, 4, figsize=(17, 11.5)); ax = ax.ravel()
for a, (n, title) in zip(ax, names.items()):
    a.plot([20, 0], [20, 0], color="#999", lw=1.5); p = ROOT / f"results/eta/{n}.float.csv"
    E = [e for e in csv.DictReader(open(p)) if e["shown"] == "1" and float(e["true"]) <= 20] if p.exists() else []
    if E:
        x = [float(e["true"]) for e in E]; a.fill_between(x, [float(e["early"]) for e in E], [float(e["likely"]) for e in E], color="#1F7A78", alpha=.18, lw=0)
        a.plot(x, [float(e["likely"]) for e in E], color="#1F7A78", lw=2.5)
    v = sc[n]["err_10"]; a.set_title(title, fontsize=12, loc="left", fontweight="bold"); a.set_xlim(20, 0); a.set_ylim(0, 26); a.grid(alpha=.25)
    a.text(19.3, 23.5, f"10 s out: {float(v):+.1f} s" if v else "10 s out: no number", fontsize=11); a.text(19.3, 21.3, note.get(n, ""), fontsize=10, color="#B5472F")
for a in ax[6:10]: a.set_xlabel("real seconds to arrival")
for a in ax[::4]: a.set_ylabel("forecast, seconds")
c = load_config("basni"); trk = Track(c); fr = {}
for d in csv.DictReader(open(ROOT / "results/detect/basni.float.csv")): fr.setdefault(float(d["t"]), []).append(d)
t = min(fr, key=lambda v: abs(v - (c["arrival_t"] - 10))); M, view, s, b = pick(fr[t], c, 0.4, c["size"], trk); im = next(iter(frames(c["path"], 3, t, t + 1)))[1].copy()
if b: cv2.rectangle(im, (int(b[0]), int(b[1])), (int(b[2]), int(b[3])), (47, 71, 181), 6)
ax[10].imshow(im[..., ::-1]); ax[10].axis("off"); ax[10].set_title("Basni, 10 s before arrival: the box it followed", fontsize=11, loc="left", fontweight="bold")
ax[11].axis("off"); ax[11].text(0, .95, "Frozen run, nine unseen clips, once\n\ngrey: a perfect forecast\ngreen line: likely time\ngreen band: down to the earliest time\n\nSeven clips count, two zoom.\nMedian error 10 s out: 3.9 s.\nThe mark was 2 s: not met.", va="top", fontsize=13)
plt.tight_layout(); plt.savefig(ROOT / "media/round1.png", dpi=80); print("basni box", None if b is None else [round(v) for v in b], "score", s, "at", t)
