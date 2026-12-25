"""The counts the README quotes from a scored run, as text a checker can match: headline.py NAME [ROUND] [MODEL] -> results/ROUND/headline.NAME.MODEL.json"""
import csv, json, sys
from pathlib import Path
name, rnd, model = (sys.argv[1:] + ["r2", "w8a8"][len(sys.argv) - 2:])[:3]; d = Path(__file__).resolve().parent.parent / "results" / rnd
R = [r for r in csv.DictReader(open(d / f"score.{name}.{model}.csv")) if r["scored"] == "yes"]; n = len(R); f = lambda k: sum(k(r) for r in R)
out = dict(clips=n, within_2_s_at_10_s=f"{f(lambda r: r['err_10'] != '' and abs(float(r['err_10'])) <= 2)} of {n}", detected_15_s_ahead=f"{f(lambda r: float(r['lead_s']) >= 15)} of {n}",
           clips_with_false_numbers=f"{f(lambda r: int(r['false_numbers']) > 0)} of {n}", earliest_held_at_10_s=f"{f(lambda r: r['early_10'] != '' and float(r['early_10']) <= 0)} of {n}")
if name == "short": out = dict(clips=n, within_2_s_at_5_s=f"{f(lambda r: r['err_5'] != '' and abs(float(r['err_5'])) <= 2)} of {n}", earliest_held_at_5_s=f"{f(lambda r: r['early_5'] != '' and float(r['early_5']) <= 0)} of {n}", clips_with_false_numbers=out["clips_with_false_numbers"])   # judged at 5 s
if "early_too_late" in R[0]:                                                        # how often the "earliest" time was already too late, over all numbers shown
    late = [tuple(map(int, r["early_too_late"].split(" of "))) for r in R]; out["earliest_too_late"] = f"{sum(a for a, _ in late)} of {sum(b for _, b in late)}"
(d / f"headline.{name}.{model}.json").write_text(json.dumps(out, indent=1) + "\n"); print(out)
