"""Round 1 against round 2 on the ten seen clips: forecast against the real time to arrival. compare_chart.py -> media/round2_seen.png"""
import csv
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from common import *

names = {"cn": "St. Catharines", "steam": "Steam train", "te0244": "Red freight, bend", "te0213": "Red freight, open field", "nyc": "New York subway, bend",
         "srt4414": "Thai freight, leaving a station", "keynsham": "Keynsham (camera zooms)", "zavodskaya": "Zavodskaya (camera zooms)", "basni": "Basni, dusk", "2es5": "2ES5, dusk"}
def rows(p):
    return [(float(e["true"]), float(e["likely"]), float(e["early"])) for e in csv.DictReader(open(p)) if e["shown"] == "1" and float(e["true"]) <= 20] if p.exists() else []
f, ax = plt.subplots(3, 4, figsize=(17, 11.5)); ax = ax.ravel()
for a, (n, title) in zip(ax, names.items()):
    a.plot([20, 0], [20, 0], color="#999", lw=1.5)
    r1, r2 = rows(ROOT / f"results/eta/{n}.float.csv"), rows(ROOT / f"results/r2/eta/{n}.w8a8.csv")
    if r1: a.plot(*zip(*[(x, y) for x, y, _ in r1]), color="#B5472F", lw=1.8, ls="--")
    if r2:
        x, y, e = zip(*r2); a.fill_between(x, e, y, color="#1F7A78", alpha=.18, lw=0); a.plot(x, y, color="#1F7A78", lw=2.8)
    at = lambda r: next((f"{y - x:+.1f} s" for x, y, _ in sorted(r, key=lambda q: abs(q[0] - 10)) if abs(x - 10) <= .25), "no number")
    a.set_title(title, fontsize=12, loc="left", fontweight="bold"); a.set_xlim(20, 0); a.set_ylim(0, 26); a.grid(alpha=.25)
    a.text(19.3, 23.6, f"10 s out: {at(r1)}, now {at(r2)}", fontsize=11)
    if not r2: a.text(19.3, 21.2, "headlight glare hides the train; no number", fontsize=10)
for a in ax[6:10]: a.set_xlabel("real seconds to arrival")
for a in ax[::4]: a.set_ylabel("forecast, seconds")
for a in ax[10:]: a.axis("off")
ax[10].text(0, .95, "Tuned on these ten clips:\nthis is not proof yet.\n\ngrey: a perfect forecast\nred dashes: round 1\ngreen: round 2, int8 on the NPU\ngreen band: down to the earliest time", va="top", fontsize=13)
plt.tight_layout(); plt.savefig(ROOT / "media/round2_seen.png", dpi=80)
