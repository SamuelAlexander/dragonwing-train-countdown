"""Round 2 on the ten new clips: forecast against the real time to arrival, and when the train was first held. new_chart.py -> media/round2_new.png"""
import csv
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from common import *

names = {"cn3957": "Canadian freight, from a bridge", "tep70": "Diesel, slight bend", "eu45": "Czech station, slow engine", "chs200": "Blue express, straight", "r82_0615": "Romanian train, side view",
         "chs8_073": "Crowded platform, bend", "chs2t1009": "Red engine, snow", "amtrak51": "Amtrak, bend, glare", "ep1m674": "Blue engine, bend", "ep1_214": "Red engine, low camera"}
S = {r["clip"]: r for r in csv.DictReader(open(ROOT / "results/r2/score.new.w8a8.csv"))}
f, ax = plt.subplots(3, 4, figsize=(17, 11.5)); ax = ax.ravel()
for a, (n, title) in zip(ax, names.items()):
    s = S[n]; lead = float(s["lead_s"]); a.plot([20, 0], [20, 0], color="#999", lw=1.5); a.axvspan(20, min(lead, 20), color="#B5472F", alpha=.12, lw=0)
    E = [(float(e["true"]), float(e["likely"]), float(e["early"])) for e in csv.DictReader(open(ROOT / f"results/r2/eta/{n}.w8a8.csv")) if e["shown"] == "1" and 0 <= float(e["true"]) <= 20]
    if E: x, y, e = zip(*E); a.vlines(x, e, y, color="#1F7A78", alpha=.25, lw=4); a.plot(x, y, "o", color="#1F7A78", ms=5)
    a.axvline(10, color="#333", lw=1, ls=":"); a.set_title(title, fontsize=12.5, loc="left", fontweight="bold"); a.set_xlim(20, 0); a.set_ylim(0, 26); a.grid(alpha=.25)
    a.text(19.3, 23.6, f"10 s out: {float(s['err_10']):+.1f} s" if s["err_10"] else "10 s out: no number", fontsize=12)
for a in ax[8:10]: a.set_xlabel("real seconds to arrival")
for a in ax[::4]: a.set_ylabel("forecast, seconds")
for a in ax[10:]: a.axis("off")
ax[10].text(0, .98, "Ten new trains, run once.\nRight at 10 s out: 1 of 10.\n\ngrey line: a perfect forecast\ngreen dots: the number shown\ngreen bars: down to the earliest time\nred area: train not yet held by the detector\ndotted line: 10 s before arrival", va="top", fontsize=14)
plt.tight_layout(); plt.savefig(ROOT / "media/round2_new.png", dpi=80)
