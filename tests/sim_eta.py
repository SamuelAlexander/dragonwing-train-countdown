"""(n) = runs of 4 that would show a number then; the errors are of those. Simulated approaches with exact truth, to check the forecast's signs, bias and spread. SIMULATED, never quoted as measured."""
import sys, json, itertools
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from eta import Forecast, with_far_errors

def scene(f=2000, h=5.0, off=2.0, line=30.0, click=0.0, rng=None, G=1.435):
    vx, vy = 960, 300; Z = np.array([line * .7, line, 60, 100, 160, 250, 400, 600.])[::-1]
    y = vy + f * h / Z; n = lambda: (rng.normal(0, click, len(Z)) if click else 0)
    L = np.c_[vx + f * (off - G / 2) / Z + n(), y]; R = np.c_[vx + f * (off + G / 2) / Z + n(), y]
    return dict(rail_left=L.tolist(), rail_right=R.tolist(), gauge_m=G, line_y=vy + f * h / line), (f, h, off, line, vx, vy)

def approach(p, v=25.0, a=0.0, W=3.0, tall=4.0, T=30.0, fps=5, jit=0.0, bias=0.0, first=20.0, rng=None):
    f, h, off, line, vx, vy = p
    for t in np.arange(T - first, T, 1 / fps):
        r = T - t; Z = line * 3 if v == 0 else line + v * r - 0.5 * a * r * r   # v = speed at the line; a > 0 = speeding up
        if Z > 650: continue
        n = rng.normal(0, jit, 3) if jit else (0, 0, 0)
        yield t, dict(bottom=vy + f * h / Z + bias + n[0], right=vx + f * (off + W / 2) / Z + bias + n[1], **(dict(height=f * tall / Z + 2 * bias + n[2]) if tall > h + 0.6 else {}))

def run(name, n=4, edges=None, **k):
    sk = {x: k.pop(x) for x in list(k) if x in ("f", "h", "off", "line", "click")}; E = {15: [], 10: [], 5: []}; early = []
    for s in range(n):
        rng = np.random.default_rng(s); c, p = scene(rng=rng, **sk); fc = Forecast(with_far_errors(c), line_m=p[3]); done = set(); ok = True
        for t, e in approach(p, rng=rng, **k):
            fc.add(t, **{x: v for x, v in e.items() if not edges or x in edges}); r = 30.0 - t
            for q in E:
                if q not in done and r <= q + 1e-6 and fc.ready():
                    o = fc(t); done.add(q); ok &= o["early"] <= r + 0.2
                    if Forecast.shown(o): E[q].append(o["likely"] - r)
        early.append(ok)
        if k.get("v") == 0: early[-1] = not any(E.values()); E = {q: [] for q in E}     # parked: right means no number at any of the three moments
    m = {q: (round(float(np.mean(v)), 2), round(float(np.std(v)), 2), len(v)) for q, v in E.items() if v}
    print(f"{name:34s} " + "  ".join(f"{q:2d}s {a:+6.2f} ±{b:4.2f} ({c})" for q, (a, b, c) in m.items()) + f"   {'no number' if k.get('v') == 0 else 'earliest held'} {sum(early)}/{n}", flush=True)
    return dict(name=name, err=m, early=f"{sum(early)}/{n}")

if __name__ == "__main__":
    CASES = [("perfect boxes", {}), ("offset 0 m", dict(off=0.0)), ("offset 8 m", dict(off=8.0)), ("40 km/h", dict(v=11.1)), ("160 km/h", dict(v=44.4)),
        ("jitter 1 px", dict(jit=1.0)), ("jitter 2 px", dict(jit=2.0)), ("boxes 1.5 px too big", dict(bias=1.5)), ("boxes 1.5 px too small", dict(bias=-1.5)),
        ("rail clicks off by 0.5 px", dict(click=0.5)), ("rail clicks off by 1 px", dict(click=1.0)), ("braking 0.5 m/s2", dict(a=-0.5, v=12.0)), ("speeding up 0.5 m/s2", dict(a=0.5)),
        ("fast 160, clicks 0.5, 1 px", dict(v=44.4, jit=1.0, click=0.5)), ("line 15 m", dict(line=15.0)), ("line 60 m", dict(line=60.0)), ("train 2.6 m wide, 1 px", dict(W=2.6, jit=1.0)), ("train 3.3 m wide, 1 px", dict(W=3.3, jit=1.0)), ("camera 1 m high, 1 px", dict(h=1.0, jit=1.0, off=3.0)), ("camera 1 m high, bottom only", dict(h=1.0, jit=1.0, off=3.0, edges=("bottom",))), ("realistic: 1 px, clicks 0.5", dict(jit=1.0, click=0.5)),
        ("low camera, clicks 1 px", dict(h=2.0, jit=1.0, click=1.0)), ("low camera, braking 0.5", dict(h=2.0, jit=1.0, click=0.5, a=-0.5, v=12.0)), ("low camera, speeding up 0.3", dict(h=2.0, jit=1.0, click=0.5, a=0.3, v=12.0)), ("standing still, 1 px", dict(h=2.0, jit=1.0, click=0.5, v=0.0))]
    k, m = (int(v) for v in sys.argv[1].split("/")) if len(sys.argv) > 1 else (0, 1)
    out = [run(n, **dict(o)) for n, o in CASES[k::m]]
    Path(__file__).resolve().parent.parent.joinpath(f"results/sim_{k}.json").write_text(json.dumps(out, indent=1))
