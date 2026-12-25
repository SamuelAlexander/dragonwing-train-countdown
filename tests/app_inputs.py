"""What the network gets to see: the app's three views against the ones scripts/common.py's Yolox makes, pixel by pixel (0 to 255), on the same frames.
In the container: python3 tests/app_inputs.py dump CONFIG CLIP OUT.npz         On the board itself: .venv/bin/python tests/app_inputs.py compare CONFIG CLIP OUT.npz"""
import json, subprocess, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R / "app"), str(R / "scripts")]; mode, name, clip, out = sys.argv[1:5]; c = json.loads((R / f"configs/{name}.json").read_text()); PICK = (10, 20)

if mode == "dump":
    from source import Gst, Source, shape
    s = Source(clip, c["vp"], 3); s.size, s.rate = s.probe(); s.scale = {}; got = {}; tensor = "neural-network/tensors,type=UINT8,dimensions=<<1,640,640,3>>"
    chain = " ".join(s.branch(v, n).split(" ! queue ! qtimltflite")[0] + f" ! {tensor} ! queue ! appsink name={v} sync=false async=false max-buffers=0 " for v, n in (("full", None), ("c640", 640), ("c320", 320)))
    s.order = []; s.pipe = p = Gst.parse_launch(f"{s.src} ! queue ! identity name=gate ! tee name=t {chain}"); p.get_by_name("gate").get_static_pad("src").add_probe(Gst.PadProbeType.BUFFER, s.pick); s.camera = False; p.set_state(Gst.State.PLAYING)
    for i in range(max(PICK) + 1):
        for v in ("full", "c640", "c320"):
            b = p.get_by_name(v).emit("try-pull-sample", 20 * Gst.SECOND).get_buffer()
            if i in PICK: assert b.get_size() == 640 * 640 * 3, b.get_size(); got[f"{v}_{i}"] = np.frombuffer(b.extract_dup(0, b.get_size()), np.uint8).reshape(640, 640, 3)
    p.set_state(Gst.State.NULL); np.savez(out, **got)
else:
    import cv2
    from common import frames, probe
    W, H = probe(clip); z = np.load(out); F = {i: f.copy() for i, (_, f) in zip(range(max(PICK) + 1), frames(clip, 3)) if i in PICK}
    for i in PICK:
        for v in ("full", "c640", "c320"):
            im = F[i]
            if v != "full": n = int(v[1:]); x = int(np.clip(c["vp"][0] - n / 2, 0, W - n)); y = int(np.clip(c["vp"][1] - n * .4, 0, H - n)); im = im[y:y + n, x:x + n]
            h, w = im.shape[:2]; r = min(640 / w, 640 / h); a = cv2.resize(im, (round(w * r), round(h * r)), interpolation=cv2.INTER_AREA if r < 1 else cv2.INTER_LINEAR)[..., ::-1].astype(float); g = z[f"{v}_{i}"]; b = g[:a.shape[0], :a.shape[1]].astype(float)
            q = a.reshape(-1, 3); k = np.linalg.lstsq(np.c_[q, np.ones(len(q))], b.reshape(-1, 3), rcond=None)[0]; left = np.abs(np.c_[q, np.ones(len(q))] @ k - b.reshape(-1, 3)).mean()
            m601 = np.array([[.913, .079, .009], [-.105, 1.172, -.067], [.0002, .0004, 1.0]])            # what reading BT.709 video with the BT.601 table does to a colour, roughly
            print(f"{name:9s} frame {i:2d} {v:4s}: mean |difference| {np.abs(a - b).mean():5.2f}, by channel (app - tested) {np.round((b - a).mean((0, 1)), 1)}, with the colour table's effect taken out {np.abs(np.clip(a @ m601.T, 0, 255) - b).mean():5.2f}, best colour fit {left:5.2f}; border {'grey ' + str(g[-1, -1].tolist()) if g.shape[0] > a.shape[0] or g.shape[1] > a.shape[1] else 'none'}")
