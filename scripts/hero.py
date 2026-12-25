"""The hero video, "On the track": the forecast painted flat on the rails. hero.py stills OUT.jpg T... | hero.py video OUT.mp4 [T0 T1]
HERO_SHAPE=4x3 (default), 4x5 or 9x16 picks the layout: same frames, numbers, words and times, only the framing and the place of the words change.
Every number is the app's own: the frozen forecast in results/r2/eta/cn_video.w8a8.csv (int8, the board's version), through one display rule (a clock pulled gently towards
the median of the last four forecasts, see countdown()). Drawn by hand, not by the detector: the box shows the train's front only (the detector's box covers the whole train, back to the
horizon), and from 34.9 s the front's position is read from the picture, because the detector's close crop cuts the train off there."""
import csv, os, subprocess, sys
from common import *
sys.path.insert(0, os.path.join(os.environ.get("STUDIO", os.path.expanduser("~/Projects/studio")), "brand"))
from PIL import Image, ImageDraw
import fine as F, tokens as T, typo as Y
from eta import Track

CLIP, FPS = "cn_video", 30
# full, close: left, top, width of the window in the steadied picture; end: where the window drifts after zero, to keep the train in view; num: far and near row of the painted number;
# text: left, baseline and size of the words, wrap: their widest line; unit: the label beside the line. 9x16 keeps words, line and number out of the 220 px (top), 440 px (bottom),
# 60 px (left) and 140 px (right) that the apps cover, so its number is less deep.
SHAPES = {"4x3": dict(size=(1440, 1080), full=(345, 72, 1340), close=(775, 145, 400), end=None, num=(722, 1046), text=(44, 118, 52), wrap=9999, unit=["seconds to here"], lift=0),
          "4x5": dict(size=(1080, 1350), full=(735, 72, 804), close=(836, 130, 290), end=(800, 72, 804), num=(722, 1046), text=(44, 118, 52), wrap=940, unit=["seconds to here"], lift=0),
          "9x16": dict(size=(1080, 1920), full=(905, 72, 565), close=(850, 130, 270), end=(960, 72, 565), num=(708, 845), text=(60, 282, 48), wrap=828, unit=["seconds", "to here"], lift=0.23)}
SH = SHAPES[os.environ.get("HERO_SHAPE", "4x3")]; W, H = SH["size"]
T0, T1 = 24.2, 37.5
FULL, CLOSE = SH["full"], SH["close"]
ZOOM, LINE, GAP = 24.9, 26.1, 29.0                                          # the picture opens up, the line is drawn, the distance to go is shaded
LINES = [(24.2, 26.1, "The computer spots a far train"), (26.6, 29.0, "Seconds until it reaches this line"),
         (29.0, 31.3, "It measures this gap on the rails"), (31.3, 33.5, "How fast it shrinks gives the seconds"), (35.8, 38.0, "@off")]
c = load_config(CLIP); trk = Track(c); ARR = c["arrival_t"]; LY = c["line_y"]
z = np.load(ROOT / f"results/steady/{CLIP}.npz")
PULL = 0.15
ease = lambda x: float(np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1)))

# ---- the two rails as straight lines near the camera, so the ground can be drawn below the last click
rail = [np.polyfit(*np.array([p for p in c[k] if p[1] >= 340], float).T[::-1], 1) for k in ("rail_left", "rail_right")]
gauge = lambda y: np.polyval(rail[1], y) - np.polyval(rail[0], y)
mid = lambda y: (np.polyval(rail[1], y) + np.polyval(rail[0], y)) / 2


def motion():
    M = z["raw"].copy(); n = len(M); m = np.array([np.nanmedian(M[max(0, i - 3):i + 4], 0) for i in range(n)]); k = np.hanning(21)[1:-1]; k /= k.sum()
    return np.apply_along_axis(lambda q: np.convolve(np.pad(q, 9, "edge"), k, "valid"), 0, m)


def front():
    """Row of the train's front over time: the trail's lower edge up to 34.7 s, then read by eye on the arrival strip (plow's lower edge)."""
    G = list(csv.DictReader(open(ROOT / f"results/r2/eta/{CLIP}.w8a8.trails.csv"))); own = G[-1]["trail"]      # the arriving train's trail, checked by eye
    P = [(float(g["t"]), float(g["bottom"]), float(g["score"])) for g in G if g["trail"] == own and g["bottom"] and float(g["t"]) < 34.8]
    hand = np.array([(34.9, 613), (35.2, 654), (35.5, 702), (35.7, 736), (35.9, 778), (36.1, 818), (36.3, 875), (36.5, 945), (36.7, 1024), (36.9, 1117)], float)
    t, y = np.array([p[:2] for p in P]).T; y0 = -(rail[1][1] - rail[0][1]) / (rail[1][0] - rail[0][0])                 # y0: the row where the rails meet
    far, near = np.polyfit(t - 30, 1 / (y - y0), 5, w=y - y0), np.polyfit(hand[:, 0] - 36, 1 / (hand[:, 1] - y0), 3, w=hand[:, 1] - y0)
    mix = lambda s: ease((s - 34.5) / 0.6)
    return (lambda s: y0 + 1 / max((1 - mix(s)) * np.polyval(far, min(s, 35.2) - 30) + mix(s) * np.polyval(near, s - 36), 1 / 1500)), [(p[0], p[2]) for p in P]


def countdown():
    """The number on the ground: a clock that starts with the second forecast, at the median of the last four, and is pulled towards it, running at most PULL faster or
    slower than real time, so the ticks stay even. Rounded up, never counting up. It only ever uses forecasts already made."""
    E = [(float(e["t"]), float(e["t"]) + float(e["likely"])) for e in csv.DictReader(open(ROOT / f"results/r2/eta/{CLIP}.w8a8.csv")) if e["shown"] == "1"]
    out, low, d = {}, 99, None
    for i in range(int(T0 * FPS), int(T1 * FPS) + 1):
        t = i / FPS; A = [a for s, a in E if s <= t + 1e-6][-4:]
        if len(A) < 2: continue
        aim = np.median(A) - t                                                # what the forecasts say now
        d = aim if d is None else d - (1 + np.clip((d - aim) / 1.0, -PULL, PULL)) / FPS
        low = min(low, max(0, int(np.ceil(d)))); out[i] = low
    v0 = next(iter(out.values()))                                             # a first number that would flash for under half a second is skipped
    if sum(v == v0 for v in out.values()) < FPS / 2: out = {i: v for i, v in out.items() if v != v0}
    return out, E


MO, (NOSE, SCORES), (COUNT, EV) = motion(), front(), countdown()
OFF = np.ceil(max(abs(a - ARR) for t, a in EV) * 10 - 1e-6) / 10             # the worst error of all forecasts shown, rounded up


def paint(img, to, text, y_far=SH["num"][0], y_near=SH["num"][1], alpha=0.93):
    """The number flat on the ground, in the ground's own perspective, with the ballast's light and shade kept in it."""
    f = Y.font("ExtraBold", 900); b = ImageDraw.Draw(Image.new("L", (9, 9))).textbbox((0, 0), text, font=f)
    g = Image.new("L", (b[2] - b[0], b[3] - b[1])); ImageDraw.Draw(g).text((-b[0], -b[1]), text, font=f, fill=255); a = np.array(g); h, w = a.shape
    half = 1.22 * max(0.62, min(1.55, w / h / 0.74)); q = to([[mid(y) + s * half * gauge(y), y] for y, s in ((y_far, -1), (y_far, 1), (y_near, 1), (y_near, -1))])
    m = cv2.warpPerspective(a, cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32(q)), (W, H), flags=cv2.INTER_AREA) / 255.0 * alpha
    lum = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.0) / 255
    return m, np.array([255, 255, 252], np.float32) * (0.78 + 0.45 * lum[..., None]).clip(0, 1)


def frame(im, t):
    i = int(np.argmin(np.abs(z["t"] - t))); k = ease((t - ZOOM) / 1.7)
    x0, y0, w = (np.exp(np.log(CLOSE[2]) + k * np.log(FULL[2] / CLOSE[2])) if j == 2 else 0 for j in range(3)); r = (w - CLOSE[2]) / (FULL[2] - CLOSE[2])
    x0, y0 = (CLOSE[j] + r * (FULL[j] - CLOSE[j]) for j in (0, 1))
    if SH["end"]: e = ease((t - ARR + 0.1) / 1.2); x0, y0, w = ((1 - e) * a + e * b for a, b in zip((x0, y0, w), SH["end"]))
    s = W / w; A = np.array([[s, 0, -x0 * s], [0, s, -y0 * s]])
    to = lambda p: (np.asarray(p, float) - [x0, y0]) * s
    M = np.vstack([MO[i], [0, 0, 1]]); B = A @ M
    img = cv2.warpAffine(im, B, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)[..., ::-1].copy(); n = int(round(t * FPS))
    yn = NOSE(t); g = gauge(yn); L, R = mid(yn) - 1.12 * g, mid(yn) + 1.10 * g; top = yn - 3.45 * g; out = img.astype(np.float32)
    train = np.zeros((H, W), np.uint8); vy = yn - 0.999 * (yn - 230)
    cv2.fillPoly(train, [np.int32(to([[L, yn - .25 * g], [L + .1 * g, yn], [R - .1 * g, yn], [R, yn - .25 * g], [R, top], [L, top], [mid(300) - gauge(300) * 1.2, 200], [mid(300) - gauge(300) * 1.2, 300]]) * 16)], 255, cv2.LINE_AA, 4)
    train = cv2.GaussianBlur(train, (0, 0), 1.2)[..., None] / 255.0
    a = ease((t - GAP) / 0.4) if t < ARR else 0                              # the distance still to go, between the rails
    if yn < LY - 2 and a > 0:
        ys = np.linspace(yn, LY, 40); q = to([[np.polyval(rail[0], y) if y > 340 else mid(y) - gauge(y) / 2, y] for y in ys] + [[np.polyval(rail[1], y), y] for y in ys[::-1]])
        m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [np.int32(q * 16)], 255, cv2.LINE_AA, 4); m = m[..., None] / 255.0 * 0.50 * a * (1 - train); out = out * (1 - m) + np.array(F.ZONE, np.float32) * m
    if n in COUNT:
        born = min(COUNT) / FPS; m, col = paint(img, to, str(COUNT[n])); m = m[..., None] * ease((t - born) / 0.35) * (1 - train); out = out * (1 - m) + col * m
    if yn >= LY:                                                              # the train stands on the line and hides it
        q = to([[mid(LY) - 1.75 * gauge(LY), LY], [mid(LY) + 1.75 * gauge(LY), LY]]); m = np.zeros((H, W), np.uint8); cv2.line(m, *[tuple(int(v * 16) for v in p) for p in q], 255, 6, cv2.LINE_AA, 4)
        m = m[..., None] / 255.0 * (1 - train) * (1 - ease((t - ARR - 0.3) / 0.5)); out = out * (1 - m) + np.array(F.ZONE, np.float32) * m
    o = F.Overlay(Image.fromarray(out.clip(0, 255).astype(np.uint8)))
    if t >= LINE and yn < LY:
        e = 1.75 * gauge(LY) * ease((t - LINE) / 0.5); p = to([[mid(LY) - e, LY], [mid(LY) + e, LY]])
        o.count_line(tuple(p[0]), tuple(p[1]))
    seen = [q for q in SCORES if q[0] <= t + 1e-6 and t - q[0] < 1.4]
    if seen and t < ARR + 0.25:
        p = to([[L, top], [R, yn]]); o.box([p[0][0], p[0][1], p[1][0] - p[0][0], p[1][1] - p[0][1]])
    v = o.render().convert("RGB"); d = ImageDraw.Draw(v, "RGBA")
    if seen and t < LINE: tag(d, p[0][0], p[0][1] - 6, "Train", 34)
    if n in COUNT and yn < LY + 2:                              # the unit, beside the line
        q = to([[mid(LY) + 1.75 * gauge(LY), LY]])[0]; u = SH["unit"]
        for j, w_ in enumerate(u): tag(d, q[0] + 22, q[1] + 23 + 44 * (j - (len(u) - 1) / 2), w_, 34)
    for a_, b_, s_ in LINES:
        if a_ <= t < b_: text(d, f"Never off by more than {OFF:.1f} s on this clip" if s_ == "@off" else s_)
    if not os.environ.get("HERO_NOMARK"): T.paste_bug(v, lift=SH["lift"], alpha=.35 if SH["lift"] else .7, colour="auto" if SH["lift"] else "white", corner="br" if SH["lift"] else "bl")
    return v


def text(d, s):
    x, y, size = SH["text"]; wide = lambda r: Y.width(r, "Bold", size); q = s.split(); rows = [s]; step = round(size * 1.19)
    if wide(s) > SH["wrap"]: rows = min(([" ".join(q[:i]), " ".join(q[i:])] for i in range(1, len(q))), key=lambda r: max(map(wide, r)))      # two lines of about the same length
    d.rectangle((x, y - 66 + (52 - size), x + max(map(wide, rows)) + 52, y + 26 + step * (len(rows) - 1)), fill=(13, 23, 21, 235))
    for i, r in enumerate(rows): Y.put(d, (x + 26, y + step * i), r, "Bold", size, fill=T.TEXT)


def tag(d, x, y, s, size):
    w = Y.width(s, "SemiBold", size); d.rectangle((x - 3, y - 46, x + w + 25, y), fill=(13, 23, 21, 235)); Y.put(d, (x + 11, y - 11), s, "SemiBold", size, fill=T.TEXT)


if __name__ == "__main__":
    if sys.argv[1] == "stills":
        S = [frame(setup_frame(dict(path=c["path"], setup_t=float(t))), float(t)) for t in sys.argv[3:]]
        if len(S) == 1: S[0].save(sys.argv[2])
        else:
            n = 3 if W > H else 6; a = 2160 // n; b = a * H // W; q = [v.resize((a, b), 1) for v in S]; k = Image.new("RGB", (n * a, b * -(-len(q) // n)))
            for j, v in enumerate(q): k.paste(v, (j % n * a, j // n * b))
            k.save(sys.argv[2], quality=90)
    elif sys.argv[1] == "video":
        t0, t1 = (float(v) for v in sys.argv[3:5]) if len(sys.argv) > 4 else (T0, T1); n0 = round(t0 * FPS)
        p = subprocess.Popen([os.environ.get("FFMPEG", "ffmpeg"), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                              "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-pix_fmt", "yuv420p", "-threads", "2", sys.argv[2]], stdin=subprocess.PIPE)
        for t, im in frames(c["path"], FPS, n0 / FPS, t1): p.stdin.write(frame(im, t).tobytes())
        p.stdin.close(); sys.exit(p.wait())
    elif sys.argv[1] == "log":                                                # what the number said against the real arrival
        last = None
        for n, v in COUNT.items():
            if v != last: print(f"{n / FPS:6.2f} s  number {v:2d}  really {ARR - n / FPS:5.2f} s to go"); last = v
        print(f"zero comes {min(n for n, v in COUNT.items() if v == 0) / FPS - ARR:+.2f} s after the real arrival; worst forecast shown {max(abs(a - ARR) for t, a in EV):.2f} s off")
