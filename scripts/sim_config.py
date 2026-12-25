"""A simulated clip's config as a real clip would have it: only what a person sets by hand on the picture. sim_config.py IN.config.json NAME -> configs/NAME.json
Left out: the train's true width (nothing reads it: the forecast always takes 3.0 m), the true lens angle and the near-zero click error, both of which
the forecast would use (eta.Track: hfov_deg, click_px) and no real clip has. The rails still come from the 3D scene, so they are more exact than marks made by eye."""
import json, sys
from pathlib import Path

KEEP = "file source credit synthetic setup_t gauge_m line_y vp mask rail_left rail_right arrival_t note".split()


def as_real(c):
    return {k: c[k] for k in KEEP if k in c}


if __name__ == "__main__":
    c = json.loads(Path(sys.argv[1]).read_text()); out = Path(__file__).resolve().parent.parent / "configs" / f"{sys.argv[2]}.json"
    out.write_text(json.dumps(as_real(c), indent=1) + "\n"); print(out.name, "left out:", " ".join(sorted(set(c) - set(KEEP))) or "nothing")
