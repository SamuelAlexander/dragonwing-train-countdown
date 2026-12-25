"""The camera or a clip, through IMSDK on the IQ-9075: three views of every analyzed frame on the NPU, boxes out. Runs inside app/start_container.sh.

    file or USB camera -> NV12 -> gate (picks the frames) -> tee -> full frame, scaled down in two steps, gray border -+-> YOLOX (NPU) -> qtimlpostprocess -> boxes
                                                              |--> 640 px crop round the vanishing point -------------+
                                                              |--> 320 px crop, enlarged twice -----------------------+
                                                              '--> small picture for the page and for --steady
    python3 app/source.py --source clips/x.mp4 --config NAME --boxes out.csv     # detections only, columns as scripts/detect.py plus the class

The gate keeps the newest frame at or before each tick of 1/fps, the same frame scripts/common.py's frames() hands to detect.py. Views are joined by time stamp.
Known differences from detect.py, measured in results/app/inputs.txt: IMSDK's scaler turns video colors into RGB with the older BT.601 table whatever the clip says,
and shrinks the full frame with bilinear steps, not by area."""
import csv, json, os, queue, tempfile, threading, time
from pathlib import Path
import numpy as np
import gi
gi.require_version("Gst", "1.0"); gi.require_version("GstVideo", "1.0")
from gi.repository import Gst, GstVideo  # noqa: E402
import cv2  # noqa: E402
import imsdk_meta as meta  # noqa: E402
from gate import Gate  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "models/yolox_w8a8/yolox.tflite"
CLASSES = {"n0": "person", "n6": "train"}       # COCO numbers; IMSDK can't take every label as it is, so the network's classes go by number
GREY = 0x727272FF                               # 114, the border detect.py puts round a picture
CROPS = (640, 320)
FLOOR = 5                                       # percent, detect.py's 0.05
Gst.init(None)


def crop_at(vp, n, size):
    """Top left corner of the square crop, exactly as detect.py places it."""
    return int(np.clip(vp[0] - n / 2, 0, size[0] - n)), int(np.clip(vp[1] - n * 0.4, 0, size[1] - n))


def delegate(perf, core):
    st = os.stat(MODEL); cache = Path(tempfile.gettempdir()) / "qnn_cache"; cache.mkdir(exist_ok=True)     # ignored without a word if the folder is missing
    return ("delegate=external external-delegate-path=libQnnTFLiteDelegate.so external-delegate-options="
            f'"QNNExternalDelegate,backend_type=htp,htp_device_id=(string){core},htp_performance_mode=(string){perf},cache_dir={cache},model_token=yolox-{st.st_size}-{int(st.st_mtime)}-c{core};"')


def labels():
    f = Path(tempfile.gettempdir()) / "train_labels.json"
    f.write_text(json.dumps([dict(id=i, color="0x00FF00FF", label=f"n{i}") for i in range(80)])); return f


def opening(source, camera_size=(1920, 1080)):
    """The start of the pipeline: hardware buffers in NV12, from a USB camera's MJPG or an H.264 file."""
    if str(source).startswith("/dev/video"):
        w, h = camera_size
        return (f"v4l2src device={source} ! image/jpeg,width={w},height={h},framerate=30/1 ! queue leaky=downstream max-size-buffers=1 ! jpegdec ! videoconvert "
                "! video/x-raw,format=NV12 ! qtivtransform ! video/x-raw,format=NV12")
    # The decoder refuses clips whose color tags are incomplete, so all get the usual one. Only the video track is linked.
    return (f'filesrc location="{source}" ! qtdemux name=d d.video_0 ! queue ! h264parse ! capssetter caps="video/x-h264,colorimetry=(string)bt709" '
            "! v4l2h264dec capture-io-mode=4 output-io-mode=4 ! video/x-raw,format=NV12")


def shape(caps):
    s = caps.to_string(); num = lambda k: int(s.split(f"{k}=(int)")[1].split(",")[0].split(";")[0])
    fr = s.split("framerate=(fraction)")[1].split(",")[0].split(";")[0].split("/") if "framerate" in s else ("30", "1")
    return (num("width"), num("height")), (int(fr[0]) / int(fr[1])) or 30.0


def nv12(buf):
    """One full-resolution frame out of the hardware buffer, as BGR. Slow (a copy), so only on request."""
    m = GstVideo.buffer_get_video_meta(buf); raw = np.frombuffer(buf.extract_dup(0, buf.get_size()), np.uint8); w, h = m.width, m.height
    y = raw[m.offset[0]:m.offset[0] + m.stride[0] * h].reshape(h, m.stride[0])[:, :w]; uv = raw[m.offset[1]:m.offset[1] + m.stride[1] * (h // 2)].reshape(h // 2, m.stride[1])[:, :w]
    return cv2.cvtColor(np.vstack([y, uv]), cv2.COLOR_YUV2BGR_NV12)


def still(source, at=0.0):
    """The frame on screen at one time of a file, full size: the one the rails are clicked on."""
    s = Source(source, None, fps=30, nets=False, still_at=at); s.start()
    try: return s.ask_still(15)
    finally: s.stop()


class Source:
    """start(), then read() gives dict(t, boxes=[(view, class, score, x1, y1, x2, y2)], picture=BGR or None) in order, None at the end."""

    def __init__(self, source, vp, fps=15, pictures=True, pace=False, nets=True, perf=1, core=0, still_at=None, camera_size=(1920, 1080)):
        self.camera = str(source).startswith("/dev/video"); self.vp, self.pictures, self.nets, self.still_at = vp, pictures, nets, still_at
        self.gate, self.pace, self.perf, self.core, self.src = Gate(fps), pace and not self.camera, perf, core, opening(source, camera_size)
        self.lock, self.wait, self.order, self.times, self.out = threading.Condition(), {}, [], {}, queue.Queue(8)
        self.want, self.got_still = threading.Event(), queue.Queue(); self.error = None; self.size = self.rate = None
        self.seen = self.kept = self.busy = 0; self.stopping = False
        if still_at is not None: self.want.set()

    # the pipeline is built once the picture's size is known

    def branch(self, name, n=None):
        W, H = self.size; rgba = "video/x-raw,format=RGBA,width={},height={}".format          # RGBA, not RGB: 640 px RGB lines are padded to 2560 bytes and reach the network unpacked
        if n is None:
            big, r = max(W, H), 640 / max(W, H); self.scale[name] = (0, 0, 1 / r); two = (round(W * 1280 / big / 2) * 2, round(H * 1280 / big / 2) * 2)
            first = f"qtivtransform ! {rgba(*two)} ! queue ! " if big > 1280 else ""          # two gentle steps, or thin things fall between the pixels
            cut = f'{first}qtivtransform background={GREY} destination="<0,0,{round(W * r)},{round(H * r)}>"'
        else:
            x, y = crop_at(self.vp, n, self.size); self.scale[name] = (x, y, n / 640); cut = f'qtivtransform crop="<{x},{y},{n},{n}>"'
        conf = json.dumps({"confidence": float(FLOOR)}).replace('"', '\\"')
        return (f"t. ! queue ! {cut} ! {rgba(640, 640)} ! queue ! qtimlvconverter ! queue ! qtimltflite name=net_{name} model={MODEL} {delegate(self.perf, self.core)} ! queue "
                f'! qtimlpostprocess module=yolov8 results=50 labels={labels()} settings="{conf}" ! text/x-raw ! queue ! appsink name={name} emit-signals=true sync=false async=false max-buffers=0 ')

    def start(self):
        self.size, self.rate = self.probe(); W, H = self.size; self.scale = {}; views = ""
        assert not self.nets or min(W, H) >= 640, f"the picture is {W}x{H}; the 640 px crop needs at least 640 both ways"
        if self.nets: views = self.branch("full") + " ".join(self.branch(f"c{n}", n) for n in CROPS)
        self.views = list(self.scale); s = 960 / max(W, H, 960); self.small = (round(W * s / 2) * 2, round(H * s / 2) * 2)
        if self.pictures or not self.nets:
            self.views.append("picture"); views += f"t. ! queue ! qtivtransform ! video/x-raw,format=BGRA,width={self.small[0]},height={self.small[1]} ! queue ! appsink name=picture emit-signals=true sync=false async=false max-buffers=0"
        self.pipe = Gst.parse_launch(f"{self.src} ! {'clocksync ! ' if self.pace else ''}queue max-size-buffers=3 ! identity name=gate ! tee name=t {views}")
        self.pipe.get_by_name("gate").get_static_pad("src").add_probe(Gst.PadProbeType.BUFFER, self.pick)
        for v in self.views: self.pipe.get_by_name(v).connect("new-sample", self.arrive, v)
        self.t0 = time.monotonic(); self.pipe.set_state(Gst.State.PLAYING); threading.Thread(target=self.watch, daemon=True).start(); return self

    def probe(self):
        p = Gst.parse_launch(f"{self.src} ! appsink name=a sync=false max-buffers=1"); p.set_state(Gst.State.PLAYING); s = p.get_by_name("a").emit("try-pull-sample", 15 * Gst.SECOND)
        m = p.get_bus().pop_filtered(Gst.MessageType.ERROR); caps = s and s.get_caps(); s = None; p.set_state(Gst.State.NULL)
        if not caps: raise RuntimeError(f"no picture from the source: {m.parse_error() if m else 'nothing came in 15 s'}")
        return shape(caps)

    def pick(self, pad, info):
        buf = info.get_buffer(); seg = pad.get_sticky_event(Gst.EventType.SEGMENT, 0).parse_segment()          # an H.264 clip with B-frames does not start at pts 0
        t = seg.to_running_time(Gst.Format.TIME, buf.pts) / 1e9; self.seen += 1
        if self.want.is_set() and (self.still_at is None or t + 1 / self.rate > self.still_at + 1e-4): self.want.clear(); self.got_still.put(nv12(buf))
        if self.camera and len(self.order) >= 6: self.busy += 1; return Gst.PadProbeReturn.DROP                   # a camera never waits
        label = self.gate(t, 1 / self.rate)
        if label is None: return Gst.PadProbeReturn.DROP
        with self.lock: self.order.append(buf.pts); self.times[buf.pts] = label; self.kept += 1
        return Gst.PadProbeReturn.OK

    def arrive(self, sink, view):
        try:
            s = sink.emit("pull-sample"); buf = s.get_buffer(); raw = buf.extract_dup(0, buf.get_size())
            if view == "picture":
                m = GstVideo.buffer_get_video_meta(buf); w, h = self.small; stride = m.stride[0] if m else 4 * w
                got = np.frombuffer(raw, np.uint8)[:stride * h].reshape(h, stride)[:, :4 * w].reshape(h, w, 4)[..., :3].copy()
            else:
                X, Y, k = self.scale[view]; k *= 640; got = [(view, CLASSES[b.label], b.confidence / 100, X + b.x * k, Y + b.y * k, X + (b.x + b.w) * k, Y + (b.y + b.h) * k)
                                                            for b in meta.parse(raw).boxes if b.label in CLASSES]
            ready = []
            with self.lock:
                self.wait.setdefault(buf.pts, {})[view] = got
                while self.order and len(self.wait.get(self.order[0], ())) == len(self.views):
                    p = self.order.pop(0); v = self.wait.pop(p); ready.append(dict(t=self.times.pop(p), picture=v.pop("picture", None), boxes=sum(v.values(), [])))
                for r in ready: self.put(r)
        except Exception as e:
            self.error = repr(e); self.put(None)
        return Gst.FlowReturn.OK

    def put(self, item):
        while not self.stopping:
            try: return self.out.put(item, timeout=.2)
            except queue.Full: pass

    def watch(self):
        bus = self.pipe.get_bus()
        while not self.stopping:
            m = bus.timed_pop_filtered(200 * Gst.MSECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR)
            if m:
                if m.type == Gst.MessageType.ERROR: self.error = " ".join(map(str, m.parse_error()))
                self.put(None); return

    def read(self, timeout=30):
        try: return self.out.get(timeout=timeout)
        except queue.Empty: self.error = f"nothing came out for {timeout} s"; return None

    def age(self, t):
        """Seconds between the moment a frame was taken (or due, in a clip played at its own speed) and now."""
        k = self.pipe.get_clock(); return (k.get_time() - self.pipe.get_base_time()) / 1e9 - t if k else 0.0

    def ask_still(self, timeout=5):
        if self.still_at is None: self.want.set()
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try: return self.got_still.get(timeout=.05)
            except queue.Empty:
                if self.still_at is not None:                     # nobody else reads while a still is taken
                    try: self.out.get_nowait()
                    except queue.Empty: pass
        raise RuntimeError(f"no still picture: {self.error or 'timed out'}")

    def stop(self):
        self.stopping = True; self.pipe.set_state(Gst.State.NULL)


if __name__ == "__main__":
    import argparse
    a = argparse.ArgumentParser(); a.add_argument("--source", required=True); a.add_argument("--config", required=True); a.add_argument("--boxes", required=True); a.add_argument("--fps", type=float, default=3); a = a.parse_args()
    c = json.loads((ROOT / "configs" / f"{a.config}.json").read_text()); s = Source(a.source, c["vp"], a.fps, pictures=False).start(); n = 0
    with open(a.boxes, "w", newline="") as f:
        w = csv.writer(f); w.writerow("t view class score x1 y1 x2 y2".split())
        while (r := s.read()):
            n += 1; w.writerows([[round(r["t"], 3), b[0], b[1], round(b[2], 4), *(round(v, 2) for v in b[3:])] for b in r["boxes"]] or [[round(r["t"], 3), "none"] + [""] * 6])
    s.stop(); print(f"{a.config}: {n} frames, {s.seen} decoded, {time.monotonic() - s.t0:.1f} s", s.error or ""); raise SystemExit(bool(s.error))
