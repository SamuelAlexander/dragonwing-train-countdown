"""The README's moving pictures, drawn from the saved runs: clips.py NAME... [--still T] -> media/clips/NAME.mp4 and images/NAME.gif
Every number on screen is the forecast the run saved for that moment (results/*/eta), rounded to whole seconds; nothing is smoothed or drawn by hand.
"Actual time left" comes from the arrival set before the run (by eye for real clips, from the 3D scene for simulated ones)."""
import argparse, csv, os, subprocess, sys
from pathlib import Path
sys.path[:0] = [os.path.expanduser("~/Projects/studio/brand"), str(Path(__file__).resolve().parent)]
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
import fine as F, tokens as T, typo
from common import ROOT, load_config, setup_frame, Registrar, warp, invert
import common
from eta import Track

EMPTY = os.environ.get("TRAIN_EMPTY", str(ROOT / "clips_empty"))
W, H, BAR = 960, 720, 150
rd = lambda p: list(csv.DictReader(open(ROOT / p)))


def frames(path, fps, a, b):
    """The picture that was newest at each moment. Read from the start of the clip on purpose: common.frames() with a later start hands over pictures up to one period late
    (0.07 s at 10 a second, measured 25 Dec 2026). The saved detections were read from the start, so the numbers were never touched by it."""
    n = 0
    for k, (_, im) in enumerate(common.frames(path, 30, 0, b + .1)):
        while a + n / fps < b - 1e-6 and (a + n / fps) * 30 + 1e-6 < k + 1: yield a + n / fps, im; n += 1


# The operator's name and the unit number on the front of the train in the miss, read by eye: second, middle x, row of the name, row of the number, half the name's width. Pixels of the clip.
NAME = {"gimcheon": np.array([(3.6, 879, 694, 706, 18), (4.6, 878, 711, 724, 20), (5.6, 878, 732, 745, 21), (6.6, 876, 759, 772, 23), (7.6, 875, 796, 811, 26), (8.2, 871, 822, 838, 28), (8.8, 868, 856, 874, 30),
                              (9.4, 868, 897, 918, 33), (9.9, 865, 942, 963, 37), (10.4, 862, 999, 1022, 41), (11.0, 858, 1080, 1106, 46)], float)}


def hide(name, t, im):
    """The clip's picture with that name and number blurred. For drawing only: the detector saw the untouched clip."""
    if name not in NAME or not NAME[name][0, 0] <= t <= NAME[name][-1, 0]: return im
    x, y0, y1, w = (np.interp(t, NAME[name][:, 0], NAME[name][:, j]) for j in (1, 2, 3, 4)); h, W_ = im.shape[:2]; a, b, c, d = int(x - 2 * w), int(y0 - w), int(x + 2 * w), int(y1 + w)
    b, d = max(0, b), min(h, d)
    if d - b < 4: return im
    im = im.copy(); q = im[b:d, a:c].astype(np.float32); m = np.zeros(q.shape[:2], np.float32); cv2.rectangle(m, (int(.65 * w), int(y0 - .5 * w) - b), (int(3.35 * w), int(y1 + .38 * w) - b), 1, -1)
    m = cv2.GaussianBlur(m, (0, 0), .1 * w)[..., None]; im[b:d, a:c] = (q * (1 - m) + cv2.GaussianBlur(q, (0, 0), .55 * w) * m).astype(np.uint8); return im


class Run:
    """One clip with its saved run: the box, the number and the marked track at any moment."""

    def __init__(self, n, where, size, window=None):
        if where == "empty": common.CLIPS = Path(EMPTY)
        else: common.CLIPS = Path(os.environ.get("TRAIN_CLIPS", Path.home() / "Datasets/train-countdown/clips"))
        self.c = c = load_config(n); self.n, self.size = n, size; self.T = c.get("arrival_t"); self.k = Track(c); self.reg = Registrar(setup_frame(c), c.get("mask"))
        self.E = {round(float(e["t"]) * 3): e for e in rd(f"results/{where}/eta/{n}.w8a8.csv")}; self.D = {}; tr = rd(f"results/{where}/eta/{n}.w8a8.trails.csv")
        for s in ("", ".c320"):
            for r in rd(f"results/detect/{n}.w8a8{s}.csv"):
                if r["view"] != "none": self.D[(round(float(r["t"]) * 3), r["view"], round(float(r["score"]), 3))] = [float(r[q]) for q in ("x1", "y1", "x2", "y2")]
        self.B = {}
        for r in tr: self.B[round(float(r["t"]) * 3)] = self.D.get((round(float(r["t"]) * 3), r["view"], round(float(r["score"]), 3)))
        w, h = c["size"]; a = size[0] / size[1]
        if window is None:
            y0, y1 = max(0, c["vp"][1] - 0.16 * h), min(h, c["line_y"] + 0.07 * h); hh = y1 - y0; ww = min(w, hh * a); hh = ww / a; x = np.interp(c["line_y"], self.k.y, self.k.mid); mx = (x + c["vp"][0]) / 2
            x0 = float(np.clip(mx - ww / 2, 0, w - ww)); y0 = float(np.clip(y1 - hh, 0, h - hh)); window = (x0, y0, x0 + ww, y0 + hh)
        self.win = window

    def number(self, t):
        e = self.E.get(int(np.floor(t * 3 + 1e-6))); return e if e and e["shown"] == "1" and (self.T is None or t < self.T) else None

    def first(self): return min((k / 3 for k, e in self.E.items() if e["shown"] == "1"), default=None)

    def draw(self, t, im, tint=True):
        """The frame, cropped, with the marked track, the line and the detector's own box."""
        M, _, _ = self.reg(im); im = hide(self.n, t, im); I = invert(M) if M is not None else np.array([[1., 0, 0], [0, 1, 0]]); k, c = self.k, self.c
        x0, y0, x1, y1 = self.win; s = self.size[0] / (x1 - x0); q = lambda P: (np.asarray(P, float) - (x0, y0)) * s
        v = Image.fromarray(cv2.resize(im[int(y0):int(y1), int(x0):int(x1)], self.size, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)[..., ::-1]); o = F.Overlay(v, s=1.0)
        b = self.B.get(int(np.floor(t * 3 + 1e-6))) if self.T is None or t < self.T else None; nose = warp(M, [[(b[0] + b[2]) / 2, b[3]]])[0][1] if b and M is not None else 0
        rows = (k.y <= c["line_y"]) & (k.y >= nose); y, m, g = k.y[rows], k.mid[rows], k.g[rows]
        if not b and (self.T is None or t < self.T):                                         # nothing found: only the two marked rails
            for w in (-.5, .5): o.path([tuple(p) for p in q(warp(I, np.c_[m + w * g, y]))], F.AQUA, px=3)
        elif b and tint and len(y) > 1:
            P = np.r_[q(warp(I, np.c_[m - .5 * g, y])), q(warp(I, np.c_[m + .5 * g, y]))[::-1]]; z = Image.new("L", self.size, 0); ImageDraw.Draw(z).polygon([tuple(p) for p in P], fill=88)
            o.img = Image.composite(Image.new("RGB", self.size, F.AQUA), o.img, z)
        gl = np.interp(c["line_y"], k.y, k.g); ml = np.interp(c["line_y"], k.y, k.mid); o.path([tuple(p) for p in q(warp(I, [[ml - 1.1 * gl, c["line_y"]], [ml + 1.1 * gl, c["line_y"]]]))], F.AQUA, px=6)
        if b: (a0, b0), (a1, b1) = q([b[:2], b[2:]]); o.box((a0, b0, a1 - a0, b1 - b0), F.AZURE)
        return o.render()


def bar(w, parts, note=None):
    """The panel under the footage. parts: (label, figure, color) from left to right; note: one line at the right."""
    g = T.ground((w, BAR), "bar", seed=5).convert("RGB"); d = ImageDraw.Draw(g); x = 28; step = (w - 56) / max(2, len(parts))
    for lab, fig, col in parts: typo.put(d, (x, 40), lab, "SemiBold", 25, fill=T.TEXT_2); typo.put(d, (x, 122), fig, "ExtraBold", 80 if len(fig) < 6 else 46, fill=col, tab=len(fig) < 6); x += step
    if note:
        for i, l in enumerate(note.split("\n")): typo.put(d, (w - 28, 64 + 36 * i), l, "SemiBold", 27, fill=T.TEXT, anchor="rs")
    return g


def tag(img, text):
    d = ImageDraw.Draw(img); w = typo.width(text, "Bold", 24); d.rectangle((0, 0, w + 28, 42), fill=T.INK); typo.put(d, (14, 30), text, "Bold", 24, fill=T.TEXT); return img


def tiny(img, text, y=None):
    """The label on drawn footage: 1.5 % of the short side, white at 60 %, soft shadow, no box, bottom left. y: its baseline, if the footage ends above the picture's edge."""
    s = min(img.size); z = max(10, round(.015 * s)); x = round(.02 * s); y = y or img.height - x; a = Image.new("L", img.size, 0); typo.put(ImageDraw.Draw(a), (x, y), text, "SemiBold", z, fill=255)
    img.paste((0, 0, 0), (0, 0), a.filter(ImageFilter.GaussianBlur(z / 6)).point(lambda v: min(255, round(v * 1.1)))); img.paste((255, 255, 255), (0, 0), a.point(lambda v: round(v * .6))); return img


def mark(p): return T.paste_bug(p, frac=.035, alpha=.85, margin=.02, colour="white")


def secs(e): return f"{max(0, round(float(e['likely'])))} s" if e else "–"


def single(n, where, a, b, miss=False, label=None, fps=10):
    """One clip: what the board shows, what is actually left."""
    r = Run(n, where, (W, H - BAR)); f0 = r.first(); hold = None
    for t, im in frames(r.c["path"], fps, a, b):
        v = r.draw(t, im); e = r.number(t); left = r.T - t
        if label: tag(v, label)
        note = "no number yet" if t < f0 else (f"number came\n{r.T - f0:.1f} s ahead" if left <= 0 else f"{abs(float(e['likely']) - left):.1f} s off" if e else "")
        p = Image.new("RGB", (W, H)); p.paste(v, (0, 0)); p.paste(bar(W, [("The board says", secs(e) if left > 0 else "arrived", T.ACCENT if e and left > 0 else T.TEXT), ("Actual time left", f"{max(0, left):.1f} s" if left < 9.95 else f"{left:.0f} s", T.TEXT)], note), (0, H - BAR)); yield mark(p); hold = p
    for _ in range(int(1.6 * fps)): yield hold


def pair(A, B, fps, dur, titles, label=None):
    """Two clips side by side. A, B: (clip, where, start)."""
    w = W // 2 - 3; R = [Run(n, wh, (w, H - BAR), win) for n, wh, _, win in (A, B)]; G = [frames(r.c["path"], fps, s[2], s[2] + dur) for r, s in zip(R, (A, B))]; hold = None
    for (ta, ia), (tb, ib) in zip(*G):
        p = Image.new("RGB", (W, H), T.INK)
        for j, (r, t, im) in enumerate(zip(R, (ta, tb), (ia, ib))):
            v = tag(r.draw(t, im), titles[j]); e = r.number(t); x = j * (w + 6); p.paste(v, (x, 0))
            if r.T is None: q = [("The board says", "no number" if not e else secs(e), T.TEXT)]
            else: left = r.T - t; q = [("The board says", secs(e) if left > 0 else "arrived", T.ACCENT if left > 0 else T.TEXT), ("Actual time left", f"{max(0, left):.0f} s", T.TEXT)]
            p.paste(bar(w, q), (x, H - BAR))
        if label: tiny(p, label, H - BAR - 14)
        yield mark(p); hold = p
    for _ in range(int(1.5 * fps)): yield hold


def steps(n, where, a, b, fps=10):
    """How it works, four panels of one moment: the whole picture with the two close views, the closest view, the way still to go, the seconds."""
    pw, ph = 477, 357; r = Run(n, where, (pw, ph)); c = r.c; w, h = c["size"]; hist = []; hold = None; fw = min(w, h * pw / ph); cx = float(np.clip(c["vp"][0] - fw / 2, 0, w - fw)); r.win = (cx, 0, cx + fw, fw * ph / pw)
    for t, im in frames(c["path"], fps, a, b):
        M, _, _ = r.reg(im); vx, vy = warp(invert(M), [c["vp"]])[0]; e = r.number(t); left = r.T - t; box = r.B.get(int(np.floor(t * 3 + 1e-6))) if left > 0 else None; s = pw / fw; P = []
        v = Image.fromarray(cv2.resize(im[0:int(r.win[3]), int(cx):int(cx + fw)], (pw, ph), interpolation=cv2.INTER_AREA)[..., ::-1]); d = ImageDraw.Draw(v); z = {}
        for q in (640, 320): x = int(np.clip(vx - q / 2, 0, w - q)); y = int(np.clip(vy - q * .4, 0, h - q)); z[q] = (x, y); d.rectangle(((x - cx) * s, y * s, (x + q - cx) * s, (y + q) * s), outline=T.TEXT, width=2)
        P.append(tag(v, "1  Look: three views a time"))
        q = 320 if e is None or box is None or box[2] - box[0] < 250 else 640; x, y = z[q]; hh = int(q * ph / pw)
        if box is not None and (box[2] > x + q or box[3] > y + (q + hh) // 2): q = int(min(h * pw / ph, w, max(640, 1.25 * (box[2] - box[0]), 1.25 * (box[3] - box[1]) * pw / ph))); hh = int(q * ph / pw); x = int(np.clip((box[0] + box[2]) / 2 - q / 2, 0, w - q)); y = int(np.clip((box[1] + box[3]) / 2 - hh / 2, 0, h - hh)) - (q - hh) // 2
        v = Image.fromarray(cv2.resize(im[y + (q - hh) // 2:y + (q - hh) // 2 + hh, x:x + q], (pw, ph), interpolation=cv2.INTER_CUBIC)[..., ::-1]); o = F.Overlay(v, s=1.0)
        if box is not None: k = pw / q; o.box(((box[0] - x) * k, (box[1] - y - (q - hh) // 2) * k, (box[2] - box[0]) * k, (box[3] - box[1]) * k), F.AZURE)
        P.append(tag(o.render(), "2  Find the train"))
        P.append(tag(r.draw(t, im), "3  Measure the way still to go")); g = T.ground((pw, ph), "low", seed=5).convert("RGB"); d = ImageDraw.Draw(g); y0 = ph - 52
        if box is not None and box[3] < h - 4: lam = float(np.interp(warp(M, [[(box[0] + box[2]) / 2, box[3]]])[0][1], r.k.y, r.k.lam)); hist.append((t, lam - 1))
        d.line((40, y0, pw - 24, y0), fill=T.TEXT_2, width=2); X = lambda t: 40 + (pw - 64) * (t - a) / (r.T - a); top = max([m for _, m in hist] + [1e-6]) if hist else 1; Y = lambda m: y0 - (y0 - 150) * max(0, m) / top
        for tt, m in hist: d.ellipse((X(tt) - 4, Y(m) - 4, X(tt) + 4, Y(m) + 4), fill=F.AZURE)
        d.line((X(r.T), y0 - 190, X(r.T), y0), fill=F.AQUA, width=3); typo.put(d, (40, ph - 20), "way still to go, over time", "SemiBold", 20, fill=T.TEXT_2); typo.put(d, (28, 128), secs(e) if left > 0 else "arrived", "ExtraBold", 84 if left > 0 else 52, fill=T.ACCENT if e and left > 0 else T.TEXT)
        P.append(tag(g, "4  When do the dots hit zero?")); p = Image.new("RGB", (W, H), T.INK)
        for i, v in enumerate(P): p.paste(v, (i % 2 * (pw + 6), i // 2 * (ph + 6)))
        yield mark(p); hold = p
    for _ in range(int(1.5 * fps)): yield hold


CLIPS = {
    "how-it-works": (10, lambda: steps("uk218495", "r3", 1.4, 8.9)),
    "real-works": (10, lambda: single("uk218495", "r3", 1.4, 8.9)),
    "real-misses": (10, lambda: single("gimcheon", "r3", 2.4, 9.9)),
    "real-long": (10, lambda: single("uk341394", "r3", 13.2, 23.0)),
    "speed-changes": (3, lambda: pair(("sim_l5", "r3", 23.695 - 12.0, None), ("sim_l6", "r3", 8.0, None), 3, 12.7, ("Braking", "Speeding up"), "Simulated")),
    "no-train-coming": (10, lambda: pair(("e341392", "empty", 14.0, None), ("e221838", "empty", 4.6, None), 10, 8.0, ("Train on the next track", "Train driving away"))),
}

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("names", nargs="+"); a.add_argument("--still", type=float, nargs="*", help="only these moments, as shares of the clip, side by side"); a = a.parse_args()
    for n in a.names:
        fps, make = CLIPS[n]; (ROOT / "media/clips").mkdir(parents=True, exist_ok=True)
        if a.still:
            P = list(make()); Image.fromarray(np.hstack([np.asarray(P[int(s * (len(P) - 1))]) for s in a.still])).save(ROOT / f"media/clips/{n}.still.jpg", quality=88); print(n, len(P), "frames"); continue
        out = ROOT / f"media/clips/{n}.mp4"; p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
        for f in make(): p.stdin.write(np.asarray(f.convert("RGB")).tobytes())
        p.stdin.close(); p.wait(); g = ROOT / f"images/{n}.gif"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(out), "-vf", f"fps={min(fps, 6)},hqdn3d=4:3:8:6,scale=600:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=80:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle", str(g)], check=True); print(n, out.stat().st_size // 1000, "KB mp4", g.stat().st_size // 1000, "KB gif")
