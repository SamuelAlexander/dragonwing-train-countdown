"""Arrival time of a train at a marked line, from one camera and two clicked rails.

Along the track, depth relative to the line is lam = gauge at the line / gauge at the train, both in pixels, so it needs
no lens data and follows dips in the track. The train is taken to keep its speed. A small grid over (seconds left, speed) scores what the
train's nose sets in every recent box: the bottom edge, a side that lies outward of the track, and the box height when the
roof stands above the horizon. Round 2 (24 Dec 2026): height and an unknown error of the far rail clicks were added
(mild acceleration was tried and is off: acc), and a box gets no number until it has been seen to move along the rails (Follow).
Only the earliest time assumes a change of speed: the hardest acceleration, from now on."""
import numpy as np

TAU = np.arange(0, 45.01, 0.5)[:, None]


class Track:
    """Two clicked rails -> distance along the track, from the gauge in pixels and the bend of the centre line.
    A lens guess (hfov_deg, 60 unless the config knows better) matters only on bends and for metres, not on straight track."""

    def __init__(self, c, train_width=3.0, far_px=0.0):
        """far_px: suppose the rails were clicked this much too narrow at their far end (nothing at the line)."""
        L, R = (np.array(sorted(c[k], key=lambda p: p[1]), float) for k in ("rail_left", "rail_right"))
        lo, hi = max(L[0, 1], R[0, 1]), min(L[-1, 1], R[-1, 1]); W = c.get("size", (1920, 1080))[0]
        yc = np.unique(np.r_[L[:, 1], R[:, 1]]); yc = yc[(yc >= lo) & (yc <= hi)]
        lc, rc = np.interp(yc, L[:, 1], L[:, 0]), np.interp(yc, R[:, 1], R[:, 0]); s = c.get("click_px", 0.7)
        s = s * max(1.0, float(np.median(np.abs(np.gradient((lc + rc) / 2, yc)))))      # shallow rails: 1 px of height is more sideways
        # Flat ground gives a gauge that is linear in the row. Bend a curve only when the clicks demand it (BIC).
        kg, km = self._fit(yc, rc - lc, s * 1.4, c.get("gauge_order"), 3), self._fit(yc, (lc + rc) / 2, s * 0.7, c.get("mid_order"), 8)
        if far_px:                                                                         # a straight wedge added to the gauge
            kg = np.polyadd(kg, np.array([-1.0, c["line_y"]]) * far_px / (c["line_y"] - lo))
        far = lo - max(0.0, (np.polyval(kg, lo) - 2.0) / max(np.polyval(np.polyder(kg), lo), 1e-3))   # on to a 2 px gauge
        ys = np.arange(np.floor(max(far, lo - 60)), hi + 1.0)
        def ev(k):                                                                         # straight on beyond the clicks
            y = np.clip(ys, lo, hi); return np.polyval(k, y) + np.polyval(np.polyder(k), y) * (ys - y)
        g, m = ev(kg), ev(km); ok = g > 1.5; ys, g, m = ys[ok], g[ok], m[ok]
        assert (np.diff(g) > 0).all(), "gauge must grow towards the camera"
        f = W / 2 / np.tan(np.radians(c.get("hfov_deg", 60) / 2)); q = np.geomspace(g[0], g[-1], 9)   # few nodes, evenly
        mq = np.interp(q, g, m); Zq = f / q                                                # spaced in depth: rows would amplify noise
        for _ in range(4):                                                                 # a rail pair at an angle looks wider
            head = np.gradient((mq - W / 2) / f * Zq, Zq); Zq = f / q * np.sqrt(1 + np.minimum(head ** 2, 25))
        assert (np.diff(Zq) < 0).all(), "the marked track doubles back"
        Z = np.exp(np.interp(np.log(g), np.log(q), np.log(Zq * q))) / g                    # smooth correction, exact gauge
        X = (m - W / 2) / f * Z; step = np.hypot(np.diff(X), np.diff(Z)); d = np.r_[np.cumsum(step[::-1])[::-1], 0.0]
        self.line_y = c["line_y"]; at = lambda v: float(np.interp(self.line_y, ys, v)); slope = float(np.interp(at(g), q, np.sqrt(1 + head ** 2)))
        zref = at(Z) * slope; self.lam = 1 + (d - at(d)) / zref; self.line_m = zref * c["gauge_m"]
        self.y, self.g, self.mid, self.gl = ys, g, m, at(g); self.y_clicked = lo; self.gauge_m = c["gauge_m"]
        self.px_per_m = self.gl / slope / c["gauge_m"]                                     # upright scale at the line
        zr = (Z / at(Z))[::-1]; self.depth_at = lambda lam: np.interp(lam, self.lam[::-1], zr) + np.maximum(lam - self.lam[0], 0) * zr[-1] / self.lam[0]
        half = 0.5 * train_width / c["gauge_m"]
        self.side = {"right": m + half * g, "left": m - half * g}
        lam_up = self.lam[::-1]
        self.y_at = lambda lam: np.interp(lam, lam_up, ys[::-1])
        self.x_at = lambda lam, w: np.interp(lam, lam_up, m[::-1]) + w * np.interp(lam, lam_up, g[::-1])   # w: side offset in gauges, signed
        self.usable = {s: (np.diff(v).min() > 0.02 if s == "right" else np.diff(v).max() < -0.02) for s, v in self.side.items()}
        self.lam_max = lam_up[-1]      # the far end of the track that was marked

    def holds(self, bottom, left=None, right=None):
        """Is this box's nose on the marked rails? Parked trains and trains on the next track fail. Setup pixels, None = cut off."""
        if bottom is None: return True                                                     # already past the bottom of the picture
        g, m = np.interp(bottom, self.y, self.g), np.interp(bottom, self.y, self.mid)
        if bottom < self.y[0] - 10 or (left is not None and m < left - 0.5 * g - 4) or (right is not None and m > right + 0.5 * g + 4): return False
        for v, side in ((left, "left"), (right, "right")):
            if v is not None and self.usable[side] and abs(v - np.interp(bottom, self.y, self.side[side])) > 1.2 * g + 8: return False
        return True

    @staticmethod
    def _fit(x, v, sig, order=None, top=3):
        best = None; x0, sc = x.mean(), np.ptp(x) / 2
        for o in ([order] if order else range(1, min(top + 1, len(x) - 2))):
            k = np.polyfit((x - x0) / sc, v, o); bic = np.sum(((np.polyval(k, (x - x0) / sc) - v) / sig) ** 2) + (o + 1) * np.log(len(x))
            if best is None or bic < best[0] - 2: best = (bic, k)
        p = np.poly1d(best[1])(np.poly1d([1 / sc, -x0 / sc])); return np.atleast_1d(p.coeffs)


class Forecast:
    """Feed (t, edges in setup pixels) once per frame; ask for (likely, early, late) and the evidence that it moves."""

    def __init__(self, track, window=8.0, sig=2.0, v=(0.8, 60.0), pad=(0.0, -1.5, 1.5), half_m=(0.95, 1.15, 1.4, 1.6), tall_m=(3.3, 3.7, 4.1, 4.6, 5.1),
                 rel=0.03, acc=((0.0, 1.0),), a_max=1.0, line_m=None):
        self.tracks = [(track, 0.5)] + [(t, 0.25) for t in getattr(track, "variants", [])]; self.k = track; self.window, self.sig, self.rel, self.obs = window, sig, rel, []
        m = line_m or track.line_m; self.nu = np.geomspace(*v, 72)[None] / m; self.pad, self.half, self.tall = pad, [h / track.gauge_m for h in half_m], tall_m
        self.acc = [(a / m, np.log(p)) for a, p in acc]; self.a_max = a_max / m

    def add(self, t, bottom=None, left=None, right=None, height=None, scale=1.0, size=0.0):
        """size: box height in pixels. Detectors miss an edge by a share of the box, so big boxes get a wider error."""
        scale = np.hypot(scale, self.rel * size / self.sig)
        if bottom is not None: self.obs.append((t, "bottom", bottom, scale * (1.0 if bottom >= self.k.y_clicked else 2.0)))   # beyond the clicks the rails are a guess
        for s, v in (("left", left), ("right", right)):
            if v is not None and self.k.usable[s]: self.obs.append((t, s, v, scale))
        if height is not None: self.obs.append((t, "height", height, scale * 1.4))
        self.obs = [o for o in self.obs if o[0] > t - self.window]

    def ready(self, min_span=2.0):
        t = [o[0] for o in self.obs]
        return len(set(t)) >= 4 and max(t) - min(t) >= min_span

    def _bins(self, now):
        b = {}
        for t, e, v, sc in self.obs: b.setdefault((round(now - t), e), []).append((t, v, sc))                                    # one-second medians
        return [(np.mean([o[0] for o in g]) - now, e, np.median([o[1] for o in g]), np.mean([o[2] for o in g]) / min(len(g), 2) ** 0.5) for (_, e), g in b.items()]

    def _score(self, k, bins, lam_of):
        """Log likelihood on the grid for one version of the track; padding, half-width and height of the train are summed out."""
        L = {p: {} for p in self.pad}
        for s, e, v, sc in bins:
            lam = lam_of(s); sg = self.sig * sc; far = lam > k.lam_max; y = None
            fit = lambda r: 1 + (np.where(far, np.abs(r) + 3 * self.sig, r) / sg) ** 2 / 3 if far.any() else 1 + (r / sg) ** 2 / 3
            if e == "bottom": y = k.y_at(lam)
            elif e == "height": y = k.px_per_m / k.depth_at(np.maximum(lam, 0.05))
            else: mid = k.x_at(lam, 0.0); g = k.x_at(lam, 1.0) - mid
            for p in self.pad:
                if e == "bottom": opts = [(0, fit(v - p - y))]
                elif e == "height": opts = [(h, 1 + ((v - 2 * p - h * y) / sg) ** 2 / 3) for h in self.tall]
                else: q = 1 if e == "right" else -1; opts = [(w, fit(v - q * p - mid - q * w * g)) for w in self.half]
                d = L[p].setdefault(e if e in ("bottom", "height") else "side", {})
                for o, c in opts: d[o] = d[o] * c if o in d else c                          # products first, one logarithm at the end: 3x faster
        L = {p: {k_: {o: -2 * np.log(c) for o, c in d.items()} for k_, d in v.items()} for p, v in L.items()}
        lse = lambda a: np.logaddexp.reduce(np.array(a), 0) - np.log(len(a))
        return lse([sum(lse(list(d.values())) for d in L[p].values()) for p in self.pad])

    def __call__(self, now):
        bins = self._bins(now); S = []; still = -np.inf
        for k, pk in self.tracks:
            for a, pa in self.acc:
                S.append((a, self._score(k, bins, lambda s: 1 + self.nu * (TAU - s) + 0.5 * a * (TAU ** 2 - s ** 2)) + np.log(pk) + pa))
            still = max(still, float(self._score(k, bins, lambda s: np.geomspace(0.6, k.lam_max, 150)[None]).max()) + np.log(pk))
        for i, (a, L) in enumerate(S): S[i] = (a, np.where((self.nu + a * TAU > 0.2 * self.nu) & (self.nu - a * self.window > 0.1 * self.nu), L, -np.inf))   # it neither stops nor stood still
        top = max(float(L.max()) for _, L in S); P = [(a, np.exp(L - top)) for a, L in S]; w = sum(p for _, p in P)
        pt = w.sum(1); c = np.r_[0, np.cumsum(pt)] / pt.sum(); edge = np.r_[TAU[:, 0] - 0.25, TAU[-1, 0] + 0.25]
        q = lambda f: max(0.0, float(np.interp(f, c, edge)))
        n, x = self.nu, []                                                                 # earliest: from now on it accelerates as hard as trains do
        for a, p in P:
            d = n * TAU + 0.5 * a * TAU ** 2; x.append(np.maximum(0, (-n + np.sqrt(n ** 2 + 2 * self.a_max * np.maximum(d, 0))) / self.a_max))
        x, p = np.array(x).ravel(), np.array([p for _, p in P]).ravel(); i = np.argsort(x); cs = np.cumsum(p[i]); early = float(x[i][np.searchsorted(cs, 0.05 * cs[-1])])
        return dict(likely=q(0.5), lo=q(0.05), hi=q(0.95), early=early, nu=float(self.nu[0, np.searchsorted(np.cumsum(w.sum(0)), 0.5 * w.sum())]), moves=top - still)

    @staticmethod
    def shown(f, was=False, moves=6.0):
        """A number needs proof that the train moves along the rails, and a 90% range that is narrow enough. Once up (was), it
        stays until the range is clearly too wide, so that it does not blink."""
        return f["moves"] >= moves and f["hi"] - f["lo"] <= max(3.0, (0.8 if was else 0.6) * f["likely"])


class Follow:
    """Every train-like box on the marked rails gets its own trail and its own forecast. The number belongs to the trail that
    approaches; a parked train keeps its trail but never gets a number, and cannot hide a moving one."""

    def __init__(self, track, horizon, gap=2.5, **k):
        self.k, self.horizon, self.gap, self.opt, self.trails, self.n = track, horizon, gap, k, [], 0

    def __call__(self, t, boxes, ask=True):
        """boxes: dicts with score, scale and setup-pixel edges (bottom, left, right, top; None = cut off). Returns (trail, forecast) or None."""
        self.trails = [r for r in self.trails if t - r["t"] <= self.gap]
        for b in sorted(boxes, key=lambda b: b["scale"] - 0.1 * b["score"]):                # the sharpest view first; the same train again is skipped
            best = None
            for r in self.trails:
                d = self._gap(r["b"], b)
                if d < 1 and (best is None or d < best[0]): best = (d, r)
            if best is None:
                self.n += 1; best = (0, dict(id=self.n, f=Forecast(self.k, **self.opt), t=None)); self.trails.append(best[1])
            r = best[1]
            if r["t"] == t: continue
            tall = b["height"] if b["top"] is not None and b["bottom"] is not None and b["top"] < self.horizon - 0.15 * b["height"] else None
            r["t"], r["b"] = t, b; r["f"].add(t, b["bottom"], b["left"], b["right"], tall, b["scale"], b["height"])
        if not ask: return None                                                            # only the trails are kept up
        got = []
        for r in self.trails:
            if r["t"] == t and r["f"].ready():
                f = r["f"](t); b = r["b"]["bottom"]; near = b is None or b >= self.k.y_clicked - 5     # beyond the marked rails the distance is a guess
                r["on"] = f["shown"] = near and Forecast.shown(f, r.get("on", False)); got.append((r, f))
        return max(got, key=lambda g: (g[1]["shown"], g[1]["moves"]), default=None)

    def _gap(self, a, b):
        """0 = same nose, 1 = too far apart. The nose: bottom edge, and the outward side if there is one, else any side or the middle."""
        h = max(12.0, min(a["height"], b["height"])); d = []
        if a["bottom"] is not None and b["bottom"] is not None: d.append(abs(a["bottom"] - b["bottom"]) / (6 + 0.25 * h))
        s = next((s for s in ("left", "right") if self.k.usable[s] and a[s] is not None and b[s] is not None), None)
        if s: d.append(abs(a[s] - b[s]) / (10 + 0.45 * h))
        else: d += [min(abs(a[s] - b[s]) for s in ("left", "right", "mid") if a[s] is not None and b[s] is not None) / (10 + 0.45 * h), abs(np.log(a["height"] / b["height"])) / 0.5]      # with a side, the box may end at the front or at the tail
        return max(d)


def with_far_errors(c, width=3.0, far_px=(-1.0, 1.0)):
    """The track as clicked, plus versions with the far end of the gauge a little wrong; a version that makes no sense is left out."""
    k = Track(c, width); k.variants = []
    for f in far_px:
        try: k.variants.append(Track(c, width, f))
        except AssertionError: pass
    return k
