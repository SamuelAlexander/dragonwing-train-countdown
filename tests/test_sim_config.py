"""No simulated config may give the forecast more than a real clip's config does. python tests/test_sim_config.py"""
import json, re, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R / "scripts"))
from sim_config import KEEP, as_real

real = [json.loads(p.read_text()) for p in (R / "configs").glob("*.json")]; real = [c for c in real if not c.get("synthetic")]
used = set().union(*(re.findall(r'\bc(?:\.get\(|\[)"(\w+)"', (R / "scripts" / f).read_text()) for f in ("eta.py", "replay.py", "detect.py", "common.py")))
extra = {k for k in used if k not in ("name", "path", "size") and not any(k in c for c in real)}      # read by the code, set by no real clip
assert not extra & set(KEEP), extra & set(KEEP)
assert {"hfov_deg", "click_px"} <= extra, extra
got = as_real(dict(file="a", train_width_m=2.6, hfov_deg=51.3, click_px=0.05, vp=[1, 2]))
assert got == dict(file="a", vp=[1, 2]), got
for p in (R / "configs").glob("*.json"):
    c = json.loads(p.read_text()); assert not c.get("synthetic") or not set(c) - set(KEEP), p.name
print("ok:", len(real), "real configs; read by the code but set by none of them:", " ".join(sorted(extra)))
