"""The main video in two shapes, from the saved runs: main_video.py 16x9|9x16 OUT.mp4 [--fps 30] [--crf 18] | main_video.py 16x9|9x16 SHEET.jpg --stills
Every number is the forecast the run saved for that moment (results/*/eta), rounded to whole seconds. "Actual time left" comes from the arrival read by eye before the run.
The boxes are the detector's own, three a second; between two of them the box is drawn on the straight line from one to the next, so that it stays on the train.
All footage is real; nothing here is simulated. The page in the app scene was filmed on a Mac with the boxes the board saved (scripts/film_app.py)."""
import argparse, os, subprocess, sys
from pathlib import Path
import numpy as np, cv2
from PIL import Image, ImageDraw
import clips as K
from clips import F, T, typo, ROOT, Run, secs, frames, hide
from common import invert, warp
cv2.setNumThreads(2)
sys.path.insert(0, os.path.join(os.environ.get("STUDIO", os.path.expanduser("~/Projects/studio")), "brand"))

SEED = 5
PHONE = (14, 148.64, 362, 203.6)                                                     # the picture on the page's phone layout: left, top, width, height
# foot: the footage (9x16: it fades into the ground at fade, in rows of the picture). true: left of the forecast, left of the time left, rows of label and figure. foot: the footage. cap: left, first baseline, widest line, size of the line on screen. num: left and baseline of the number, its size. unit, true: baselines under it. edge: right end of the text.
SHAPES = {"16x9": dict(size=(1920, 1080), foot=(0, 0, 1300, 1080), cap=(1360, 128, 500, 54), num=(1352, 690, 420), unit=764, true=(1360, 1600, 930, 1000), graph=(1360, 800, 1860, 960), word=100),
          "9x16": dict(size=(1080, 1920), foot=(0, 210, 1080, 1290), fade=(95, 245, 1000, 1070), cap=(60, 292, 880, 54), num=(56, 1425, 265), unit=1470, true=(430, 660, 1300, 1375), graph=(430, 1290, 920, 1420), word=100)}


class Smooth(Run):
    """A run whose box moves evenly between two detections."""

    def box(self, t):
        ks = sorted(k for k, b in self.B.items() if b); q = t * 3
        a = max((k for k in ks if k <= q + 1e-6), default=None); b = min((k for k in ks if k > q + 1e-6), default=None)
        if a is None or (self.T is not None and t >= self.T): return None
        if b is None or b - a > 3: return self.B[a] if q - a <= .6 else None
        w = (q - a) / (b - a); return [(1 - w) * x + w * y for x, y in zip(self.B[a], self.B[b])]

    def picture(self, t, im, views=False, zoom=None, tint=True, rails=True, always=False):
        """The frame, cropped. views: the two close views as white frames. zoom: show this close view (its side in pixels) instead of the window."""
        M, _, _ = self.reg(im); im = hide(self.n, t, im); I = invert(M) if M is not None else np.array([[1., 0, 0], [0, 1, 0]]); k, c, (w, h) = self.k, self.c, self.c["size"]; W, H = self.size
        vx, vy = warp(I, [c["vp"]])[0]; V = {q: (float(np.clip(vx - q / 2, 0, w - q)), float(np.clip(vy - q * .4, 0, h - q))) for q in (640, 320)}
        x0, y0, x1, y1 = self.win
        if zoom: x0, y = V[zoom]; hh = zoom * H / W; bb = self.box(t); y0 = float(np.clip((bb[1] + bb[3]) / 2 - hh / 2 if bb else y, y, y + zoom - hh)); x1, y1 = x0 + zoom, y0 + hh
        s = W / (x1 - x0); q = lambda P: (np.asarray(P, float) - (x0, y0)) * s
        v = cv2.warpAffine(im, np.array([[s, 0, -x0 * s], [0, s, -y0 * s]]), self.size, flags=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE); o = F.Overlay(Image.fromarray(v[..., ::-1]), s=1.0)
        b = self.box(t); began = any(kk <= t * 3 for kk, bb in self.B.items() if bb)
        if rails and (not began or always):
            rows = k.y <= c["line_y"]
            for d in (-.5, .5): o.path([tuple(p) for p in q(warp(I, np.c_[k.mid[rows] + d * k.g[rows], k.y[rows]]))], F.AQUA, px=3)
        elif b and tint and M is not None:
            nose = warp(M, [[(b[0] + b[2]) / 2, b[3]]])[0][1]; rows = (k.y <= c["line_y"]) & (k.y >= nose); y, m, g = k.y[rows], k.mid[rows], k.g[rows]
            if len(y) > 1:
                P = np.r_[q(warp(I, np.c_[m - .5 * g, y])), q(warp(I, np.c_[m + .5 * g, y]))[::-1]]; z = Image.new("L", self.size, 0); ImageDraw.Draw(z).polygon([tuple(p) for p in P], fill=88)
                o.img = Image.composite(Image.new("RGB", self.size, F.AQUA), o.img, z)
        if rails and (self.T is None or t < self.T + .4):
            gl, ml = np.interp(c["line_y"], k.y, k.g), np.interp(c["line_y"], k.y, k.mid); o.path([tuple(p) for p in q(warp(I, [[ml - 1.1 * gl, c["line_y"]], [ml + 1.1 * gl, c["line_y"]]]))], F.AQUA, px=7)
        if b: (a0, b0), (a1, b1) = q([b[:2], b[2:]]); o.box((a0, b0, a1 - a0, b1 - b0), F.AZURE)
        v = o.render().convert("RGB")
        if views: self.views = [tuple(q([[a, e], [a + n, e + n]]).ravel()) for n, (a, e) in V.items()] + ([(3, 3, W - 4, H - 4)] if W > H else [])
        return v


class Video:
    def __init__(self, shape, fps):
        self.shape, self.s, self.fps = shape, SHAPES[shape], fps; W, H = self.s["size"]; self.wide = W > H; self.fs = (self.s["foot"][2] - self.s["foot"][0], self.s["foot"][3] - self.s["foot"][1])
        if self.wide: self.base = Image.new("RGB", (W, H), T.INK); self.base.paste(T.ground((W - self.fs[0], H), "panel", seed=SEED).convert("RGB"), (self.fs[0], 0))
        else: self.base = T.ground((W, H), "tall", seed=SEED).convert("RGB")
        self.mask = None
        fade = lambda *f: Image.fromarray(np.repeat(np.interp(np.arange(self.fs[1]), f, (0, 1, 1, 0))[:, None] * 255, self.fs[0], 1).astype(np.uint8))
        if not self.wide: self.mask = fade(*self.s["fade"]); self.low = fade(222, 262, 1000, 1070)      # low: the top edge of the clip lies under the words
        if self.wide: T.paste_mark(self.base, W - 60, H - 48, "r")
        else: T.paste_mark(self.base, W - 60, 1560, "r")

    def window(self, r):
        """9:16: crop the sides, with the far end of the track under the words and the arrival line above the fade."""
        if self.wide: return
        W, H = self.fs; w, h = r.c["size"]; y1 = min(h, r.c["line_y"] + .07 * h); y0 = max(0, (H * r.c["vp"][1] - 260 * y1) / (H - 260)); ww = (y1 - y0) * W / H
        x0 = float(np.clip((np.interp(r.c["line_y"], r.k.y, r.k.mid) + r.c["vp"][0]) / 2 - ww / 2, 0, w - ww)); r.win = (x0, y0, x0 + ww, y1)

    def page(self, foot, line, small=None, mask=None):
        """One screen: the picture and one line. small: a quiet label over the line."""
        p = self.base.copy(); x0, y0, _, _ = self.s["foot"]
        if foot is not None: p.paste(foot, (x0, y0), mask or self.mask)
        d = ImageDraw.Draw(p); x, y, w, size = self.s["cap"]
        if small: typo.put(d, (x, y - (62 if self.wide else 44)), small, "SemiBold", 30, fill=T.TEXT_2)
        if not self.wide and small: y += 14
        for i, l in enumerate(typo.balance(line, "Bold", size, w, 4 if self.wide else 2)): typo.put(d, (x, y + i * round(size * 1.16)), l, "Bold", size, fill=T.TEXT)
        return p, d

    def number(self, d, text, unit="seconds to the line", col=T.ACCENT, size=None):
        x, y, s = self.s["num"]
        if len(text) > 2: s = self.s["word"]
        typo.put(d, (x + (8 if len(text) > 2 else 0), y), text, "ExtraBold", size or s, fill=col); unit and typo.put(d, (x + 8, self.s["unit"]), unit, "SemiBold", 38, fill=T.TEXT)

    def true(self, d, forecast, left):
        """The forecast and the time really left at the moment it was made: both step three times a second, so the difference can be read off."""
        a, b, y1, y2 = self.s["true"]
        for x, lab, v in ((a, "Forecast", forecast), (b, "Actual time left", left)): typo.put(d, (x, y1), lab, "SemiBold", 30, fill=T.TEXT_2); typo.put(d, (x, y2), f"{v:.1f} s" if v is not None else "–", "ExtraBold", 62, fill=T.TEXT, tab=True)

    def count(self, n, a, b, lines, small, at=None):
        """A train and its number, at real speed. lines: (from this second of the clip, words). at: after the arrival, show again what stood there this many seconds before it."""
        r = Smooth(n, "r3", self.fs); self.window(r); f = lambda e: float(e["likely"]) if e else None; step = lambda t: np.floor(t * 3 + 1e-6) / 3
        for t, im in frames(r.c["path"], self.fps, a, b):
            p, d = self.page(r.picture(t, im), [s for f_, s in lines if t >= f_ - 1e-6][-1], small); left = r.T - t; e = r.number(t) or (r.number(t - .1) if 0 < left < .1 else None)      # the last tenth of a second keeps the last number
            if left <= 0:
                self.number(d, "Arrived", None, T.TEXT, self.s["word"] if self.wide or not at else 82)
                if at: q = min((k / 3 for k in r.E), key=lambda v: abs(r.T - v - at)); self.true(d, f(r.number(q)), r.T - q)
                yield p; continue
            if e: v = secs(e)[:-2]; self.number(d, v, "second to the line" if v == "1" else "seconds to the line")
            else: self.number(d, "–", "no number yet" if t < r.first() else "number lost for a moment", T.TEXT_2)
            self.true(d, f(e), r.T - max(step(t), a if step(t) < 0 else step(t))); yield p

    def how(self, n="uk218495"):
        r = Smooth(n, "r3", self.fs); self.window(r); lo = [x for x in r.win]; H, W = self.fs[1], self.fs[0]
        big = min(1080, 1920 * H / W); full = (max(0, min(850 - big * W / H / 2, 1920 - big * W / H)), 0, 0, big); full = (full[0], 0, full[0] + big * W / H, big)
        if not self.wide: full = (172, -276, 172 + 1356 * W / H, 1080)
        S = [("The whole picture, and two close-ups", 1.0, 4.0, dict(views=True, rails=False, tint=False), full), ("Find the train in the closest view", 2.4, 5.2, dict(zoom=320, rails=False, tint=False), None),
             ("Measure the gap still to go along the rails", 3.4, 6.6, {}, lo), ("How fast the gap shrinks gives the seconds", 3.0, 8.9, {}, lo)]
        hist = {}
        for k, e in r.E.items():
            b = r.B.get(k)
            if b and k / 3 < r.T and b[3] < 1076: hist[k / 3] = b
        for i, (line, a, b, kw, win) in enumerate(S):
            if win: r.win = win
            for t, im in frames(r.c["path"], self.fps, a, b):
                q = r.picture(t, im, **kw); p, d = self.page(q, line, "How it works", self.low if i == 0 and not self.wide else None); x0, y0, _, _ = self.s["foot"]
                for v in r.views if i == 0 else (): d.rectangle((v[0] + x0, v[1] + y0, v[2] + x0, v[3] + y0), outline=T.TEXT, width=5)
                if i == 3: self.graph(p, d, r, hist, t)
                else:
                    x, y0 = (1360, 560) if self.wide else (60, 1292)
                    for j, l in enumerate(("Look", "Find the train", "Measure the gap", "Count the seconds")): typo.put(d, (x, y0 + (84 if self.wide else 58) * j), f"{j + 1}  {l}", "Bold" if j == i else "SemiBold", 44 if self.wide else 40, fill=T.TEXT if j == i else T.LINK if hasattr(T, "LINK") else T.TEXT_2)
                yield p

    def graph(self, p, d, r, hist, t):
        """The gap over time, one dot a detection, down to zero at the line."""
        if not hasattr(r, "gap"):
            r.gap = {}
            for (tt, im) in frames(r.c["path"], 3, 0, r.T):
                b = hist.get(round(tt * 3) / 3)
                if b is None: continue
                M, _, _ = r.reg(im)
                if M is not None: r.gap[tt] = float(np.interp(warp(M, [[(b[0] + b[2]) / 2, b[3]]])[0][1], r.k.y, r.k.lam)) - 1
        x0, y0, x1, y1 = self.s["graph"]; a = min(r.gap); top = max(r.gap.values()); X = lambda q: x0 + (x1 - x0) * (q - a) / (r.T - a); Y = lambda g: y1 - (y1 - y0) * max(0, g) / top
        d.line((x0, y1, x1, y1), fill=T.TEXT_2, width=3); d.line((x1, y0 - 10, x1, y1), fill=F.AQUA, width=6)
        for q, g in r.gap.items():
            if q <= t + 1e-6: d.ellipse((X(q) - 8, Y(g) - 8, X(q) + 8, Y(g) + 8), fill=F.AZURE)
        typo.put(d, (x0, y1 + 42), "gap still to go, over time", "SemiBold", 28, fill=T.TEXT_2)
        e = r.number(t); left = r.T - t
        if left <= 0: self.number(d, "Arrived" if self.wide else "0", None, T.TEXT)
        else: self.number(d, secs(e)[:-2] if e else "–", None, T.ACCENT if e else T.TEXT_2)

    def none(self, n, a, b, line, always):
        r = Smooth(n, "empty", self.fs); self.window(r); x, y, _ = self.s["num"]; z = self.s["word"]
        for t, im in frames(r.c["path"], self.fps, a, b):
            assert r.number(t) is None
            p, d = self.page(r.picture(t, im, tint=not always, always=always), line, "Two more real trains")
            for i, l in enumerate(("No", "number") if self.wide else ("No number",)): typo.put(d, (x + 8, y + 100 * i), l, "ExtraBold", z, fill=T.TEXT)
            yield p

    def app(self, first=12, last=62):
        """The page itself, cropped to the picture, the number and the words beside it. 9:16 takes the page's phone layout and crops the sides of its picture."""
        P = sorted((ROOT / f"media/app/{'film_wide' if self.wide else 'film_phone'}").glob("*.png")); W, H = self.s["size"]; note = "Page filmed on a Mac with the boxes the board saved"
        for i in range(int((last - first) / 6 * self.fps)):
            im = Image.open(P[first + int(i / self.fps * 6)]).convert("RGB")
            if self.wide:
                p = T.ground((W, H), "low", seed=SEED).convert("RGB"); d = ImageDraw.Draw(p); q = np.asarray(im).copy(); q[2 * 391:, 2 * 752:] = q[2 * 391 - 1, 2 * 752:]; im = Image.fromarray(q).crop(tuple(2 * v for v in (14, 60, 1186, 478)))      # the boxes under the words are left out
                w = 1760; h = round(w * im.height / im.width); x = (W - w) // 2; p.paste(im.resize((w, h), Image.LANCZOS), (x, 215)); d.rectangle((x - 2, 213, x + w + 1, 216 + h), outline=T.LINE, width=3)
                typo.put(d, (W / 2, 136), "The app runs on a Dragonwing IQ-9075", "Bold", 64, fill=T.TEXT, anchor="ms"); typo.put(d, (W / 2, 950), note, "SemiBold", 36, fill=T.TEXT_2, anchor="ms"); T.paste_mark(p, W - 60, H - 48, "r")
            else:
                x, y, w, h = (4 * v for v in PHONE); x += .23 * w; p, d = self.page(im.crop(tuple(map(round, (x, y, x + h, y + h)))).resize(self.fs, Image.LANCZOS), "The app runs on a Dragonwing IQ-9075")
                big, words = self.lift(Image.open(ROOT / "media/app/film_wide" / P[first + int(i / self.fps * 6)].name).convert("RGB")); z = min(180 / big.height, 340 / big.width); q = big.resize((round(big.width * z), round(big.height * z)), Image.LANCZOS)
                p.paste(q, (60, 1335 - q.height // 2), q); p.paste(words, (430, 1335 - words.height // 2), words); typo.put(d, (60, 1472), note, "SemiBold", 31, fill=T.TEXT_2)
            yield p

    def lift(self, im):
        """The number and the words under it, cut out of the page (filmed at twice its size), without its ground."""
        c = np.asarray(im.crop((2 * 768, 2 * 66, 2 * 1184, 2 * 392))).astype(np.float32); a = np.clip((c.max(2) - 75) / 90, 0, 1); rows = np.flatnonzero((a > .5).sum(1) > 1); cut = np.flatnonzero(np.diff(rows) > 12); out = []
        for u, v in ((rows[0], rows[cut[0]] if len(cut) else rows[-1]), (rows[cut[0] + 1] if len(cut) else rows[0], rows[-1])):
            k = np.flatnonzero((a[u:v + 1] > .5).any(0)); box = (slice(max(0, u - 3), v + 4), slice(max(0, k[0] - 3), k[-1] + 4)); out.append(Image.fromarray(np.dstack([c[box], a[box] * 255]).astype(np.uint8), "RGBA"))
        w = out[1]
        if w.width > 500: out[1] = w.resize((500, round(w.height * 500 / w.width)), Image.LANCZOS)
        return out

    def end(self, dur=6.0):
        W, H = self.s["size"]; p = T.ground((W, H), "lap" if self.wide else "tall", seed=SEED).convert("RGB"); d = ImageDraw.Draw(p); x = 144 if self.wide else 60
        if self.wide: rows = [(178, "Train Countdown", "SemiBold", 54, T.TEXT), (400, "2 of 4", "ExtraBold", 230, T.ACCENT), (506, "new real trains: right to within 2 s,", "Bold", 60, T.TEXT), (580, "5 s before arrival", "Bold", 60, T.TEXT), (690, "The other two had no number yet", "SemiBold", 46, T.TEXT_2), (832, "An experiment, not a safety device", "Bold", 60, T.TEXT), (916, "github.com/SamuelAlexander/dragonwing-train-countdown", "SemiBold", 40, T.TEXT_2)]; hair = (624, 726); x2 = 1240
        else: rows = [(310, "Train Countdown", "SemiBold", 54, T.TEXT), (570, "2 of 4", "ExtraBold", 250, T.ACCENT), (686, "new real trains:", "Bold", 62, T.TEXT), (762, "right to within 2 s,", "Bold", 62, T.TEXT), (838, "5 s before arrival", "Bold", 62, T.TEXT), (956, "The other two had no number yet", "SemiBold", 46, T.TEXT_2), (1110, "An experiment,", "Bold", 62, T.TEXT), (1186, "not a safety device", "Bold", 62, T.TEXT), (1300, "github.com/SamuelAlexander/", "SemiBold", 42, T.TEXT_2), (1352, "dragonwing-train-countdown", "SemiBold", 42, T.TEXT_2)]; hair = (886, 1000); x2 = 940
        for y in hair: d.line((x, y, x2, y), fill=T.LINE, width=3)
        for y, l, w, z, c in rows: typo.put(d, (x - (8 if z > 200 else 0), y), l, w, z, fill=c)
        T.paste_mark(p, W - 60, H - 48 if self.wide else 1560, "r")
        for _ in range(int(dur * self.fps)): yield p

    def scenes(self):
        yield "hit", self.count("uk218495", 2.3, 11.4, [(0, "A train is coming. How soon?"), (4.9, "Seconds until it reaches the blue line"), (8.4, "5 s before arrival, the number was 0.3 s off")], "A real train it had never seen", 5)
        yield "how", self.how()
        yield "miss", self.count("gimcheon", 3.6, 12.0, [(0, "Another new train, and still no number"), (7.667, "A miss: the number came only 1.8 s ahead")], "A real train it had never seen")
        yield "next track", self.none("e341392", 17.0, 21.6, "This train is on the next track", True)
        yield "driving away", self.none("e221838", 5.0, 9.6, "This train is driving away", False)
        yield "app", self.app()
        yield "end", self.end()


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("shape", choices=SHAPES); a.add_argument("out"); a.add_argument("--fps", type=int, default=30); a.add_argument("--crf", default="18"); a.add_argument("--stills", action="store_true"); a.add_argument("--only"); a.add_argument("--jobs", type=int, default=4); a = a.parse_args()
    v = Video(a.shape, 2 if a.stills else a.fps); W, H = v.s["size"]
    if a.stills:
        P = [];
        for name, g in v.scenes():
            if a.only and name not in a.only.split(","): continue
            q = list(g); P += q[::4] + [q[-1]] if name != "end" else q[:1]
        n = 4 if v.wide else 8; w = 2400 // n; h = w * H // W; s = Image.new("RGB", (n * w, h * -(-len(P) // n)))
        for i, p in enumerate(P): s.paste(p.resize((w - 6, h - 6), Image.LANCZOS), (i % n * w, i // n * h))
        s.save(a.out, quality=88); sys.exit(print(len(P), "stills"))
    ff = os.environ.get("FFMPEG", "ffmpeg"); S = [n for n, _ in v.scenes()]; out = Path(a.out)
    if a.only:                                                                # one scene, into a file of its own
        g = dict(v.scenes())[a.only]; p = subprocess.Popen([ff, "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(a.fps), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", a.crf, "-pix_fmt", "yuv420p", "-threads", "2", a.out], stdin=subprocess.PIPE); n = 0
        for f in g: p.stdin.write(np.asarray(f.convert("RGB")).tobytes()); n += 1
        p.stdin.close(); print(f"{a.only}: {n / a.fps:.1f} s", flush=True); sys.exit(p.wait())
    from concurrent.futures import ThreadPoolExecutor
    part = lambda n: out.with_name(f"{out.stem}.{S.index(n)}.mp4"); run = lambda n: subprocess.run([sys.executable, __file__, a.shape, str(part(n)), "--fps", str(a.fps), "--crf", a.crf, "--only", n], check=True)
    with ThreadPoolExecutor(a.jobs) as ex: list(ex.map(run, S))
    txt = out.with_suffix(".txt"); txt.write_text("".join(f"file '{part(n).resolve()}'\n" for n in S))
    subprocess.run([ff, "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(txt), "-c", "copy", "-movflags", "+faststart", str(out)], check=True)
    for q in [txt, *map(part, S)]: q.unlink()
