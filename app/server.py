#!/usr/bin/env python3
"""Train Countdown, live: IMSDK detection (source.py), the frozen forecast (engine.py) and one web page for any computer on the local network. Runs inside app/start_container.sh.

    python3 app/server.py --source /dev/video0 --config mycam              a USB camera; leave --config out the first time and make one on the Setup page
    python3 app/server.py --source clips/x.mp4 --config NAME --pace        an H.264 clip at its own speed (--loop: again and again)
    python3 app/server.py --source clips/x.mp4 --config NAME --no-page --record results/app/runs/NAME      as fast as it goes, no page, boxes and forecasts saved
Then open http://<board>:8090. Nothing is drawn on the board's own monitor."""
import argparse, base64, csv, json, os, re, signal, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import cv2
import numpy as np
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent; sys.path.insert(0, str(HERE))
import rails, site_check  # noqa: E402
from engine import STILL, Engine  # noqa: E402
from common import Registrar, invert  # noqa: E402  (engine put scripts/ on the path)

STILLS = ROOT / "media/app/stills"               # git-ignored: a picture from someone's camera never goes into the repository
PAGES = {"/": ("index.html", "text/html; charset=utf-8"), "/app.js": ("app.js", "text/javascript; charset=utf-8")}


def config(name): return json.loads((ROOT / "configs" / f"{name}.json").read_text())


def own(path):
    """The container runs as root: hand new files and folders to the project's owner."""
    st = ROOT.stat(); p = Path(path).resolve()
    while p != ROOT and ROOT in p.parents:
        if p.exists() and p.stat().st_uid != st.st_uid: os.chown(p, st.st_uid, st.st_gid)
        p = p.parent


class Steady(Registrar):
    """common.Registrar on the small picture of the page branch instead of the full frame, against the still of the setup."""

    def __init__(self, ref, mask, small): self.small = small; super().__init__(ref, mask, width=small[0])

    def _small(self, f): return cv2.cvtColor(f if f.shape[1] == self.small[0] else cv2.resize(f, self.small, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)


class App:
    def __init__(self, a):
        self.a, self.name = a, a.config; self.camera = a.source.startswith("/dev/video"); self.c = config(a.config) if a.config else None; self.new = threading.Condition(); self.latest = None; self.seq = self.run_id = self.clients = 0
        self.stop, self.again = threading.Event(), threading.Event(); self.src = self.engine = None; self.error = None; self.size = None; self.stats = {}; self.site = None

    # ---- the work

    def loop(self):
        from source import Source, still
        while not self.stop.is_set():
            self.again.clear(); a = self.a
            try:
                size = tuple(map(int, a.camera_size.split("x"))); steady = None
                self.src = src = Source(a.source, self.c and self.c["vp"], a.fps, pictures=not a.no_page or a.steady, pace=a.pace, nets=self.c is not None, perf=a.perf, core=a.core, camera_size=size)
                if self.c and a.steady:
                    ref = cv2.imread(str(STILLS / f"{self.name}.png")) if self.camera else still(a.source, self.c["setup_t"])
                    if ref is None: raise RuntimeError("--steady needs the still that Setup saves: save this camera again on the Setup page")
                src.start(); self.size = src.size
                if self.c and tuple(self.c.get("size", src.size)) != tuple(src.size): raise RuntimeError(f"the setup was made on a {self.c['size'][0]}x{self.c['size'][1]} picture, this one is {src.size[0]}x{src.size[1]}")
                if self.c and a.steady: steady = Steady(ref, self.c.get("mask"), src.small)
                self.engine = eng = Engine(self.c, src.size, a.log, self.name, self.camera) if self.c else None; self.site_update(); self.run_id += 1; self.error = None
                self.work(src, eng, steady); self.error = src.error
                if eng: eng.close()
            except Exception as e: self.error = f"{type(e).__name__}: {e}"; print("ERROR", self.error, file=sys.stderr, flush=True)
            if self.src and hasattr(self.src, "pipe"): self.src.stop()
            if a.log: own(a.log)
            if self.stop.is_set() or a.no_page or a.exit_at_end: break
            self.publish(None, dict(state="none" if self.camera else "ended", people=0, trains=list(self.engine.done)[-6:][::-1] if self.engine else [], error=self.error))
            if self.again.is_set() or (a.loop and not self.error): continue
            self.again.wait(3 if self.camera else None)                                  # a camera that dropped out is tried again
        self.stop.set()

    def work(self, src, eng, steady):
        rec = self.recorder(); n = lost = 0; t_eng, t_reg, ages, t_first = [], [], [], None; begin = time.monotonic()
        while not (self.stop.is_set() or self.again.is_set()) and (r := src.read(2 if self.camera and n else 60)):
            t_first = t_first or time.monotonic(); n += 1; M = np.array(STILL); state = dict(state="setup", t=round(r["t"], 3), people=0)
            if steady:
                c0 = time.perf_counter(); M, inl, _ = steady(r["picture"]); t_reg.append(time.perf_counter() - c0)
                if M is None or inl < 25: lost += 1; self.publish(r["picture"], dict(state="unsteady", t=round(r["t"], 3), people=0, trains=list(eng.done)[-6:][::-1])); continue        # never an old number
            if eng:
                c0 = time.perf_counter(); state = eng.feed(r["t"], r["boxes"], M); t_eng.append(time.perf_counter() - c0); state["trains"] = list(eng.done)[-6:][::-1]
                if steady: state["inv"] = invert(M).round(5).tolist()
                if rec: rec(r, M)
            self.publish(r["picture"], state)
            if self.camera or self.a.pace: ages.append(src.age(r["t"]))
        end = time.monotonic(); fps = (n - 1) / max(end - (t_first or end), 1e-6) if n > 1 else 0
        self.stats = dict(clip=self.name, decoded=src.seen, frames=n, camera_frames_skipped=src.busy, registration="steady" if steady else "fixed camera", not_registered=lost, seconds=round(end - (t_first or end), 2), start_s=round((t_first or end) - begin, 2),
                          frames_per_s=round(fps, 1), model_runs_per_s=round(fps * 3, 1), python_ms_mean=round(1e3 * float(np.mean(t_eng)), 1) if t_eng else 0, python_ms_worst=round(1e3 * max(t_eng, default=0), 1),
                          register_ms_mean=round(1e3 * float(np.mean(t_reg)), 1) if t_reg else 0, delay_ms_median=round(1e3 * float(np.median(ages))) if ages else None, delay_ms_worst=round(1e3 * max(ages)) if ages else None, page="off" if self.a.no_page else f"on, {self.clients} open", error=src.error)
        print("RUN", json.dumps(self.stats), flush=True)
        if rec: rec(None, None)

    def recorder(self):
        if not self.a.record: return None
        d = Path(self.a.record); d.mkdir(parents=True, exist_ok=True); f = open(d / "boxes.csv", "w", newline=""); w = csv.writer(f); w.writerow("t view class score x1 y1 x2 y2 m00 m01 m02 m10 m11 m12".split())

        def rec(r, M):
            if r: m = [round(float(v), 5) for v in np.ravel(M)]; w.writerows([[round(r["t"], 3), b[0], b[1], round(b[2], 4), *(round(v, 2) for v in b[3:]), *m] for b in r["boxes"]] or [[round(r["t"], 3), "none"] + [""] * 6 + m]); return
            f.close(); e = self.engine.eta
            with open(d / "eta.csv", "w", newline="") as g: q = csv.DictWriter(g, e[0].keys() if e else ["t"]); q.writeheader(); q.writerows(e)
            (d / "run.json").write_text(json.dumps(self.stats, indent=1) + "\n"); [own(d / x) for x in ("boxes.csv", "eta.csv", "run.json")]
        return rec

    def publish(self, picture, state):
        if self.a.no_page: return
        jpg = None
        if picture is not None and self.clients: jpg = base64.b64encode(cv2.imencode(".jpg", picture, [cv2.IMWRITE_JPEG_QUALITY, 80])[1]).decode()
        with self.new: self.seq += 1; self.latest = dict(state=dict(state, run=self.run_id), jpg=jpg); self.new.notify_all()

    # ---- what the page asks for

    def about(self):
        c = self.c; out = dict(name=self.name, camera=self.camera, source=Path(self.a.source).name, size=self.size, run=self.run_id, error=self.error, site=self.site, configs=sorted(p.stem for p in (ROOT / "configs").glob("*.json")),
                               steady=self.a.steady, later_s=site_check.LATER_S, limit_px=site_check.LIMIT_PX)
        if c: out.update(config={k: c.get(k) for k in ("gauge_m", "line_y", "vp", "rail_left", "rail_right", "setup_t")}, synthetic=bool(c.get("synthetic")), credit=c.get("credit", ""), site_input=c.get("site", {}))
        if c and self.engine: out.update(lines=rails.rail_lines(self.engine.trk, c), zone=rails.zone(self.engine.trk, c))
        return out

    def still(self, at):
        from source import still
        if self.camera and self.src: im = self.src.ask_still()
        else: im = still(self.a.source, at)
        self.last_still = im; return cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tobytes()

    def clicked(self, d):
        c = {k: [[round(float(x), 1), round(float(y), 1)] for x, y in d.get(k) or []] for k in ("rail_left", "rail_right")}
        c.update(gauge_m=float(d.get("gauge_m") or 0), line_y=round(float(d.get("line_y") or 0), 1)); guess = rails.vanishing(c["rail_left"], c["rail_right"]) if min(len(c["rail_left"]), len(c["rail_right"])) >= 4 else None
        c["vp"] = [round(float(v), 1) for v in d["vp"]] if d.get("vp") else guess; return c

    def fit(self, d):
        c = self.clicked(d); trk = rails.check(c, self.size); return dict(vp=c["vp"], lines=rails.rail_lines(trk, c), zone=rails.zone(trk, c))

    def save(self, d):
        name = str(d.get("name", "")); f = ROOT / "configs" / f"{name}.json"
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,30}", name): raise ValueError("Give it a short name: small letters, digits, - and _.")
        if f.exists() and config(name).get("made_by") != "app": raise ValueError(f"There is a {name} already that was not made on this page. Take another name.")
        c = self.clicked(d); trk = rails.check(c, self.size)
        c = dict(file=self.a.source if self.camera else Path(self.a.source).name, source="USB camera" if self.camera else "clip", credit="", made_by="app", size=list(self.size), setup_t=0 if self.camera else float(d.get("setup_t") or 0),
                 gauge_m=c["gauge_m"], line_y=c["line_y"], vp=c["vp"], mask=rails.zone(trk, c), rail_left=c["rail_left"], rail_right=c["rail_right"])
        if f.exists() and config(name).get("site"): c["site"] = config(name)["site"]
        f.write_text(json.dumps(c, indent=1) + "\n"); own(f)
        if self.camera and getattr(self, "last_still", None) is not None: STILLS.mkdir(parents=True, exist_ok=True); cv2.imwrite(str(STILLS / f"{name}.png"), self.last_still); own(STILLS / f"{name}.png")
        self.c, self.name = c, name; self.again.set(); return dict(saved=f"configs/{name}.json")

    def site_update(self):
        s = (self.c or {}).get("site"); self.site = None
        if s: self.site = site_check.site(self.c, self.size, s["speed_kmh"], s.get("need_s"), s.get("hfov"), s.get("known"))

    def site_save(self, d):
        """The lens angle goes under `site`, never into hfov_deg: that would change the forecast on bends, which was tested without it."""
        if not self.c: raise ValueError("Mark the rails first.")
        if not self.size: raise ValueError("No picture yet. Try again in a moment.")
        num = lambda k: float(d[k]) if d.get(k) not in (None, "") else None; known = [num("known_row"), num("known_m")]; s = dict(speed_kmh=num("speed_kmh"), need_s=num("need_s"))
        if None not in known: s["known"] = known
        else: s["hfov"] = num("hfov")
        site_check.site(self.c, self.size, s["speed_kmh"], s["need_s"], s.get("hfov"), s.get("known")); self.c["site"] = s; self.site_update()
        if self.c.get("made_by") == "app": f = ROOT / "configs" / f"{self.name}.json"; f.write_text(json.dumps(self.c, indent=1) + "\n"); own(f)
        return self.site


def handler(app):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        def log_message(self, *_): pass

        def send(self, body, kind="application/json", code=200):
            if not isinstance(body, bytes): body = json.dumps(body).encode()
            self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)

        def do_GET(self):
            u = urlparse(self.path); q = parse_qs(u.query)
            try:
                if u.path in PAGES: f, kind = PAGES[u.path]; return self.send((HERE / "page" / f).read_bytes(), kind)
                if m := re.fullmatch(r"/fonts/(Montserrat-\w+\.ttf|OFL\.txt)", u.path): return self.send((HERE / "fonts" / m[1]).read_bytes(), "font/ttf" if m[1].endswith("ttf") else "text/plain")
                if u.path == "/api/about": return self.send(app.about())
                if u.path == "/api/state": return self.send((app.latest or {}).get("state", {}))
                if u.path == "/api/still": return self.send(app.still(float(q.get("t", ["0"])[0])), "image/jpeg")
                if u.path == "/events": return self.events()
                self.send(dict(error="not found"), code=404)
            except (BrokenPipeError, ConnectionResetError): self.close_connection = True
            except Exception as e: self.send(dict(error=str(e)), code=500)

        def do_POST(self):
            try:
                if "application/json" not in self.headers.get("Content-Type", ""): return self.send(dict(error="JSON only"), code=415)
                n = int(self.headers.get("Content-Length", 0)); d = json.loads(self.rfile.read(min(n, 1 << 20))); f = {"/api/fit": app.fit, "/api/save": app.save, "/api/site": app.site_save}.get(self.path)
                self.send(f(d) if f else dict(error="not found"), code=200 if f else 404)
            except (ValueError, KeyError, TypeError) as e: self.send(dict(error=str(e)), code=400)
            except Exception as e: self.send(dict(error=f"{type(e).__name__}: {e}"), code=500)

        def events(self):
            """Every frame as one message, picture and state together, so the box always lies on its own frame. A slow reader skips frames."""
            self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Cache-Control", "no-store"); self.send_header("Connection", "close"); self.end_headers(); self.close_connection = True; seen = -1
            with app.new: app.clients += 1
            try:
                while not app.stop.is_set():
                    with app.new:
                        if app.seq == seen: app.new.wait(1)
                        fresh, seen = app.seq != seen, app.seq; m = app.latest
                    self.wfile.write(b"data: " + json.dumps(m).encode() + b"\n\n" if fresh and m else b": still here\n\n"); self.wfile.flush()
            finally:
                with app.new: app.clients -= 1
    return H


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("--source", required=True); p.add_argument("--config"); p.add_argument("--fps", type=float, help="frames analyzed a second, a multiple of 3 (default 15, with --steady 6); the forecast always takes 3")
    p.add_argument("--pace", action="store_true", help="play a clip at its own speed"); p.add_argument("--loop", action="store_true"); p.add_argument("--steady", action="store_true", help="undo camera shake (a mast that sways): registers every analyzed frame to the setup still")
    p.add_argument("--no-page", action="store_true"); p.add_argument("--port", type=int, default=8090); p.add_argument("--record"); p.add_argument("--log", default=str(ROOT / "log/trains.csv")); p.add_argument("--camera-size", default="1920x1080", help="as the camera names its MJPG sizes; the MX Brio does not start at 1280x720"); p.add_argument("--perf", type=int, default=1); p.add_argument("--core", type=int, default=0)
    p.add_argument("--wait-page", action="store_true", help="start only when a page is open"); p.add_argument("--exit-at-end", action="store_true", help="stop when the clip ends"); a = p.parse_args()
    a.fps = a.fps or (6 if a.steady else 15)
    if a.fps % 3: p.error("--fps must be a multiple of 3")
    if a.no_page and not a.config: p.error("--no-page needs --config")
    app = App(a); [signal.signal(s, lambda *_: (app.stop.set(), app.again.set())) for s in (signal.SIGINT, signal.SIGTERM)]; web = None
    if not a.no_page: web = ThreadingHTTPServer(("0.0.0.0", a.port), handler(app)); web.daemon_threads = True; threading.Thread(target=web.serve_forever, daemon=True).start(); print(f"page: http://{os.uname().nodename}:{a.port} (use the board's name or address)", flush=True)
    while a.wait_page and not app.clients and not app.stop.is_set(): time.sleep(.1)
    t = threading.Thread(target=app.loop); t.start()
    while t.is_alive(): t.join(.5)
    sys.exit(bool(app.error))


if __name__ == "__main__":
    main()
