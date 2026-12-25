"""The app's forecast against the saved test's, frame by frame: app_chart.py -> images/app-vs-test.png, from results/app/forecast.csv"""
import csv, os, sys
from pathlib import Path
sys.path.insert(0, os.path.expanduser("~/Projects/studio/brand"))
import charts as C, tokens as T
R = Path(__file__).resolve().parent.parent; Q = [r for r in csv.DictReader(open(R / "results/app/forecast.csv")) if r["app"] and r["saved"]]


def plot(fig, ax):
    ax.set_xlim(0, 20); ax.set_ylim(0, 20); ax.set_xticks(range(0, 21, 5)); ax.plot([0, 20], [0, 20], color=C.hexc(T.TEXT_2), lw=C.px(1.5), ls=":")
    for sim, col in ((True, T.TEXT), (False, T.ACCENT)):
        P = [(float(r["saved"]), float(r["app"])) for r in Q if r["clip"].startswith("sim") == sim]
        ax.plot(*zip(*P), "o", color=C.hexc(col), ms=C.px(8), alpha=.75 if sim else 1, mew=0, label=f"{'simulated' if sim else 'real'} trains, {len(P)} frames")
    ax.set_xlabel("the test script's number, seconds", color=C.hexc(T.TEXT_2), fontsize=C.px(24)); ax.set_ylabel("the app's number, seconds", color=C.hexc(T.TEXT_2), fontsize=C.px(24))
    ax.legend(loc="upper left", frameon=False, labelcolor=C.hexc(T.TEXT), fontsize=C.px(24), handletextpad=.3)


if __name__ == "__main__":
    print(max(abs(float(r["diff"])) for r in Q), len(Q), max(float(r["app"]) for r in Q), max(float(r["saved"]) for r in Q))
    C.chart(str(R / "images/app-vs-test.png"), "The app stays close to what we tested", "Each dot is a moment. On the dotted line, the app and the test script agree.", ["12 clips, both on the IQ-9075's NPU. How well the two agree, not how accurate they are."], plot, seed=5)
