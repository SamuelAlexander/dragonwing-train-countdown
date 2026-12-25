"""The app's figures the README quotes, read from its own logs and tables: app_headline.py -> results/app/headline.json"""
import csv, json, re, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parent.parent; A = R / "results/app"; sys.path[:0] = [str(R / "app"), str(R / "scripts")]
import site_check
runs = lambda f: [json.loads(m) for m in re.findall(r"^RUN (\{.*\})", (A / f).read_text(), re.M)]
S = [r for r in runs("speed.txt")]; fast = [r for r, p in zip(S, re.findall(r"--perf (\d)", (A / "speed.txt").read_text())) if p == "1"]; slow = [r for r in S if r not in fast]
two = {}
for k in ("real", "simulated"):
    D = [r for r in csv.DictReader(open(A / "forecast.csv")) if r["clip"].startswith("sim") == (k == "simulated")]; d = [abs(float(r["diff"])) for r in D if r["app"] and r["saved"]]
    two[k] = dict(both=len(d), median=f"{np.median(d):.2f} s", largest=f"{max(d):.2f} s", only_app=sum(not r["saved"] for r in D), only_test=sum(not r["app"] for r in D))
box = re.search(r"^ALL\s+\|\s+(\d+)\s+(\d+)\s+([\d.]+) %", (A / "boxes.txt").read_text(), re.M)
s = site_check.site(json.loads((R / "configs/sim_c2.json").read_text()), (1920, 1080), 40, 20, 51.3)
mean = lambda q: f"{np.mean([r['frames_per_s'] for r in q]):.0f} frames/s"
cam = max(runs("camera.txt"), key=lambda r: r["frames"] if r["registration"] == "fixed camera" else 0)
out = dict(clip_page_off=mean([r for r in fast if r["page"] == "off"]), clip_page_on=mean([r for r in fast if r["page"] != "off"]), clip_default_mode=mean(slow), usb_camera=f"{cam['frames_per_s']} frames/s",
           boxes_matched=f"{box[3]} %", boxes=f"{box[2]} of {box[1]}", forecast=two,
           site_example=dict(shows_a_train_for=f"{s['seconds']} s", rule=f"{s['need_s']} s", left_with_number=f"{s['seconds_with_number']} s", enough=s["enough"]),
           number_after_slowest=f"{max(site_check.delays().values()):.1f} s",
           site_check_farthest=re.search(r"farthest distance ([\d.]+ %)", (A / "site_check.txt").read_text())[1])
(A / "headline.json").write_text(json.dumps(out, indent=1) + "\n"); print(json.dumps(out, indent=1))
