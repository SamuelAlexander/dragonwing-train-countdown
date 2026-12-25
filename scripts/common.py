"""Shared pieces: read a clip at a chosen rate, register frames to the setup frame, run YOLOX."""
import json, os, subprocess
from pathlib import Path
import cv2, numpy as np

ROOT = Path(__file__).resolve().parent.parent
CLIPS = Path(os.environ.get("TRAIN_CLIPS", Path.home() / "Datasets/train-countdown/clips"))
TRAIN = 6  # COCO class index in the 80-class list


def load_config(name):
    c = json.loads((ROOT / "configs" / f"{name}.json").read_text())
    c["name"], c["path"] = name, str(CLIPS / c["file"]); c["size"] = probe(c["path"])
    return c


def probe(path):
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height", "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return tuple(int(v) for v in o.stdout.strip().split(",")[:2])


def frames(path, fps, start=0.0, end=None):
    """Yield (time in the clip, BGR frame). round=up gives the newest frame at or before each time, as a live camera would;
    the filter's usual round=near hands over a frame up to half a period LATER than its label (found 24 Dec 2026)."""
    w, h = probe(path)
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", str(start), "-i", path]
    if end is not None:
        cmd += ["-t", str(end - start)]
    cmd += ["-vf", f"fps={fps}:round=up", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    i = 0
    while True:
        b = p.stdout.read(w * h * 3)
        if len(b) < w * h * 3:
            break
        yield start + i / fps, np.frombuffer(b, np.uint8).reshape(h, w, 3)
        i += 1
    p.wait()


def setup_frame(c):
    """The exact decoded frame at setup_t, the one the rails are clicked on. Not frames(): its fps filter rounds to a
    frame up to half a period later, and on a hand-held clip that moved the rails 12 px (found 24 Dec 2026)."""
    w, h = probe(c["path"])
    b = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", str(c["setup_t"]), "-i", c["path"], "-frames:v", "1",
                        "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(b, np.uint8).reshape(h, w, 3)


class Registrar:
    """Maps the current frame to the setup frame, so clicked points stay valid when the camera drifts."""

    def __init__(self, ref, mask_poly=None, width=960):
        self.s = width / ref.shape[1]
        self.orb = cv2.ORB_create(2500, fastThreshold=10)
        g = self._small(ref)
        m = np.full(g.shape, 255, np.uint8)
        if mask_poly is not None:  # the track, where the train will be
            cv2.fillPoly(m, [np.int32(np.array(mask_poly) * self.s)], 0)
        self.k, self.d = self.orb.detectAndCompute(g, m)
        self.bf = cv2.BFMatcher(cv2.NORM_HAMMING)

    def _small(self, f):
        return cv2.cvtColor(cv2.resize(f, None, fx=self.s, fy=self.s, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)

    def __call__(self, frame):
        """Return (2x3 similarity frame->setup in full pixels, inliers, median residual px)."""
        k, d = self.orb.detectAndCompute(self._small(frame), None)
        good = [m for m, n in (p for p in self.bf.knnMatch(d, self.d, k=2) if len(p) == 2) if m.distance < 0.75 * n.distance]
        if len(good) < 12:
            return None, len(good), np.inf
        a = np.float32([k[m.queryIdx].pt for m in good]) / self.s
        b = np.float32([self.k[m.trainIdx].pt for m in good]) / self.s
        M, inl = cv2.estimateAffinePartial2D(a, b, method=cv2.RANSAC, ransacReprojThreshold=3.0, maxIters=3000)
        if M is None:
            return None, 0, np.inf
        i = inl.ravel() > 0
        r = np.linalg.norm(a[i] @ M[:, :2].T + M[:, 2] - b[i], axis=1)
        return M, int(i.sum()), float(np.median(r))


def warp(M, pts):
    return np.asarray(pts, float) @ M[:, :2].T + M[:, 2]


def invert(M):
    return cv2.invertAffineTransform(M)


class Yolox:
    """AI Hub's YOLOX export (boxes, scores, class_idx). The same file runs on the CPU or, on the board, on the NPU."""

    def __init__(self, path, threads=4, npu=False, cache=ROOT / ".qnn-cache"):
        from ai_edge_litert.interpreter import Interpreter, load_delegate
        d = []
        if npu:
            os.makedirs(cache, exist_ok=True); st = os.stat(path)      # the graph cache is ignored without a word if the folder is missing
            d = [load_delegate("libQnnTFLiteDelegate.so", options={"backend_type": "htp", "htp_performance_mode": "1", "cache_dir": str(cache),
                 "model_token": f"{Path(path).parent.name}-{st.st_size}-{int(st.st_mtime)}"})]
        self.i = Interpreter(str(path), num_threads=threads, experimental_delegates=d)
        self.i.allocate_tensors()
        self.inp = self.i.get_input_details()[0]
        self.out = {o["name"]: o for o in self.i.get_output_details()}
        self.quant = self.inp["dtype"] == np.uint8

    def _get(self, n):
        o = self.out[n]
        v = self.i.get_tensor(o["index"])[0]
        s, z = o["quantization"]
        return (v.astype(np.float32) - z) * s if s and n != "class_idx" else v

    def __call__(self, bgr, floor=0.05, cls=TRAIN):
        """Boxes [x1 y1 x2 y2 score] in the pixels of the picture given."""
        h, w = bgr.shape[:2]
        r = min(640 / w, 640 / h)
        im = cv2.resize(bgr, (round(w * r), round(h * r)), interpolation=cv2.INTER_AREA if r < 1 else cv2.INTER_LINEAR)
        pad = np.full((640, 640, 3), 114, np.uint8)
        pad[: im.shape[0], : im.shape[1]] = im
        x = pad[..., ::-1][None]
        self.i.set_tensor(self.inp["index"], x if self.quant else x.astype(np.float32) / 255)
        self.i.invoke()
        b, s, c = self._get("boxes"), self._get("scores"), self._get("class_idx")
        k = (s >= floor) & (c == cls)
        b, s = b[k] / r, s[k]
        if not len(b):
            return np.zeros((0, 5))
        wh = np.c_[b[:, :2], b[:, 2:] - b[:, :2]]
        n = np.array(cv2.dnn.NMSBoxes(wh.tolist(), s.tolist(), floor, 0.5)).ravel()
        return np.c_[b[n], s[n]]
