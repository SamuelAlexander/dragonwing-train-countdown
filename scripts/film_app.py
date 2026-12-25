"""The app's own page without the board, to film it: film_app.py CONFIG [server options]. app/server.py runs as it is; only the camera is replaced:
the clip's frames, and the boxes the board found in the saved run (results/app/runs/CONFIG/boxes.csv). It waits for a GET to port 8091 before each frame.
Run it in a copy of the project: the Setup page writes to configs/. scripts/film_app.mjs does the filming."""
import csv, os, subprocess, sys, threading, types
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import cv2
R = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R / "app"), str(R / "scripts")]
import common
name = sys.argv[1]; c = common.load_config(name); go = threading.Semaphore(0); B = {}
film = R / f"results/app/film/{name}/boxes.csv"                       # a run made for filming, at more frames a second
for r in csv.DictReader(open(film if film.exists() else R / f"results/app/runs/{name}/boxes.csv")):
    b = B.setdefault(float(r["t"]), [])
    if r["view"] != "none": b.append((r["view"], r["class"], float(r["score"]), *(float(r[k]) for k in ("x1", "y1", "x2", "y2"))))
T = sorted(B); FPS = round((len(T) - 1) / T[-1])                      # as the run was saved


class Go(BaseHTTPRequestHandler):
    def do_GET(self): go.release(); self.send_response(204); self.end_headers()
    def log_message(self, *_): pass


class Source:
    def __init__(self, source, vp, fps, **_):
        self.w, self.h = common.probe(c["path"]); self.size = (self.w, self.h); s = 960 / max(self.w, self.h, 960); self.small = (round(self.w * s / 2) * 2, round(self.h * s / 2) * 2)
        self.nets, self.seen, self.busy, self.error, self.pipe = vp is not None, 0, 0, None, None
    def start(self): self.it = common.frames(c["path"], FPS); return self
    def read(self, timeout=30):
        if not self.nets: threading.Event().wait(.2); return None
        go.acquire(); q = next(self.it, None)
        if q is None: return None
        self.seen += 1; t = min(B, key=lambda k: abs(k - q[0])); return dict(t=round(q[0], 6), boxes=B[t] if abs(t - q[0]) < .02 else [], picture=cv2.resize(q[1], self.small, interpolation=cv2.INTER_AREA))
    def age(self, t): return 0.0
    def stop(self): pass


sys.modules["source"] = types.SimpleNamespace(Source=Source, still=lambda s, at=0.0: common.setup_frame(dict(c, setup_t=at)))
threading.Thread(target=HTTPServer(("127.0.0.1", 8091), Go).serve_forever, daemon=True).start()
import server
sys.argv = ["server.py", "--source", c["file"], "--log", "", *sys.argv[2:]]; server.main()
