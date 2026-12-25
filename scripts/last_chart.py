"""The last test in one picture: how far off the number was, against the real seconds left. last_chart.py -> media/last_test.png
Every shown number of the arriving train; the band is 2 s either way, the dotted line is where the group is judged."""
import csv, os, sys
from pathlib import Path
sys.path.insert(0, os.path.expanduser("~/Projects/studio/brand"))
import charts as C, tokens as T

R = Path(__file__).resolve().parent.parent; rows = lambda p: list(csv.DictReader(open(R / p)))
G = [("counting", 10, "8 simulated trains"), ("short", 5, "4 real trains, short approach")]


def plot(fig, axes):
    for ax, (g, at, name) in zip(axes.flat, G):
        S = rows(f"results/r3/score.{g}.w8a8.csv"); ax.set_xlim(17, 0); ax.set_ylim(-6, 6); have = 0
        ax.axhspan(-2, 2, color=C.hexc(T.INFO), alpha=.16, lw=0); ax.axhline(0, color=C.hexc(T.TEXT_2), lw=C.px(1.5)); ax.axvline(at, color=C.hexc(T.TEXT), lw=C.px(2), ls=":")
        for s in S:
            E = [(float(e["true"]), float(e["likely"]) - float(e["true"])) for e in rows(f"results/r3/eta/{s['clip']}.w8a8.csv") if e["shown"] == "1" and float(e["true"]) >= 0]
            miss = not s[f"err_{at}"]; have += not miss; col = C.hexc(T.ACCENT if miss else T.TEXT)
            ax.plot(*zip(*E), color=col, lw=C.px(3), alpha=1 if miss else .7, zorder=3 if miss else 2); ax.plot(*E[0], "o", color=col, ms=C.px(9), zorder=4)
        ax.set_title(f"{name}\n{at} s ahead: a number on {have} of {len(S)}", loc="left", color=C.hexc(T.TEXT), fontsize=C.px(24), fontweight="semibold"); ax.set_yticks((-5, -2, 0, 2, 5))
        ax.set_xlabel("real seconds left", color=C.hexc(T.TEXT_2), fontsize=C.px(24))
    axes.flat[0].set_ylabel("error, seconds", color=C.hexc(T.TEXT_2), fontsize=C.px(24))


if __name__ == "__main__":
    C.chart(str(R / "media/last_test.png"), "Good in simulation, late on 2 of 4 real trains", "Each line starts when the board first shows a number. Copper: no number yet at the dotted line.",
            ["Run once, int8 on the IQ-9075, 25 Dec 2026. We drew the simulated clips, the same train in 3 versions."], plot, seed=5, grid=dict(nrows=1, ncols=2, sharey=True), top=80)
