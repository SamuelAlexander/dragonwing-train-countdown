"""Look candidates as stills, from a real run: the box, the line and the number all come from the saved results.
looks.py CLIP T [--model float] -> media/looks/{track,panel,sky}.png"""
import argparse, csv, os, sys
from common import *
sys.path.insert(0, os.path.expanduser("~/Projects/studio/brand"))
from PIL import Image, ImageDraw
import fine as F, tokens as T, typo as Y
from eta import Track
from replay import pick

def painted(img, trk, Minv, text, box, near_lam=0.80, far_lam=1.75, half=1.55, col=(255, 255, 255), alpha=0.92):
    """Lay the number flat on the track bed, between two depths, in the ground's own perspective; the train covers it."""
    c = np.zeros((900, 1000, 4), np.uint8); im = Image.fromarray(c); d = ImageDraw.Draw(im)
    f = Y.font("ExtraBold", 1000); b = d.textbbox((0, 0), text, font=f); g = Image.new("L", (b[2] - b[0], b[3] - b[1])); ImageDraw.Draw(g).text((-b[0], -b[1]), text, font=f, fill=255)
    a = np.array(g); h, w = a.shape; aspect = w / h
    lam = lambda l: (float(trk.y_at(l)),)
    q = []
    for l, s in ((far_lam, -1), (far_lam, 1), (near_lam, 1), (near_lam, -1)):
        y = np.interp(l, trk.lam[::-1], trk.y[::-1]); m = np.interp(y, trk.y, trk.mid); gg = np.interp(y, trk.y, trk.g)
        q.append([m + s * half * gg * min(1.0, aspect / 0.75) , y])
    q = warp(Minv, q).astype(np.float32); H, W = img.shape[:2]
    P = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), q)
    m = cv2.warpPerspective(a, P, (W, H), flags=cv2.INTER_AREA).astype(np.float32) / 255 * alpha
    if box is not None: x1, y1, x2, y2 = (int(v) for v in box); m[max(0, y1):y2, max(0, x1):x2] = 0
    # like paint: the ballast's own light and shade stays in it
    lum = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 1.2) / 255
    paint = np.array(col[::-1], np.float32) * (0.80 + 0.35 * lum[..., None]).clip(0, 1)
    return (img * (1 - m[..., None]) + paint * m[..., None]).astype(np.uint8)

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("clip"); a.add_argument("t", type=float); a.add_argument("--model", default="float"); a = a.parse_args()
    c = load_config(a.clip); trk = Track(c)
    rows = {}
    for r in csv.DictReader(open(ROOT / f"results/detect/{a.clip}.{a.model}.csv")): rows.setdefault(float(r["t"]), []).append(r)
    t = min(rows, key=lambda v: abs(v - a.t)); M, view, s, b = pick(rows[t], c, 0.4); Mi = invert(M)
    e = min(csv.DictReader(open(ROOT / f"results/eta/{a.clip}.{a.model}.csv")), key=lambda r: abs(float(r["t"]) - t)); n = str(round(float(e["likely"])))
    im = next(iter(frames(c["path"], 10, t, t + 0.3)))[1].copy(); H, W = im.shape[:2]
    y = c["line_y"]; m, g = np.interp(y, trk.y, trk.mid), np.interp(y, trk.y, trk.g); L = warp(Mi, [[m - 1.7 * g, y], [m + 1.7 * g, y]])
    rgb = lambda v: Image.fromarray(v[..., ::-1].copy()); out = ROOT / "media/looks"; bx = [b[0], b[1], b[2] - b[0], b[3] - b[1]]
    # 1: the number painted on the track
    o = F.Overlay(rgb(painted(im, trk, Mi, n, b))); o.box(bx); o.count_line(*[tuple(p) for p in L]); o.headline([(n, "ExtraBold", F.INK), ("seconds to the line", "SemiBold", F.INK)] if 0 else [("Train arrives in", "SemiBold", T.TEXT), (f"{n} s", "ExtraBold", T.TEXT)])
    v = o.render(); T.paste_bug(v); v.save(out / "track.png")
    # 2: a panel beside the footage, with a close-up of the speck
    P = round(W * 0.34); v = Image.new("RGB", (W, H)); crop = F.Overlay(rgb(im)); crop.box(bx); crop.count_line(*[tuple(p) for p in L]); f = crop.render()
    cx = int(np.clip((b[0] + L[1][0]) / 2 - (W - P) / 2, 0, P)); v.paste(f.crop((cx, 0, cx + W - P, H)), (P, 0)); v.paste(T.ground((P, H), "panel", seed=31), (0, 0)); d = ImageDraw.Draw(v)
    Y.put(d, (64, 120), "Train arrives in", "SemiBold", 52, fill=T.TEXT); Y.put(d, (52, 500), n, "ExtraBold", 440, fill=T.ACCENT); Y.put(d, (64, 590), "seconds", "SemiBold", 52, fill=T.TEXT)
    k = max(bx[2], bx[3]) * 0.75; mx, my = b[0] + bx[2] / 2, b[1] + bx[3] / 2; z = rgb(im).crop((int(mx - k), int(my - k * .62), int(mx + k), int(my + k * .62))).resize((P - 128, int((P - 128) * .62)), 3); v.paste(z, (64, 650))
    T.paste_mark(v, 64, H - 40, side="l"); v.save(out / "panel.png")
    # 3: the number large in the scene, joined to the train by a line
    o = F.Overlay(rgb(im)); o.box(bx); o.count_line(*[tuple(p) for p in L]); v = o.render(); d = ImageDraw.Draw(v, "RGBA"); X, Yb = int(W * .60), int(H * .56)
    sh = Image.new("RGBA", v.size); q = ImageDraw.Draw(sh); Y.put(q, (X, Yb), n, "ExtraBold", 520, fill=(13, 23, 21, 170)); from PIL import ImageFilter; v.paste(sh.filter(ImageFilter.GaussianBlur(22)), (0, 0), sh.filter(ImageFilter.GaussianBlur(22)))
    d = ImageDraw.Draw(v); Y.put(d, (X, Yb), n, "ExtraBold", 520, fill=T.TEXT); w = Y.width(n, "ExtraBold", 520); Y.put(d, (X + 8, Yb + 70), "seconds to the line", "Bold", 48, fill=T.TEXT); T.paste_bug(v); v.save(out / "sky.png")
    print(f"t {t} true {float(e['true']):.2f} likely {e['likely']} shown {n}")
